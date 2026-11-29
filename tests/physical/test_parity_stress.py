import numpy as np
import pytest

from lindelint.interpolator_parallel import InterpolatorParallel
from lindelint.interpolator_vectorized import InterpolatorVectorized


def get_engines(points, properties):
    return InterpolatorVectorized(points, properties), InterpolatorParallel(
        points, properties
    )


@pytest.mark.physical
def test_linear_field_reconstruction():
    """Check affine reproduction inside a cube with an interior anchor."""
    rng = np.random.default_rng(44261)
    base_points = np.array(
        [
            [0, 0, 0],
            [1, 0, 0],
            [0, 1, 0],
            [0, 0, 1],
            [1, 1, 0],
            [1, 0, 1],
            [0, 1, 1],
            [1, 1, 1],
            [0.5, 0.5, 0.5],
        ]
    )
    # Property: f(x,y,z) = 2x - 3y + z + 5
    properties = (
        2 * base_points[:, 0] - 3 * base_points[:, 1] + base_points[:, 2] + 5
    ).reshape(-1, 1)

    query_points = rng.random((1000, 3))
    expected_values = (
        2 * query_points[:, 0] - 3 * query_points[:, 1] + query_points[:, 2] + 5
    ).reshape(-1, 1)

    e_vec, e_par = get_engines(base_points, properties)

    res_vec = e_vec.do_your_thing(query_points)
    res_par = e_par.do_your_thing(query_points)

    np.testing.assert_allclose(res_vec, expected_values, rtol=0, atol=1e-12)
    np.testing.assert_allclose(res_par, expected_values, rtol=0, atol=1e-12)


@pytest.mark.physical
def test_dense_grid_boundary_crossing():
    """Compare the CPU engines on a grid spanning the boundary."""
    rng = np.random.default_rng(44262)
    base_points = rng.random((20, 3))
    properties = rng.random((20, 2))

    # Create a grid that spans the space and goes slightly outside
    x = np.linspace(-0.2, 1.2, 30)
    y = np.linspace(-0.2, 1.2, 30)
    z = np.linspace(-0.2, 1.2, 30)
    grid_x, grid_y, grid_z = np.meshgrid(x, y, z)
    query_points = np.stack([grid_x.ravel(), grid_y.ravel(), grid_z.ravel()], axis=1)

    e_vec, e_par = get_engines(base_points, properties)

    res_vec = e_vec.do_your_thing(query_points)
    res_par = e_par.do_your_thing(query_points)

    # Even with thousands of points crossing boundaries, results must match.
    np.testing.assert_allclose(res_vec, res_par, rtol=0, atol=1e-12)


@pytest.mark.physical
def test_numerical_precision_jitter():
    """Compare the CPU engines with perturbed destination coordinates."""
    rng = np.random.default_rng(44263)
    base_points = rng.random((15, 3))
    properties = rng.random((15, 1))
    query_points = rng.random((500, 3))

    # Jitter the points by a microscopic amount
    jitter = rng.uniform(-5e-16, 5e-16, size=query_points.shape)
    query_points_jittered = query_points + jitter

    e_vec, e_par = get_engines(base_points, properties)

    res_vec = e_vec.do_your_thing(query_points_jittered)
    res_par = e_par.do_your_thing(query_points_jittered)

    np.testing.assert_allclose(res_vec, res_par, rtol=0, atol=1e-12)
