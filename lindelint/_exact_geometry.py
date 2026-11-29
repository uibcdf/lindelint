"""Exact decisions on the binary coordinates of a 2D or 3D geometry."""

from dataclasses import dataclass
from functools import cached_property
from itertools import combinations
from math import hypot
from operator import mul

import numpy as np


def _dot(left, right):
    return sum(map(mul, left, right))


def _subtract(left, right):
    return tuple(a - b for a, b in zip(left, right, strict=True))


def _cross(left, right):
    ax, ay, az = left
    bx, by, bz = right
    return (ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx)


def determinant(matrix):
    if len(matrix) == 1:
        return matrix[0][0]
    if len(matrix) == 2:
        (a, b), (c, d) = matrix
        return a * d - b * c
    if len(matrix) == 3:
        a, b, c = matrix
        return _dot(a, _cross(b, c))
    return sum(
        (-1) ** column
        * entry
        * determinant(tuple(row[:column] + row[column + 1 :] for row in matrix[1:]))
        for column, entry in enumerate(matrix[0])
    )


def _integer_coordinates(array, denominator=1):
    ratios = [tuple(float(x).as_integer_ratio() for x in point) for point in array]
    denominator = max(
        denominator, max((divisor for row in ratios for _, divisor in row), default=1)
    )
    coordinates = tuple(
        tuple(numerator * (denominator // divisor) for numerator, divisor in row)
        for row in ratios
    )
    return coordinates, denominator


def _adjugate(matrix):
    if len(matrix) == 1:
        return ((1,),)
    if len(matrix) == 2:
        (a, b), (c, d) = matrix
        return ((d, -b), (-c, a))
    a, b, c = matrix
    return tuple(zip(_cross(b, c), _cross(c, a), _cross(a, b), strict=True))


@dataclass(frozen=True, slots=True)
class _Support:
    indices: tuple[int, ...]
    origin: tuple[int, ...]
    directions: tuple[tuple[int, ...], ...]
    linear: tuple[tuple[int, ...], ...]
    denominator: int

    @classmethod
    def build(cls, anchors, indices):
        vertices = tuple(anchors[i] for i in indices)
        origin, *others = vertices
        directions = tuple(_subtract(vertex, origin) for vertex in others)
        if not directions:
            return cls(indices, origin, directions, (), 1)
        basis = tuple(zip(*directions, strict=True))
        square = len(directions) == len(origin)
        matrix = (
            basis
            if square
            else tuple(tuple(_dot(a, b) for b in directions) for a in directions)
        )
        inverse = _adjugate(matrix)
        denominator = _dot(matrix[0], tuple(row[0] for row in inverse))
        if denominator == 0:
            return None
        linear = (
            inverse
            if square
            else tuple(tuple(_dot(row, axis) for axis in basis) for row in inverse)
        )
        if denominator < 0:
            linear = tuple(tuple(-x for x in row) for row in linear)
        return cls(indices, origin, directions, linear, abs(denominator))

    def _weights(self, delta, multiplier):
        rest = tuple(_dot(row, delta) for row in self.linear)
        return (multiplier * self.denominator - sum(rest), *rest)

    def weights(self, point, multiplier):
        delta = tuple(
            x - multiplier * a for x, a in zip(point, self.origin, strict=True)
        )
        return self._weights(delta, multiplier)

    def residual_numerators(self, point, multiplier, weights):
        # Each residual has denominator self.denominator times the query grid.
        delta = tuple(
            x - multiplier * a for x, a in zip(point, self.origin, strict=True)
        )
        scaled = tuple(self.denominator * x for x in delta)
        if not self.directions:
            return scaled
        return tuple(
            x - _dot(axis, weights[1:])
            for x, axis in zip(scaled, zip(*self.directions, strict=True), strict=True)
        )


class ExactCoordinates:
    """Integer coordinates on one dyadic grid, with finer grids for queries."""

    def __init__(self, points):
        self.points, self.denominator = _integer_coordinates(points)

    def orientation(self, vertices):
        origin, *others = (self.points[i] for i in vertices)
        return determinant(tuple(_subtract(point, origin) for point in others))

    def sphere_side(self, vertices, probe):
        origin = self.points[probe]
        offsets = tuple(_subtract(self.points[i], origin) for i in vertices)
        return determinant(tuple(row + (_dot(row, row),) for row in offsets))

    def triangulate(self, order):
        """Insert anchors into an exact Delaunay mesh in coordinate order."""
        dimension = len(self.points[0])
        n_anchors = len(self.points)
        axes = tuple(zip(*self.points, strict=True))
        span = max(max(axis) - min(axis) for axis in axes)
        # In this integer grid a nonzero determinant has magnitude at
        # least one. Cramer's rule then bounds the circumcenters and radii
        # of all real cells by a constant times span ** (dimension + 1).
        # The enclosing vertices must lie beyond those spheres as well as
        # enclosing the anchors themselves.
        reach = 256 * max(1, span) ** (dimension + 1)
        base = tuple(min(axis) - reach for axis in axes)
        step = (2 * dimension + 1) * reach
        enclosing = tuple(range(n_anchors, n_anchors + dimension + 1))
        points = (
            self.points
            + (base,)
            + tuple(
                tuple(
                    x + step if axis == direction else x for axis, x in enumerate(base)
                )
                for direction in range(dimension)
            )
        )
        rank = {i: r for r, i in enumerate((*order, *enclosing))}
        mesh = _IncrementalMesh(points, rank, enclosing)
        for probe in order:
            mesh.insert(probe)

        finite_cells = [indices for indices in mesh.cells if indices[-1] < n_anchors]
        return np.array(finite_cells, dtype=np.intp).reshape(-1, dimension + 1)


class _IncrementalMesh:
    """Maintain simplex adjacency while replacing Delaunay conflict cavities."""

    def __init__(self, points, rank, enclosing):
        self.points = points
        self.rank = rank
        self.dimension = len(enclosing) - 1
        self.cells = {}
        self.facets = {}
        self.hint = enclosing
        self.sphere_tests = 0
        self._add(enclosing, _lifted_cell(points, enclosing))

    def _add(self, indices, data):
        self.cells[indices] = data
        for facet in combinations(indices, self.dimension):
            self.facets.setdefault(facet, set()).add(indices)

    def _conflicts(self, indices, probe, tested):
        tested.add(indices)
        self.sphere_tests += 1
        if self.sphere_tests > 2_000_000:
            raise ValueError(
                "Exact reconstruction exceeded the triangulation work limit."
            )
        support, plane = self.cells[indices]
        return _inside_sphere(self.points, probe, support, plane, self.rank)

    def _find_conflict(self, probe, tested):
        indices = self.hint
        while indices is not None:
            if self._conflicts(indices, probe, tested):
                return indices
            support, _ = self.cells[indices]
            next_cell = None
            for slot, weight in enumerate(support.weights(self.points[probe], 1)):
                if weight < 0:
                    facet = indices[:slot] + indices[slot + 1 :]
                    next_cell = next(iter(self.facets[facet] - tested), None)
                    if next_cell is not None:
                        break
            indices = next_cell

        # A walk can stall on a shared edge or vertex. Search the remaining
        # cells for a seed using the same exact predicate and budget.
        for indices in self.cells:
            if indices not in tested and self._conflicts(indices, probe, tested):
                return indices
        raise ValueError("Exact reconstruction could not locate an anchor to insert.")

    def insert(self, probe):
        tested = set()
        cavity = [self._find_conflict(probe, tested)]
        # For the lifted Delaunay mesh the conflict region is connected by
        # facets. Only its neighboring cells can extend the cavity.
        for indices in cavity:
            for facet in combinations(indices, self.dimension):
                for neighbor in self.facets[facet]:
                    if neighbor not in tested and self._conflicts(
                        neighbor, probe, tested
                    ):
                        cavity.append(neighbor)

        boundary = set()
        for indices in cavity:
            del self.cells[indices]
            for facet in combinations(indices, self.dimension):
                incident = self.facets[facet]
                incident.remove(indices)
                if not incident:
                    del self.facets[facet]
                boundary.symmetric_difference_update((facet,))

        self.hint = None
        for facet in sorted(boundary):
            indices = tuple(sorted((*facet, probe)))
            candidate = _lifted_cell(self.points, indices)
            if candidate is not None:
                self._add(indices, candidate)
                self.hint = indices


def _lifted_cell(points, indices):
    support = _Support.build(points, indices)
    if support is None:
        return None
    heights = tuple(_dot(edge, edge) for edge in support.directions)
    plane = tuple(_dot(heights, column) for column in zip(*support.linear, strict=True))
    return support, plane


def _inside_sphere(points, probe, support, plane, rank):
    delta = _subtract(points[probe], support.origin)
    height = support.denominator * _dot(delta, delta) - _dot(plane, delta)
    if height == 0:
        # Infinitesimal increments of successively smaller magnitude in
        # coordinate order decide the signs only on exact sphere ties.
        weights = support._weights(delta, 1)
        leading = (rank[probe], support.denominator)
        for index, weight in zip(support.indices, weights, strict=True):
            if weight and rank[index] < leading[0]:
                leading = (rank[index], -weight)
        height = leading[1]
    return height < 0


class ExactLocator:
    """Locate in an accepted mesh and project onto its boundary supports."""

    def __init__(self, points, coordinates, cells, boundary):
        self.points = points
        self.coordinates = coordinates
        self.cells = cells
        self.boundary = sorted(
            {
                support
                for face in boundary.tolist()
                for size in range(1, len(face) + 1)
                for support in combinations(face, size)
            }
        )
        self.vertices = tuple(coordinates.points[i] for i in np.unique(boundary))
        self._supports = {}

    @cached_property
    def _cell_bounds(self):
        vertices = self.points[self.cells].transpose(2, 0, 1).copy()
        return vertices.min(axis=2), vertices.max(axis=2)

    def _support(self, indices):
        support = self._supports.get(indices)
        if support is None:
            support = _Support.build(self.coordinates.points, indices)
            self._supports[indices] = support
        return support

    def _projection(self, indices, point, multiplier):
        support = self._support(indices)
        weights = support.weights(point, multiplier)
        if min(weights) <= 0:
            return None
        return support, weights, support.residual_numerators(point, multiplier, weights)

    def _hinted_projection(self, hint, point, multiplier):
        proposal = self._projection(hint, point, multiplier)
        if proposal is not None:
            support, _, residual = proposal
            # The residual is perpendicular to the hint's affine span.
            # A nonzero residual in the normal cone proves the query
            # is exterior, so there is no need to check the mesh cells.
            limit = _dot(residual, support.origin)
            if any(residual) and all(
                _dot(residual, vertex) <= limit for vertex in self.vertices
            ):
                return proposal
        return None

    def _closest(self, point, multiplier):
        best = None
        best_distance, best_denominator = 0, 1
        for indices in self.boundary:
            proposal = self._projection(indices, point, multiplier)
            if proposal is None:
                continue
            support, _, residual = proposal
            distance = _dot(residual, residual)
            squared_denominator = support.denominator**2
            if (
                best is None
                or distance * best_denominator < best_distance * squared_denominator
            ):
                best = proposal
                best_distance, best_denominator = distance, squared_denominator
        return best

    def _containing_cell(self, query, point, multiplier, cell_hint):
        if cell_hint:
            support = self._support(cell_hint)
            if support is not None:
                weights = support.weights(point, multiplier)
                # On a shared feature, keep the mesh's usual search order.
                if min(weights) > 0:
                    return support, weights
        # Float comparisons preserve the order of the original binary
        # coordinates. A box test can discard cells before any exact solve.
        lower, upper = self._cell_bounds
        candidates = (query[:, None] >= lower) & (query[:, None] <= upper)
        for row in np.flatnonzero(candidates.all(axis=0)):
            support = self._support(tuple(self.cells[row].tolist()))
            weights = support.weights(point, multiplier)
            if min(weights) >= 0:
                return support, weights
        return None

    def locate(self, query, *, hint=(), cell_hint=(), projection=False):
        (point,), grid = _integer_coordinates([query], self.coordinates.denominator)
        multiplier = grid // self.coordinates.denominator
        closest = self._hinted_projection(hint, point, multiplier) if hint else None
        if closest is None:
            location = self._containing_cell(query, point, multiplier, cell_hint)
            if location is not None:
                support, weights = location
                total = support.denominator * multiplier
                return (
                    support.indices,
                    tuple(w / total for w in weights),
                    "simplex",
                    None,
                )
            closest = self._closest(point, multiplier)
        support, weights, residual = closest
        total = support.denominator * multiplier
        kind = ("vertex", "edge", "face")[len(weights) - 1]
        details = None
        if projection:
            denominator = support.denominator * grid
            projected = tuple(
                (x * support.denominator - offset) / denominator
                for x, offset in zip(point, residual, strict=True)
            )
            details = projected, hypot(*(offset / denominator for offset in residual))
        return support.indices, tuple(w / total for w in weights), kind, details
