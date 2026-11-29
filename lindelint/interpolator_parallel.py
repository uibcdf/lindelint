import numpy as np
from numba import njit, prange

from .interpolator_vectorized import InterpolatorVectorized


@njit(parallel=True)
def _apply_weights(indices, weights, fields):
    result = np.zeros((len(indices), fields.shape[1]))
    for row in prange(len(indices)):
        for slot in range(indices.shape[1]):
            index = indices[row, slot]
            weight = weights[row, slot]
            if index >= 0 and weight != 0:
                for column in range(fields.shape[1]):
                    result[row, column] += weight * fields[index, column]
    return result


class InterpolatorParallel:
    """Apply shared interpolation weights to fields with Numba."""

    def __init__(self, points, properties):
        self._v_engine = InterpolatorVectorized(points, properties)
        self.points = self._v_engine.points
        self.properties = self._v_engine.properties
        self.dim = self._v_engine.dim
        self.n_points = self._v_engine.n_points
        self.dim_properties = self._v_engine.dim_properties

    def do_your_thing(self, query_points):
        if self.dim == 2:
            return self._v_engine.do_your_thing(query_points)
        indices, weights, _ = self._v_engine._locate(query_points)
        return _apply_weights(
            indices, weights, self.properties.astype(float, copy=False)
        )
