"""Exact Delaunay and convex-hull projection on a small integer coordinate grid."""

from collections import Counter
from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations
from operator import index


class AmbiguousGeometry(ValueError):
    """A sample does not have the general position required by this reference."""


def _dot(left, right):
    return sum(a * b for a, b in zip(left, right, strict=True))


def _difference(left, right):
    return tuple(a - b for a, b in zip(left, right, strict=True))


def _determinant(matrix):
    if len(matrix) == 1:
        return matrix[0][0]
    if len(matrix) == 2:
        (a, b), (c, d) = matrix
        return a * d - b * c
    (a, b, c), (d, e, f), (g, h, i) = matrix
    return a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g)


def _solve_numerators(matrix, right, determinant):
    """Cramer's rule with a common, positive denominator."""
    sign = 1 if determinant > 0 else -1
    numerators = []
    for col in range(len(matrix)):
        substituted = tuple(
            row[:col] + (value,) + row[col + 1 :]
            for row, value in zip(matrix, right, strict=True)
        )
        numerators.append(sign * _determinant(substituted))
    return tuple(numerators)


def _delaunay_cells(source, dimension):
    for vertices in combinations(range(len(source)), dimension + 1):
        origin = source[vertices[0]]
        edges = tuple(_difference(source[i], origin) for i in vertices[1:])
        matrix = tuple(tuple(2 * value for value in edge) for edge in edges)
        determinant = _determinant(matrix)
        if not determinant:
            raise AmbiguousGeometry("Source points include an affinely dependent cell.")
        center = _solve_numerators(
            matrix, tuple(_dot(edge, edge) for edge in edges), determinant
        )
        denominator = abs(determinant)

        tied = False
        for i, point in enumerate(source):
            if i in vertices:
                continue
            delta = _difference(point, origin)
            power = denominator * _dot(delta, delta) - 2 * _dot(center, delta)
            if power < 0:
                break
            tied |= power == 0
        else:
            if tied:
                raise AmbiguousGeometry("An empty circumcircle or sphere is shared.")
            yield vertices


@dataclass(frozen=True)
class _Support:
    vertices: tuple[int, ...]
    denominator: int
    linear_parts: tuple[tuple[int, ...], ...]
    offsets: tuple[int, ...]
    bounds: tuple[tuple[int, int], ...]

    @classmethod
    def prepare(cls, source, vertices):
        points = tuple(source[i] for i in vertices)
        bounds = tuple((min(axis), max(axis)) for axis in zip(*points, strict=True))
        if len(points) == 1:
            return cls(vertices, 1, (), (), bounds)
        origin, *others = points
        edges = tuple(_difference(point, origin) for point in others)
        gram = tuple(tuple(_dot(a, b) for b in edges) for a in edges)
        determinant = _determinant(gram)
        columns = (
            _solve_numerators(gram, column, determinant)
            for column in zip(*edges, strict=True)
        )
        linear_parts = tuple(zip(*columns, strict=True))
        offsets = tuple(-_dot(row, origin) for row in linear_parts)
        return cls(vertices, determinant, linear_parts, offsets, bounds)

    def weights(self, query):
        others = tuple(
            offset + _dot(row, query)
            for row, offset in zip(self.linear_parts, self.offsets, strict=True)
        )
        return (self.denominator - sum(others), *others)


def _weighted_numerators(values, indices, weights):
    return tuple(
        _dot(column, weights)
        for column in zip(*(values[i] for i in indices), strict=True)
    )


@dataclass(frozen=True)
class ExactMatch:
    """Integer barycentric weights for the query or its closest hull point."""

    indices: tuple[int, ...]
    weights: tuple[int, ...]
    denominator: int
    inside: bool

    def apply(self, values, *, scale=1):
        """Evaluate integer-valued columns, rounding only the final output."""
        numerators = _weighted_numerators(values, self.indices, self.weights)
        return tuple(
            float(Fraction(value, self.denominator * scale)) for value in numerators
        )


class ExactDelaunay:
    """Exhaustive small-cloud reference with exact geometric predicates.

    Coordinates are integer grid indices with a common positive spacing on
    every axis. General position makes the triangulation unique. Fractional
    results are represented by integer numerators and positive denominators.
    """

    def __init__(self, source):
        self.source = tuple(tuple(map(index, point)) for point in source)
        dimension = len(self.source[0]) if self.source else 0
        self.dimension = dimension
        if (
            dimension not in (2, 3)
            or len(self.source) <= dimension
            or any(len(point) != dimension for point in self.source)
            or len(set(self.source)) != len(self.source)
        ):
            raise AmbiguousGeometry("Use distinct 2D or 3D points spanning a simplex.")
        cells = tuple(_delaunay_cells(self.source, dimension))
        if {i for cell in cells for i in cell} != set(range(len(self.source))):
            raise RuntimeError("The exact triangulation does not cover every source.")
        facets = Counter(
            face for cell in cells for face in combinations(cell, dimension)
        )
        if any(count > 2 for count in facets.values()):
            raise RuntimeError("The exact triangulation has a nonmanifold facet.")
        boundary = {
            support
            for face, count in facets.items()
            if count == 1
            for size in range(1, dimension + 1)
            for support in combinations(face, size)
        }
        self._interior = tuple(_Support.prepare(self.source, cell) for cell in cells)
        self._boundary = tuple(
            _Support.prepare(self.source, support) for support in sorted(boundary)
        )

    @property
    def cell_count(self):
        return len(self._interior)

    def locate(self, target):
        query = tuple(map(index, target))
        for support in self._interior:
            if any(
                q < low or q > high
                for q, (low, high) in zip(query, support.bounds, strict=True)
            ):
                continue
            weights = support.weights(query)
            if min(weights) >= 0:
                return ExactMatch(support.vertices, weights, support.denominator, True)

        best = None
        best_numerator, best_denominator = 0, 1
        for support in self._boundary:
            weights = support.weights(query)
            if min(weights) < 0:
                continue
            projected = _weighted_numerators(self.source, support.vertices, weights)
            denominator = support.denominator
            distance = sum(
                (x - denominator * q) ** 2
                for x, q in zip(projected, query, strict=True)
            )
            squared_denominator = denominator**2
            if (
                best is None
                or distance * best_denominator < best_numerator * squared_denominator
            ):
                best = ExactMatch(support.vertices, weights, denominator, False)
                best_numerator, best_denominator = distance, squared_denominator
        if best is None:
            raise RuntimeError("The exact hull has no admissible closest point.")
        return best
