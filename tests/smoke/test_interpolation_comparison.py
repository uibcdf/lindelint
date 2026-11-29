import numpy as np
import pytest

from lindelint import Interpolator


@pytest.mark.smoke
def test_compare_engines_3d():
    rng = np.random.default_rng(71218)
    anchors = rng.random((20, 3))
    fields = rng.random((20, 3))
    queries = np.vstack((anchors.mean(axis=0), rng.uniform(-0.25, 1.25, size=(256, 3))))

    vectorized = Interpolator(anchors, fields, engine="vectorized")
    parallel = Interpolator(anchors, fields, engine="parallel")
    auto = Interpolator(anchors, fields)
    assert auto.engine_type == parallel.engine_type == "parallel"
    expected = vectorized.do_your_thing(queries)
    np.testing.assert_allclose(
        parallel.do_your_thing(queries), expected, rtol=0, atol=1e-12
    )
    np.testing.assert_allclose(
        auto.do_your_thing(queries), expected, rtol=0, atol=1e-12
    )
