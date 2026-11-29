import numpy as np
import pytest

from lindelint import Interpolator


@pytest.mark.physical
@pytest.mark.parametrize(
    "anchor_order",
    [(0, 1, 2, 3), (2, 4, 3, 0, 1)],
    ids=["single-tetrahedron", "reordered-with-interior-anchor"],
)
def test_vectorized_3d_hull_projection(anchor_order):
    anchors = np.array(
        [
            [0.0, 0.0, 0.0],
            [1.0, 0.0, 0.0],
            [0.0, 1.0, 0.0],
            [0.0, 0.0, 1.0],
            [0.2, 0.2, 0.2],
        ]
    )[list(anchor_order)]
    queries = np.array(
        [
            [0.2, 0.3, 0.1],
            [0.0, 0.0, 1.0],
            [0.2, 0.3, -0.5],
            [0.2, -0.5, 0.3],
            [-0.5, 0.2, 0.3],
            [0.6, 0.6, 0.4],
            [0.35, -0.4, -0.5],
            [-0.4, -0.5, -0.6],
        ]
    )
    # Using the coordinates as properties exposes the actual hull projection.
    expected = np.array(
        [
            [0.2, 0.3, 0.1],
            [0.0, 0.0, 1.0],
            [0.2, 0.3, 0.0],
            [0.2, 0.0, 0.3],
            [0.0, 0.2, 0.3],
            [0.4, 0.4, 0.2],
            [0.35, 0.0, 0.0],
            [0.0, 0.0, 0.0],
        ]
    )
    interpolator = Interpolator(anchors, anchors.copy(), engine="vectorized")
    np.testing.assert_allclose(
        interpolator.do_your_thing(queries), expected, rtol=0.0, atol=1e-12
    )
