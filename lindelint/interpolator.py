import smonitor
from argdigest import arg_digest
from depdigest import is_installed

from .interpolator_vectorized import InterpolatorVectorized


def _automatic_engine(dimension):
    if is_installed("numba"):
        try:
            from .interpolator_parallel import InterpolatorParallel
        except (ImportError, OSError):
            pass
        else:
            return "parallel", InterpolatorParallel

    if dimension == 3 and is_installed("cupy"):
        try:
            from .interpolator_gpu import InterpolatorGPU, _has_cuda_device
        except (ImportError, OSError):
            pass
        else:
            if _has_cuda_device():
                return "gpu", InterpolatorGPU

    return "vectorized", InterpolatorVectorized


class Interpolator:
    """
    High-level interface for Linear Delaunay Interpolation.
    Selects an available execution engine automatically by default.
    """

    @arg_digest()
    def __init__(self, points, properties, engine="auto"):

        self.points = points
        self.properties = properties

        # --- SMonitor Diagnostic: Dimension Check ---
        dim = points.shape[1]
        if dim not in [2, 3]:
            smonitor.emit_from_catalog(
                "LDL-E001",
                extra={"dimension": dim},
                source="lindelint.Interpolator",
            )
            raise ValueError(
                f"LinDelInt only works in 2D or 3D space. Current dimension: {dim}"
            )

        if engine == "auto":
            engine, backend = _automatic_engine(dim)
        elif engine == "parallel":
            if not is_installed("numba"):
                raise ImportError("Numba is required for the 'parallel' engine.")
            from .interpolator_parallel import InterpolatorParallel

            backend = InterpolatorParallel
        elif engine == "gpu":
            if not is_installed("cupy"):
                raise ImportError("CuPy is required for the 'gpu' engine.")
            from .interpolator_gpu import InterpolatorGPU

            backend = InterpolatorGPU
        else:
            backend = InterpolatorVectorized
            engine = (
                "sequential (vectorized fallback)"
                if engine == "sequential"
                else "vectorized"
            )
        self._engine = backend(points, properties)
        self.engine_type = engine

    def do_your_thing(self, points):
        """
        Performs interpolation.
        """
        import time

        t_start = time.time()

        result = self._engine.do_your_thing(points)

        t_end = time.time()
        smonitor.emit(
            "INFO",
            "lindelint.interpolator.do_your_thing",
            source="lindelint.Interpolator",
            extra={
                "n_points": points.shape[0],
                "engine": self.engine_type,
                "time": t_end - t_start,
            },
        )

        return result
