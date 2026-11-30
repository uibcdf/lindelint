from itertools import product

import numpy as np
import pytest
from scipy.spatial import QhullError

from lindelint import Interpolator, PreparedMap
from lindelint._geometry import _DelaunayGeometry

pytestmark = pytest.mark.physical
CUBE = np.array(list(product((0.0, 1.0), repeat=3)))


def test_vectorized_interpolates_a_two_dimensional_triangle():
    anchors = np.vstack((np.zeros(2), np.eye(2)))
    query = np.array([[0.25, 0.25]])
    interpolator = Interpolator(anchors, anchors[:, :1], engine="vectorized")
    np.testing.assert_array_equal(interpolator.do_your_thing(query), [[0.25]])


@pytest.mark.parametrize("engine", ("prepared", "vectorized", "parallel"))
def test_cube_projects_to_the_near_face(engine):
    target = np.array([[0.2, -0.25, 0.45], [1.0, 0.0, 1.0 + 2.0**-24]])
    expected = np.clip(target, 0.0, 1.0)
    if engine == "prepared":
        actual = PreparedMap(CUBE, target).apply(CUBE)
    else:
        actual = Interpolator(CUBE, CUBE, engine=engine).do_your_thing(target)
    np.testing.assert_allclose(actual, expected, rtol=0, atol=1e-12)


@pytest.mark.parametrize("size", (3, 4))
def test_prepared_map_accepts_a_full_rank_3d_grid(size):
    source = np.array(list(product(np.linspace(0, 1, size), repeat=3)))
    target = np.array([[0.2, 0.4, 0.3], [0.3, -0.25, 0.7]])
    mapping = PreparedMap(source, target)
    np.testing.assert_allclose(
        mapping.apply(source), np.clip(target, 0.0, 1.0), rtol=0, atol=1e-12
    )


def test_exact_reconstruction_accepts_a_thousand_grid_anchors(monkeypatch):
    def unavailable_candidate(*args, **kwargs):
        raise QhullError("Exercise exact reconstruction independently of SciPy.")

    monkeypatch.setattr("lindelint._geometry.Delaunay", unavailable_candidate)
    source = np.array(list(product(range(10), repeat=3)), dtype=float)
    target = np.array([[0.125, 1.25, 5.5], [9.125, 2.5, 3.75], [8.0, -0.25, 9.5]])
    mapping = PreparedMap(source, target)
    expected = np.clip(target, 0.0, 9.0)
    np.testing.assert_allclose(mapping.apply(source), expected, rtol=0, atol=1e-12)
    np.testing.assert_allclose(
        mapping.distances, np.linalg.norm(target - expected, axis=1), rtol=0, atol=1e-12
    )


def test_tied_grid_preserves_non_affine_values_under_reordering():
    source = np.array(list(product((0.0, 0.5, 1.0), repeat=3)))
    target = np.array([[0.15, 0.4, 0.3], [0.3, -0.25, 0.7], [0.25, 0.25, 0.25]])
    values = np.random.default_rng(17).normal(size=(len(source), 2))
    order = np.random.default_rng(27).permutation(len(source))
    reference = PreparedMap(source, target).apply(values)
    reordered = PreparedMap(source[order], target).apply(values[order])
    np.testing.assert_allclose(reordered, reference, rtol=0, atol=1e-14)


def test_thin_box_preserves_the_affine_field_on_its_side():
    source = np.vstack((CUBE, [0.5, 0.5, 0.5]))
    scale = [1.0, 1.0, 1e-7]
    query = np.array([[1.2, 0.6, 0.25]])
    # Evaluate the field normalized to the height of the box. This measures
    # accuracy along the thin axis rather than the absolute distance alone.
    mapping = PreparedMap(source * scale, query * scale)
    np.testing.assert_allclose(mapping.apply(source[:, 2]), [0.25], rtol=0, atol=1e-8)


@pytest.mark.parametrize("dimension", (2, 3))
def test_large_coordinate_offsets_preserve_projection_and_distances(dimension):
    points = np.vstack(
        (np.zeros(dimension), np.eye(dimension), np.full(dimension, 0.125))
    )
    queries = np.array([[0.125, 0.125, 0.25], [-0.25, 0.5, 0.125]])[:, :dimension]
    offset = 2.0**34
    mapping = PreparedMap(points + offset, queries + offset)
    expected = np.maximum(queries, 0.0)
    np.testing.assert_allclose(mapping.apply(points), expected, rtol=0, atol=1e-14)
    np.testing.assert_array_equal(mapping.projected_points - offset, expected)
    np.testing.assert_allclose(mapping.distances, [0.0, 0.25], rtol=0, atol=1e-14)


def test_exact_classification_and_distance_on_either_side_of_hull():
    source = np.vstack((np.zeros(3), np.eye(3)))
    step = np.nextafter(0.0, 1.0)
    queries = np.array([[-step, 0.25, 0.25], [step, 0.25, 0.25], [0.5, 0.25, 0.25]])
    mapping = PreparedMap(source, queries)
    np.testing.assert_array_equal(mapping.kinds, ["face", "simplex", "simplex"])
    np.testing.assert_array_equal(mapping.distances, [step, 0.0, 0.0])
    np.testing.assert_array_equal(mapping.projected_points, np.maximum(queries, 0.0))


def test_exact_projection_hint_must_prove_exterior_location():
    source = np.vstack((np.zeros(3), np.eye(3)))
    locator = _DelaunayGeometry(source)._exact_locator
    step = np.nextafter(0.0, 1.0)
    queries = (
        ([0.25, 0.25, -step], "face", (0, 1, 2)),
        ([0.25, 0.25, 0.0], "simplex", (0, 1, 2, 3)),
        ([0.25, 0.25, 0.125], "simplex", (0, 1, 2, 3)),
        ([0.25, 0.25, 0.75], "face", (1, 2, 3)),
    )
    for coordinates, expected_kind, expected_support in queries:
        query = np.array(coordinates)
        result = locator.locate(query, hint=(0, 1, 2), projection=True)
        assert result == locator.locate(query, projection=True)
        assert result[2] == expected_kind
        assert result[0] == expected_support


def test_interpolator_handles_coincident_sources_with_equal_values():
    source = np.vstack((CUBE, CUBE[0]))
    query = np.array([[0.2, -0.25, 0.45]])
    interpolator = Interpolator(source, source, engine="vectorized")
    np.testing.assert_allclose(interpolator.do_your_thing(query), [[0.2, 0.0, 0.45]])

    values = source.copy()
    values[-1, 0] = 1.0
    with pytest.raises(ValueError, match="identical properties"):
        Interpolator(source, values, engine="vectorized")
