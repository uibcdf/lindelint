from itertools import product
from pathlib import Path
from runpy import run_path

import numpy as np
import pytest

from lindelint import Interpolator, PreparedMap

pytestmark = pytest.mark.physical
ATOL = 1e-11
closest_points = run_path(
    str(Path(__file__).resolve().parents[2] / "devtools/geometry_reference.py")
)["closest_points"]


def _affine_fields(points):
    slope = np.arange(1, points.shape[1] + 1)
    return np.column_stack((np.ones(len(points)), points, 2.0 + points @ slope))


@pytest.mark.parametrize("dimension", (2, 3))
@pytest.mark.parametrize(
    ("scale", "seed"),
    [(1.0, 7301), (2.0**-12, 81722), (2.0**12, 55109)],
    ids=["unit", "small", "large"],
)
def test_geometry_against_independent_closest_points(dimension, scale, seed):
    rng = np.random.default_rng(seed)
    anchors = rng.normal(size=(8, dimension))
    mixtures = rng.uniform(0.2, 1.0, size=(8, len(anchors)))
    mixtures /= mixtures.sum(axis=1, keepdims=True)
    queries = np.vstack((mixtures @ anchors, rng.normal(size=(48, dimension)) * 2.0))
    expected = closest_points(anchors, queries)
    expected_distances = np.linalg.norm(queries - expected, axis=1)
    np.testing.assert_allclose(expected[:8], queries[:8], rtol=0, atol=ATOL)
    assert np.count_nonzero(expected_distances > ATOL) > 20

    rotation, _ = np.linalg.qr(rng.normal(size=(dimension, dimension)))
    offset = scale * np.arange(1.0, dimension + 1.0) * 3.0
    source_order = rng.permutation(len(anchors))
    query_order = rng.permutation(len(queries))
    source = scale * (anchors[source_order] @ rotation) + offset
    destination = scale * (queries[query_order] @ rotation) + offset
    reference = expected[query_order]
    fields = _affine_fields(anchors[source_order])
    expected_fields = _affine_fields(reference)

    mapping = PreparedMap(source, destination)
    np.testing.assert_allclose(
        (mapping.projected_points - offset) @ rotation.T / scale,
        reference,
        rtol=0,
        atol=ATOL,
    )
    np.testing.assert_allclose(
        mapping.distances / scale, expected_distances[query_order], rtol=0, atol=ATOL
    )
    assert np.isfinite(mapping.weights).all()
    assert np.all(mapping.weights >= -ATOL)
    assert np.all((mapping.indices >= -1) & (mapping.indices < len(source)))
    assert np.all(mapping.weights[mapping.indices == -1] == 0)
    np.testing.assert_allclose(mapping.weights.sum(axis=1), 1.0, rtol=0, atol=ATOL)
    np.testing.assert_allclose(
        mapping.apply(fields), expected_fields, rtol=0, atol=ATOL
    )

    for engine in ("vectorized", "parallel"):
        actual = Interpolator(source, fields, engine=engine).do_your_thing(destination)
        np.testing.assert_allclose(
            actual, expected_fields, rtol=0, atol=ATOL, err_msg=engine
        )


@pytest.mark.parametrize("dimension", (2, 3))
def test_piecewise_linear_field_across_a_shared_simplex_boundary(dimension):
    base = np.vstack((np.zeros(dimension), np.eye(dimension)[:-1]))
    peak = np.r_[np.full(dimension - 1, 0.25), 2.0]
    anchors = np.vstack((base, peak, peak * np.r_[np.ones(dimension - 1), -1.0]))
    queries = np.full((5, dimension), 0.2)
    queries[:, -1] = [-0.001, -(2.0**-25), 0.0, 2.0**-25, 0.001]

    def field(points):
        return 1.0 + points[:, 0] + 2.0 * np.abs(points[:, -1])

    values = field(anchors)
    expected = field(queries)
    actual = PreparedMap(anchors, queries).apply(values)
    np.testing.assert_allclose(actual, expected, rtol=0, atol=ATOL)
    for engine in ("vectorized", "parallel"):
        result = Interpolator(anchors, values[:, None], engine=engine).do_your_thing(
            queries
        )
        np.testing.assert_allclose(
            result[:, 0], expected, rtol=0, atol=ATOL, err_msg=engine
        )


@pytest.mark.parametrize("dimension", (2, 3))
def test_prepared_map_reproduces_nonaffine_anchors_in_destination_order(dimension):
    rng = np.random.default_rng(11539)
    anchors = rng.normal(size=(9, dimension))
    order = rng.permutation(len(anchors))
    values = rng.normal(size=(len(anchors), 2, 3))
    mapping = PreparedMap(anchors, anchors[order])
    np.testing.assert_array_equal(mapping.kinds, np.full(len(anchors), "anchor"))
    np.testing.assert_array_equal(mapping.indices[:, 0], order)
    np.testing.assert_array_equal(mapping.apply(values), values[order])


def test_2d_grid_has_analytic_box_projection():
    source = np.array(list(product((0.0, 0.5, 1.0), repeat=2)))
    queries = np.array(list(product((-0.25, 0.0, 0.2, 0.5, 0.75, 1.0, 1.25), repeat=2)))
    expected = np.clip(queries, 0.0, 1.0)
    mapping = PreparedMap(source, queries)
    np.testing.assert_allclose(mapping.apply(source), expected, atol=ATOL, rtol=0)
    direct = Interpolator(source, source, engine="vectorized").do_your_thing(queries)
    np.testing.assert_allclose(direct, expected, atol=ATOL, rtol=0)
