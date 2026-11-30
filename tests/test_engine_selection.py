import sys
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


@pytest.mark.parametrize(
    ("dependency", "engine"), [("numba", "parallel"), ("cupy", "gpu")]
)
def test_auto_uses_vectorized_when_an_optional_backend_cannot_import(
    monkeypatch, dependency, engine
):
    monkeypatch.setattr(
        "lindelint.interpolator.is_installed", lambda name: name == dependency
    )
    monkeypatch.setitem(sys.modules, f"lindelint.interpolator_{engine}", None)
    points = np.vstack((np.zeros(3), np.eye(3)))
    query = np.array([[0.2, 0.3, 0.1], [0.2, -0.3, 0.1]])

    interpolator = Interpolator(points, points)
    assert interpolator.engine_type == "vectorized"
    np.testing.assert_allclose(
        interpolator.do_your_thing(query), np.maximum(query, 0.0)
    )
    with pytest.raises(ImportError):
        Interpolator(points, points, engine=engine)


@pytest.mark.parametrize(
    "runtime_error", [False, True], ids=["zero-devices", "cuda-error"]
)
def test_auto_uses_vectorized_when_cuda_is_unavailable(monkeypatch, runtime_error):
    class DeviceUnavailable(RuntimeError):
        pass

    def get_device_count():
        if runtime_error:
            raise DeviceUnavailable("CUDA device unavailable")
        return 0

    def upload(*args, **kwargs):
        raise DeviceUnavailable("CUDA device unavailable")

    runtime = SimpleNamespace(
        getDeviceCount=get_device_count, CUDARuntimeError=DeviceUnavailable
    )
    monkeypatch.setattr(
        "lindelint.interpolator.is_installed", lambda name: name == "cupy"
    )
    monkeypatch.setattr(interpolator_gpu, "HAS_CUPY", True)
    monkeypatch.setattr(
        interpolator_gpu,
        "cp",
        SimpleNamespace(asarray=upload, cuda=SimpleNamespace(runtime=runtime)),
        raising=False,
    )
    points = np.vstack((np.zeros(3), np.eye(3)))
    query = np.array([[0.2, 0.3, 0.1], [0.2, -0.3, 0.1]])

    interpolator = Interpolator(points, points)
    assert interpolator.engine_type == "vectorized"
    np.testing.assert_allclose(
        interpolator.do_your_thing(query), np.maximum(query, 0.0)
    )
    with pytest.raises(DeviceUnavailable, match="CUDA device unavailable"):
        Interpolator(points, points, engine="gpu")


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
    if not interpolator_gpu.HAS_CUPY:
        pytest.skip("CuPy is unavailable")
    if not interpolator_gpu._has_cuda_device():
        pytest.skip("No CUDA device is visible")

    anchors = np.vstack((np.zeros(3), np.eye(3)))
    query = np.array([[0.2, 0.3, 0.1], [0.2, -0.3, 0.1], [0.35, -0.4, -0.5]])
    actual = Interpolator(anchors, anchors, engine="gpu").do_your_thing(query)
    np.testing.assert_allclose(actual, np.maximum(query, 0.0), rtol=0, atol=1e-12)
