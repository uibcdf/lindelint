"""Shared Delaunay point location and convex-hull projection."""

from functools import cached_property
from itertools import combinations, permutations

import numpy as np
import smonitor
from scipy.spatial import Delaunay, KDTree, QhullError

from ._exact_geometry import ExactCoordinates, ExactLocator

_EPS = np.finfo(float).eps
_ROUNDOFF = 128 * _EPS
_LINEAR_ROUNDOFF = 16 * _EPS
_WEIGHT_ACCURACY = 1e-12
_KINDS = np.array(["vertex", "edge", "face"])


def _permutation_sign(order):
    return (-1) ** sum(a > b for a, b in combinations(order, 2))


_DETERMINANT_TERMS = {
    size: tuple(
        (order, _permutation_sign(order)) for order in permutations(range(size))
    )
    for size in (2, 3, 4)
}


def _determinant_sign(matrices):
    """Filter determinant signs, leaving zero for signs that need exact evaluation."""
    size = matrices.shape[-1]
    determinant = np.zeros(len(matrices))
    magnitude = np.zeros(len(matrices))
    for order, sign in _DETERMINANT_TERMS[size]:
        term = matrices[:, 0, order[0]].copy()
        for row, column in enumerate(order[1:], start=1):
            term *= matrices[:, row, column]
        determinant += sign * term
        magnitude += np.abs(term)
    # A term has at most four factors. The inputs are rounded coordinate
    # differences and, for in-sphere, a sum of at most three squares.
    # Bound rounding of the terms and their sum, including underflow.
    bound = _ROUNDOFF * magnitude + np.finfo(float).tiny
    return np.where(determinant > bound, 1, np.where(determinant < -bound, -1, 0))


