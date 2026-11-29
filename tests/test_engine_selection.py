from types import SimpleNamespace

import numpy as np
import pytest

from lindelint import Interpolator, interpolator_gpu


def test_auto_uses_vectorized_when_optional_engines_are_absent(monkeypatch):
    monkeypatch.setattr("lindelint.interpolator.is_installed", lambda name: False)
    points = np.array([[0.0, 0.0], [1.0, 0.0], [0.0, 1.0]])
    query = np.array([[0.2, 0.3], [0.4, 0.9], [-0.2, -0.3]])
    interpolator = Interpolator(points, points)
    assert interpolator.engine_type == "vectorized"
    np.testing.assert_allclose(
        interpolator.do_your_thing(query),
        [[0.2, 0.3], [0.25, 0.75], [0.0, 0.0]],
        atol=1e-14,
    )
    for engine, dependency in (("parallel", "Numba"), ("gpu", "CuPy")):
        with pytest.raises(ImportError, match=dependency):
            Interpolator(points, points, engine=engine)


@pytest.mark.parametrize("dim", [2, 3])
def test_gpu_delegates_boundary_projection(monkeypatch, dim):
    numpy_cupy = SimpleNamespace(
        asarray=np.asarray,
        asnumpy=np.asarray,
        einsum=np.einsum,
        where=np.where,
    )
    monkeypatch.setattr(interpolator_gpu, "cp", numpy_cupy, raising=False)
    monkeypatch.setattr(interpolator_gpu, "HAS_CUPY", True)
    source = np.vstack((np.zeros(dim), np.eye(dim)))
    destination = np.array([[0.2, 0.3, 0.1], [0.2, -0.3, 0.1]])[:, :dim]
    engine = interpolator_gpu.InterpolatorGPU(source, source)
    np.testing.assert_allclose(
        engine.do_your_thing(destination), np.maximum(destination, 0.0)
    )


@pytest.mark.integration
def test_cupy_on_a_cuda_device_matches_analytic_projection():
    try:
        from cupy import cuda
    except ModuleNotFoundError as error:
        if error.name != "cupy":
            raise
        pytest.skip("CuPy is unavailable")
    if cuda.runtime.getDeviceCount() == 0:
        pytest.skip("No CUDA device is visible")

    anchors = np.vstack((np.zeros(3), np.eye(3)))
    query = np.array([[0.2, 0.3, 0.1], [0.2, -0.3, 0.1], [0.35, -0.4, -0.5]])
    actual = Interpolator(anchors, anchors, engine="gpu").do_your_thing(query)
    np.testing.assert_allclose(actual, np.maximum(query, 0.0), rtol=0, atol=1e-12)
