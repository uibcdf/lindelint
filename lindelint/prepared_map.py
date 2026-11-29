from dataclasses import dataclass, field
from math import prod

import numpy as np
from argdigest import arg_digest
from scipy.sparse import csr_matrix

from ._geometry import _DelaunayGeometry
from ._pyunitwizard import puw
from .interpolator_vectorized import _support_matrix


def _coordinates(points, coordinate_unit):
    if puw.is_quantity(points):
        if coordinate_unit is None:
            raise ValueError(
                "Quantity coordinates require an explicit coordinate_unit."
            )
        points = puw.get_value(points, to_unit=coordinate_unit)
    points = np.asarray(points)
    if points.dtype.kind not in "fiu":
        raise ValueError("Coordinates must contain finite real numbers.")
    points = np.asarray(points, dtype=np.float64)
    if not np.isfinite(points).all():
        raise ValueError("Coordinates must contain finite real numbers.")
    return points


def _readonly(array):
    return np.frombuffer(array.tobytes(), dtype=array.dtype).reshape(array.shape)


def _apply(matrix, values):
    if puw.is_quantity(values):
        raise TypeError("Pass field magnitudes as arrays in the desired output unit.")
    values = np.asarray(values)
    if not values.ndim or values.shape[0] != matrix.shape[1]:
        raise ValueError(f"The leading field axis must have length {matrix.shape[1]}.")
    if values.dtype.kind not in "biufc":
        raise TypeError("Fields must contain numeric values.")
    trailing_shape = values.shape[1:]
    result = matrix @ values.reshape(matrix.shape[1], prod(trailing_shape))
    return result.reshape((matrix.shape[0], *trailing_shape))


@dataclass(frozen=True, slots=True, init=False, eq=False, repr=False)
class PreparedMap:
    """Reusable interpolation between fixed, ordered coordinate arrays.

    Source and destination coordinates have shape (N, D) and (M, D), with D
    equal to 2 or 3. Bare arrays use a common coordinate unit. For physical
    quantities, provide coordinate_unit to convert both inputs explicitly.

    Each row of indices and weights records its support on the original source axis.
    Index -1 with zero weight denotes an unused slot. The kind is "anchor",
    "simplex", "face", "edge" or "vertex". Exterior points are projected onto
    the nearest point of the convex hull. Exact anchors receive their own
    unit-weight row.

    The projected coordinates and distances are magnitudes in coordinate_unit
    (or in the input arrays' common unit). The map owns its geometry.
    """

    indices: np.ndarray = field(repr=False)
    weights: np.ndarray = field(repr=False)
    kinds: np.ndarray = field(repr=False)
    projected_points: np.ndarray = field(repr=False)
    distances: np.ndarray = field(repr=False)
    coordinate_unit: str | None
    _source_points: np.ndarray = field(repr=False)
    _destination_points: np.ndarray = field(repr=False)
    _matrix: csr_matrix = field(repr=False)

    @arg_digest()
    def __init__(self, source_points, destination_points, *, coordinate_unit=None):
        if coordinate_unit is not None:
            if not isinstance(coordinate_unit, str):
                raise TypeError("coordinate_unit must be a unit string.")
            puw.unit(coordinate_unit)
        source = _readonly(_coordinates(source_points, coordinate_unit))
        destination = _readonly(_coordinates(destination_points, coordinate_unit))
        if source.ndim != 2 or source.shape[1] not in (2, 3):
            raise ValueError("Source coordinates must have shape (N, 2) or (N, 3).")
        dimension = source.shape[1]
        if destination.ndim != 2 or destination.shape[1] != dimension:
            raise ValueError("Source and destination coordinate dimensions must agree.")
        geometry = _DelaunayGeometry(source)
        local_destination = geometry.to_local(destination)
        exact_projection = {}
        indices, weights, kinds = geometry._locate(
            destination, local_destination, exact_projection=exact_projection
        )
        matrix = _support_matrix(indices, weights, len(source))
        local_projection = matrix @ geometry.local_points
        projected = geometry.from_local(local_projection)
        interior = np.isin(kinds, ("simplex", "anchor"))
        projected[interior] = destination[interior]
        distances = np.zeros(len(destination))
        with np.errstate(over="ignore"):
            distances[~interior] = np.ldexp(
                np.hypot.reduce(
                    local_destination[~interior] - local_projection[~interior], axis=1
                ),
                geometry._exponent,
            )
        for row, (closest, distance) in exact_projection.items():
            projected[row], distances[row] = closest, distance
        if not np.isfinite(distances).all():
            raise ValueError(
                "Destination distances exceed the supported numerical range."
            )
        object.__setattr__(self, "indices", _readonly(indices))
        object.__setattr__(self, "weights", _readonly(weights))
        object.__setattr__(self, "kinds", _readonly(kinds))
        object.__setattr__(self, "projected_points", _readonly(projected))
        object.__setattr__(self, "distances", _readonly(distances))
        object.__setattr__(self, "coordinate_unit", coordinate_unit)
        object.__setattr__(self, "_source_points", source)
        object.__setattr__(self, "_destination_points", destination)
        object.__setattr__(self, "_matrix", matrix)

    @arg_digest()
    def matches_geometry(
        self, source_points, destination_points, *, coordinate_unit=None
    ):
        """Check exact ordered coordinates in the map's declared unit.

        Repeat the unit declaration used to create this map, including None for
        bare coordinates without a declared unit. Incoming quantities are
        converted to that unit before comparison. The comparison uses the
        normalized float64 magnitudes used by the interpolation.
        """
        if coordinate_unit is not None and not isinstance(coordinate_unit, str):
            raise TypeError("coordinate_unit must be a unit string.")
        if coordinate_unit != self.coordinate_unit:
            return False
        return np.array_equal(
            self._source_points, _coordinates(source_points, coordinate_unit)
        ) and np.array_equal(
            self._destination_points, _coordinates(destination_points, coordinate_unit)
        )

    @arg_digest()
    def apply(self, values):
        """Interpolate a scalar field or fields on the leading source axis."""
        return _apply(self._matrix, values)

    @arg_digest()
    def adjoint(self, loads):
        """Accumulate destination loads on the source axis with the same weights."""
        return _apply(self._matrix.T, loads)
