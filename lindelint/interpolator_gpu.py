from .interpolator_vectorized import InterpolatorVectorized

try:
    import cupy as cp

    HAS_CUPY = True
except ModuleNotFoundError as error:
    if error.name != "cupy":
        raise
    HAS_CUPY = False


def _has_cuda_device():
    if not HAS_CUPY:
        return False
    runtime = cp.cuda.runtime
    try:
        return runtime.getDeviceCount() > 0
    except runtime.CUDARuntimeError:
        return False


class InterpolatorGPU:
    """Apply shared interpolation weights to 3D fields with CuPy."""

    def __init__(self, points, properties):
        self._v_engine = InterpolatorVectorized(points, properties)
        self.points = self._v_engine.points
        self.properties = self._v_engine.properties
        self.dim = self._v_engine.dim
        self.n_points = self._v_engine.n_points
        self.dim_properties = self._v_engine.dim_properties

        if HAS_CUPY and self.dim == 3:
            self.cp_properties = cp.asarray(self.properties, dtype=float)

    def do_your_thing(self, points):
        if not HAS_CUPY or self.dim == 2:
            return self._v_engine.do_your_thing(points)
        indices, weights, _ = self._v_engine._locate(points)
        node_indices = cp.asarray(indices.clip(0))
        coefficients = cp.asarray(weights)
        node_properties = cp.where(
            coefficients[..., None] != 0, self.cp_properties[node_indices], 0.0
        )
        return cp.asnumpy(cp.einsum("ij,ijk->ik", coefficients, node_properties))