class _DelaunayGeometry:
    def __init__(self, points):
        self.points = np.array(points, dtype=float, copy=True)
        self.n_points, self.dim = self.points.shape
        if self.n_points <= self.dim:
            raise ValueError(f"At least {self.dim + 1} source points are required.")
        if not np.isfinite(self.points).all():
            raise ValueError("Coordinates must contain finite real numbers.")
        order = np.lexsort(self.points.T[::-1])
        ordered = self.points[order]
        if np.any(np.all(ordered[1:] == ordered[:-1], axis=1)):
            raise ValueError("Source coordinates must be distinct.")

        # Form the midpoint without overflowing on a range spanning zero.
        self._origin = 0.5 * ordered.min(axis=0) + 0.5 * ordered.max(axis=0)
        centered = self.points - self._origin
        self._exponent = int(np.frexp(np.abs(centered).max())[1])
        self.local_points = np.ldexp(centered, -self._exponent)

        try:
            delaunay = Delaunay(self.local_points[order])
        except QhullError:
            delaunay = None
        mesh = (
            self._validated_mesh(order[delaunay.simplices])
            if delaunay is not None
            else None
        )
        if mesh is None:
            # Reconstruct only when the floating-point candidate fails a
            # geometric check, using the stored inputs for every predicate.
            delaunay = None
            cells = self._exact_coordinates.triangulate(order.tolist())
            if not len(cells):
                raise ValueError("Source coordinates must span their full dimension.")
            mesh = self._validated_mesh(cells)
            if mesh is None:
                raise ValueError(
                    "Source coordinates do not yield a valid triangulation."
                )
        self.delaunay = delaunay
        self.cells, self.boundary = mesh
        self._anchors = KDTree(self.local_points)
        if delaunay is not None:
            self._vertices = np.unique(self.boundary)
            self._projection_vertices = KDTree(self.local_points[self._vertices])
            self._vertex_columns = np.zeros(self.n_points, dtype=np.intp)
            self._vertex_columns[self._vertices] = np.arange(len(self._vertices))
            self._prepare_projection()
            self._simplex_source = order[delaunay.simplices]
            self._prepare_simplex_checks()
        smonitor.emit(
            "DEBUG",
            "lindelint.mesh.stats",
            source="lindelint.InterpolatorVectorized",
            extra={
                "n_simplices": len(self.cells),
                "n_points": self.n_points,
                "exact_reconstruction": delaunay is None,
            },
        )

    @cached_property
    def _exact_coordinates(self):
        return ExactCoordinates(self.points)

    @cached_property
    def _exact_locator(self):
        return ExactLocator(
            self.points, self._exact_coordinates, self.cells, self.boundary
        )

    def to_local(self, points):
        with np.errstate(over="ignore", invalid="ignore"):
            centered = np.ldexp(points - self._origin, -self._exponent)
            overflow = ~np.isfinite(centered)
            if overflow.any() and self._exponent > 0:
                scaled = np.ldexp(points, -self._exponent)
                scaled -= np.ldexp(self._origin, -self._exponent)
                centered[overflow] = scaled[overflow]
        if not np.isfinite(centered).all():
            raise ValueError(
                "Destination coordinates exceed the supported numerical range."
            )
        return centered

    def from_local(self, points):
        return np.ldexp(points, self._exponent) + self._origin

    def _orientation(self, vertices):
        with np.errstate(over="ignore", invalid="ignore"):
            vectors = np.ldexp(
                self.points[vertices[:, 1:]] - self.points[vertices[:, :1]],
                -self._exponent,
            )
            signs = _determinant_sign(vectors)
        for row in np.flatnonzero(signs == 0):
            sign = self._exact_coordinates.orientation(vertices[row])
            signs[row] = (sign > 0) - (sign < 0)
        return signs

    def _valid_boundary(self, faces, signs):
        # Each ridge must be shared by two boundary faces. The signed side
        # tests below also require every face to support the original cloud.
        ridges = np.array(list(combinations(range(self.dim), self.dim - 1))).T
        ridge_indices = faces[:, ridges.T].reshape(-1, self.dim - 1)
        if np.any(np.unique(ridge_indices, axis=0, return_counts=True)[1] != 2):
            return False

        origins = self.local_points[faces[:, 0]]
        edges = self.local_points[faces[:, 1:]] - origins[:, None, :]
        normals = (
            np.cross(edges[:, 0], edges[:, 1])
            if self.dim == 3
            else edges[:, 0, ::-1] * [-1, 1]
        )
        normals *= signs[:, None]
        for start in range(0, len(faces), 64):
            block = slice(start, start + 64)
            normals_block = normals[block]
            offset = np.einsum("ij,ij->i", origins[block], normals_block)
            sides = self.local_points @ normals_block.T - offset
            if np.any(sides < -_ROUNDOFF):
                return False
            for anchor, face_index in zip(*np.nonzero(np.abs(sides) <= _ROUNDOFF)):
                row = face_index + start
                face = faces[row].tolist()
                if anchor not in face and (
                    self._exact_coordinates.orientation((*face, anchor))
                    * int(signs[row])
                    < 0
                ):
                    return False
        return True

    def _locally_delaunay(self, cells, probes, orientation):
        with np.errstate(over="ignore", invalid="ignore"):
            vectors = np.ldexp(
                self.points[cells] - self.points[probes, None],
                -self._exponent,
            )
            squared = np.einsum("ijk,ijk->ij", vectors, vectors)
            lifted = np.concatenate((vectors, squared[..., None]), axis=-1)
            signs = _determinant_sign(lifted)
        # Rows are anchors relative to the probe, with squared lengths in
        # the last column. Correct for the orientation of each simplex.
        signs *= (-1) ** self.dim * orientation
        if np.any(signs > 0):
            return False
        return all(
            self._exact_coordinates.sphere_side(cells[row], probes[row])
            * int(orientation[row])
            * (-1) ** self.dim
            <= 0
            for row in np.flatnonzero(signs == 0)
        )

    def _validated_mesh(self, cells):
        cells = np.sort(cells, axis=1)
        orientation = self._orientation(cells)
        # Qhull may return flat cells between compatible full-volume cells.
        # Rebuild the adjacency so the checks apply to the retained mesh.
        valid = orientation != 0
        cells, orientation = cells[valid], orientation[valid]
        if np.unique(cells).size != self.n_points:
            return None

        width = self.dim + 1
        slots = np.arange(width)
        face_slots = np.broadcast_to(slots, (width, width))[~np.eye(width, dtype=bool)]
        faces = cells[:, face_slots].reshape(-1, self.dim)
        adjacency_signs = (orientation[:, None] * (-1) ** (self.dim - slots)).ravel()
        incidents = np.lexsort(faces.T[::-1])
        sorted_faces = faces[incidents]
        first = np.flatnonzero(
            np.r_[True, np.any(sorted_faces[1:] != sorted_faces[:-1], axis=1)]
        )
        counts = np.diff(np.r_[first, len(incidents)])
        if np.any(counts > 2):
            return None
        interior = counts == 2
        left, right = incidents[first[interior]], incidents[first[interior] + 1]
        if np.any(adjacency_signs[left] == adjacency_signs[right]):
            return None
        boundary = sorted_faces[first[~interior]]
        if not len(boundary) or not self._valid_boundary(
            boundary, adjacency_signs[incidents[first[~interior]]]
        ):
            return None
        if not self._locally_delaunay(
            cells[left // width], cells.ravel()[right], orientation[left // width]
        ):
            return None
        return cells, boundary

    def _prepare_projection(self):
        if self.dim == 2:
            features = (self.boundary,)
        else:
            edges = np.unique(
                self.boundary[:, [[0, 1], [0, 2], [1, 2]]].reshape(-1, 2), axis=0
            )
            features = (self.boundary, edges)
        self._projection = []
        for indices in features:
            origins = self.local_points[indices[:, 0]]
            basis = self.local_points[indices[:, 1:]] - origins[:, None]
            orthogonal, triangular = np.linalg.qr(basis.transpose(0, 2, 1))
            safe = (
                np.min(np.abs(np.diagonal(triangular, axis1=1, axis2=2)), axis=1)
                > _ROUNDOFF
            )
            inverse = np.linalg.solve(
                triangular[safe], orthogonal[safe].transpose(0, 2, 1)
            )
            errors = _ROUNDOFF * (1.0 + np.abs(inverse).sum(axis=2).max(axis=1))
            translation = np.einsum("fkd,fd->fk", inverse, origins[safe])
            self._projection.append(
                (
                    indices[safe],
                    origins[safe],
                    basis[safe],
                    inverse,
                    translation,
                    errors,
                )
            )

    def _prepare_simplex_checks(self):
        vertices = self.points[self._simplex_source]
        self._simplex_origins = vertices[:, -1]
        inverse = self.delaunay.transform[:, : self.dim]
        with np.errstate(over="ignore", invalid="ignore"):
            basis = np.ldexp(
                vertices[:, :-1] - vertices[:, -1:, :], -self._exponent
            ).transpose(0, 2, 1)
            inverse_residual = np.abs(inverse @ basis - np.eye(self.dim))
            inverse_residual += _LINEAR_ROUNDOFF * (np.abs(inverse) @ np.abs(basis))
        # If |I - inverse @ basis| < 1/2, the true inverse's infinity
        # norm is bounded by twice the norm of the proposed inverse.
        checked = inverse_residual.sum(axis=2).max(axis=1) < 0.5
        self._simplex_inverse_norm = np.where(
            checked, 2 * np.abs(inverse).sum(axis=2).max(axis=1), np.inf
        )
        self._simplex_basis = basis

    def _simplex_weights(self, points, cells):
        inverse = self.delaunay.transform[cells, : self.dim]
        basis = self._simplex_basis[cells]
        with np.errstate(over="ignore", invalid="ignore"):
            delta = np.ldexp(points - self._simplex_origins[cells], -self._exponent)
            tail = np.einsum("ijk,ik->ij", inverse, delta)
            residual = np.abs(np.einsum("ijk,ik->ij", basis, tail) - delta)
            residual += _LINEAR_ROUNDOFF * (
                np.einsum("ijk,ik->ij", np.abs(basis), np.abs(tail)) + np.abs(delta)
            )
            bound = self.dim * self._simplex_inverse_norm[cells] * residual.max(axis=1)
            bound += _LINEAR_ROUNDOFF
        weights = np.column_stack((tail, 1.0 - tail.sum(axis=1)))
        stable = (bound <= _WEIGHT_ACCURACY) & np.all(weights > bound[:, None], axis=1)
        return weights, stable

    def _project(self, points, indices, weights, kinds):
        """Search for the closest point, then check the winning hull feature."""
        _, nearest = self._projection_vertices.query(points)
        indices[:, 0] = self._vertices[nearest]
        weights[:, 0] = 1.0
        best = self.local_points[indices[:, 0]].copy()
        errors = np.full(len(points), _ROUNDOFF)
        for supports, origins, bases, inverse, translation, bounds in self._projection:
            width = supports.shape[1]
            for start in range(0, len(supports), 32):
                block = slice(start, start + 32)
                transform = inverse[block].reshape(-1, self.dim)
                tail = (points @ transform.T).reshape(len(points), -1, width - 1)
                tail -= translation[block]
                # Each feature has one or two tail weights. Check them
                # directly to avoid reductions across the query-feature grid.
                second = tail[:, :, 0]
                if width == 3:
                    third = tail[:, :, 1]
                    within = (second >= 0) & (third >= 0) & (second + third <= 1.0)
                else:
                    within = (second >= 0) & (second <= 1.0)
                rows, features = np.nonzero(within)
                if not rows.size:
                    continue
                tail_weights = tail[rows, features]
                candidate = origins[start + features] + np.einsum(
                    "ij,ijk->ik", tail_weights, bases[start + features]
                )
                # Difference of squared distances without the common |q|².
                improvement = np.einsum(
                    "ij,ij->i",
                    best[rows] - candidate,
                    best[rows] + candidate - 2 * points[rows],
                )
                scores = np.full(within.shape, -np.inf)
                scores[rows, features] = improvement
                winners = (improvement > 0) & (scores.argmax(axis=1)[rows] == features)
                rows, features = rows[winners], features[winners]
                best[rows] = candidate[winners]
                indices[rows, :width] = supports[start + features]
                indices[rows, width:] = -1
                selected_weights = tail_weights[winners]
                weights[rows, 0] = 1.0 - selected_weights.sum(axis=1)
                weights[rows, 1:width] = selected_weights
                weights[rows, width:] = 0.0
                errors[rows] = bounds[start + features]

        residual = points - best
        magnitude = 1.0 + np.abs(points).max(axis=1)
        uncertainty = errors * magnitude
        active = indices >= 0
        reliable = (uncertainty <= _WEIGHT_ACCURACY) & np.all(
            (weights > uncertainty[:, None]) | ~active, axis=1
        )
        dots = residual @ self.local_points[self._vertices].T
        dots -= np.einsum("ij,ij->i", residual, best)[:, None]
        # Equalities for the chosen support follow from projection onto
        # its affine span. Other vertices must be strictly behind it.
        rows, columns = np.nonzero(active)
        dots[rows, self._vertex_columns[indices[rows, columns]]] = -np.inf
        reliable &= np.all(dots < -(uncertainty * magnitude)[:, None], axis=1)
        kinds[:] = _KINDS[active.sum(axis=1) - 1]
        return reliable

    def _locate(self, points, local=None, *, exact_projection=None):
        """Find source indices and weights for each query in input order."""
        points = np.asarray(points, dtype=float)
        if points.ndim != 2 or points.shape[1] != self.dim:
            raise ValueError("Source and destination coordinate dimensions must agree.")
        if local is None:
            local = self.to_local(points)
        indices = np.full((len(points), self.dim + 1), -1, dtype=np.intp)
        weights = np.zeros(indices.shape)
        kinds = np.empty(len(points), dtype="U7")
        resolved = np.zeros(len(points), dtype=bool)
        cell_hints = {}

        # Large offsets or nearly coincident anchors require matching in the
        # stored coordinates, even though the tree is in the local frame.
        distance, nearest = self._anchors.query(local)
        available = np.flatnonzero(distance == 0)
        anchor = available[
            np.all(points[available] == self.points[nearest[available]], axis=1)
        ]
        indices[anchor, 0], weights[anchor, 0], kinds[anchor] = (
            nearest[anchor],
            1.0,
            "anchor",
        )
        resolved[anchor] = True
        indistinguishable = available[~resolved[available]]
        if indistinguishable.size:
            originals = {tuple(point): i for i, point in enumerate(self.points)}
            for row in indistinguishable:
                match = originals.get(tuple(points[row]))
                if match is not None:
                    indices[row, 0], weights[row, 0], kinds[row] = match, 1.0, "anchor"
                    resolved[row] = True

        if self.delaunay is not None and not resolved.all():
            # Work in a range where distances and products fit in binary64.
            ordinary = np.flatnonzero(~resolved & (np.abs(local).max(axis=1) < 1e75))
            selected = self.delaunay.find_simplex(local[ordinary])
            rows = ordinary[selected >= 0]
            cells = selected[selected >= 0]
            barycentric, stable = self._simplex_weights(points[rows], cells)
            chosen = rows[stable]
            indices[chosen] = self._simplex_source[cells[stable]]
            weights[chosen], kinds[chosen], resolved[chosen] = (
                barycentric[stable],
                "simplex",
                True,
            )
            cell_hints = dict(zip(rows[~stable], cells[~stable], strict=True))

            outside = ordinary[selected < 0]
            block_size = max(1, min(256, 2**18 // len(self._vertices)))
            for start in range(0, len(outside), block_size):
                rows = outside[start : start + block_size]
                boundary_indices = indices[rows]
                boundary_weights = weights[rows]
                boundary_kinds = kinds[rows]
                good = self._project(
                    local[rows], boundary_indices, boundary_weights, boundary_kinds
                )
                indices[rows] = boundary_indices
                chosen = rows[good]
                weights[chosen] = boundary_weights[good]
                kinds[chosen], resolved[chosen] = boundary_kinds[good], True

        for row in np.flatnonzero(~resolved):
            hint = tuple(sorted(int(i) for i in indices[row] if i >= 0))
            cell = cell_hints.get(row)
            cell_hint = (
                tuple(sorted(self._simplex_source[cell].tolist()))
                if cell is not None
                else ()
            )
            support, coefficients, kind, details = self._exact_locator.locate(
                points[row],
                hint=hint,
                cell_hint=cell_hint,
                projection=exact_projection is not None,
            )
            indices[row] = -1
            indices[row, : len(support)] = support
            weights[row, : len(support)] = coefficients
            kinds[row] = kind
            if details is not None:
                exact_projection[row] = details
        return indices, weights, kinds
