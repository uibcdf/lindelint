import numpy as np
import pytest

from lindelint import Interpolator, PreparedMap, pyunitwizard

pytestmark = pytest.mark.physical

TETRAHEDRON = np.array(
    [[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
)


@pytest.mark.parametrize("dim", (2, 3))
def test_prepared_map_support_projection_and_adjoint(dim):
    source = TETRAHEDRON[: dim + 1, :dim].copy()
    interior = np.full(dim, 0.2)
    face_or_edge = interior.copy()
    face_or_edge[-1] = -0.3
    edge = np.array([0.3, -0.3, -0.2])[:dim]
    destination = np.array(
        [source[1], interior, face_or_edge, edge, np.full(dim, -0.2)]
    )
    weights = PreparedMap(source, destination)
    expected = np.maximum(destination, 0.0)
    np.testing.assert_allclose(weights.projected_points, expected, atol=1e-14)
    np.testing.assert_allclose(
        weights.distances, np.linalg.norm(expected - destination, axis=1)
    )
    np.testing.assert_array_equal(
        weights.kinds,
        ["anchor", "simplex", "face" if dim == 3 else "edge", "edge", "vertex"],
    )
    np.testing.assert_array_equal(weights.indices[0], [1] + [-1] * dim)
    np.testing.assert_array_equal(weights.weights[0], [1.0] + [0.0] * dim)
    np.testing.assert_allclose(weights.weights.sum(axis=1), 1.0)

    rng = np.random.default_rng(81722)
    values = rng.normal(size=(len(source), 3, 2))
    loads = rng.normal(size=(len(destination), 3, 2))
    interpolated = weights.apply(values)
    direct = Interpolator(source, values.reshape(len(source), -1), engine="vectorized")
    np.testing.assert_allclose(
        interpolated.reshape(len(destination), -1), direct.do_your_thing(destination)
    )
    np.testing.assert_allclose(
        np.sum(interpolated * loads), np.sum(values * weights.adjoint(loads))
    )
    coefficients = np.array([1.0, -2.0])
    np.testing.assert_allclose(
        weights.apply(values @ coefficients), interpolated @ coefficients
    )
    np.testing.assert_allclose(weights.apply(source[:, 0]), expected[:, 0])

    source[:] = -2
    destination[:] = -3
    np.testing.assert_allclose(weights.apply(values), interpolated)
    with pytest.raises(ValueError):
        weights.indices.setflags(write=True)


@pytest.mark.parametrize("dim", (2, 3))
def test_exterior_projection_is_the_closest_hull_point(dim):
    rng = np.random.default_rng(7301)
    source = rng.normal(size=(16, dim))
    targets = 1.8 * rng.normal(size=(256, dim))
    mapping = PreparedMap(source, targets)
    outside_box = np.any(
        (targets < source.min(axis=0)) | (targets > source.max(axis=0)), axis=1
    )
    assert outside_box.any()
    projected = mapping.projected_points
    assert np.all(mapping.weights >= -1e-12)
    np.testing.assert_allclose(mapping.weights.sum(axis=1), 1.0, rtol=0, atol=1e-12)
    # A convex combination minimizes the distance when its residual has a
    # nonpositive dot product with every direction toward a source vertex.
    directions = source[None, :, :] - projected[:, None, :]
    residuals = targets - projected
    np.testing.assert_allclose(
        mapping.distances, np.linalg.norm(residuals, axis=1), rtol=0, atol=1e-12
    )
    assert np.max(np.einsum("mnd,md->mn", directions, residuals)) < 1e-12


@pytest.mark.parametrize(
    ("source", "message"),
    [
        (TETRAHEDRON[:0], "At least"),
        (np.vstack((TETRAHEDRON, TETRAHEDRON[0])), "distinct"),
        (np.vstack((TETRAHEDRON[:3], [0.4, 0.4, 0.0])), "full dimension"),
    ],
)
def test_invalid_source_geometry(source, message):
    with pytest.raises(ValueError, match=message):
        PreparedMap(source, np.zeros((0, 3)))


def test_near_singular_tetrahedron_and_empty_destinations():
    source = TETRAHEDRON * [1.0, 1.0, 1e-9]
    query = np.array([[0.1, 0.2, 0.3e-9]])
    np.testing.assert_allclose(
        PreparedMap(source, query).apply(source), query, atol=1e-15
    )
    empty_map = PreparedMap(source, np.empty((0, 3)))
    assert empty_map.apply(source).shape == (0, 3)
    assert empty_map.adjoint(np.empty(0)).shape == (4,)
    with pytest.raises(ValueError, match="leading field axis"):
        empty_map.apply(np.zeros(3))


@pytest.mark.parametrize(
    ("query", "message"),
    [
        (np.array([0.2, 0.3, 0.1]), "dimensions must agree"),
        (np.zeros((1, 2)), "dimensions must agree"),
        (np.array([[0.2, np.nan, 0.1]]), "finite real"),
        (np.array([[0.2, np.inf, 0.1]]), "finite real"),
        (np.array([[0.2, 0.3j, 0.1]]), "finite real"),
    ],
    ids=["flat", "wrong-dimension", "nan", "infinite", "complex"],
)
def test_prepared_map_rejects_invalid_destinations(query, message):
    with pytest.raises(ValueError, match=message):
        PreparedMap(TETRAHEDRON, query)


def test_prepared_map_checks_the_adjoint_destination_axis():
    mapping = PreparedMap(TETRAHEDRON, np.array([[0.2, 0.3, 0.1]]))
    with pytest.raises(ValueError, match="leading field axis must have length 1"):
        mapping.adjoint(np.zeros((2, 3)))


def test_quantity_coordinates_use_the_explicit_coordinate_unit():
    with pyunitwizard.context(standard_units=["angstrom", "fs"]):
        source = pyunitwizard.quantity(TETRAHEDRON, "nm")
        destination = pyunitwizard.quantity(np.array([[2.0, 3.0, -5.0]]), "angstrom")
        mapping = PreparedMap(source, destination, coordinate_unit="nm")
        assert mapping.coordinate_unit == "nm"
        np.testing.assert_allclose(mapping.projected_points, [[0.2, 0.3, 0.0]])
        np.testing.assert_allclose(mapping.distances, [0.5])
        with pytest.raises(ValueError, match="explicit coordinate_unit"):
            PreparedMap(source, destination)


def test_geometry_match_checks_order_units_and_original_values():
    source = TETRAHEDRON.copy()
    destination = np.array([[0.25, 0.25, 0.0], [0.0, 0.0, 1.0]])
    mapping = PreparedMap(source, destination, coordinate_unit="nm")
    assert mapping.matches_geometry(
        source.copy(), destination.copy(), coordinate_unit="nm"
    )
    assert not mapping.matches_geometry(source, destination)
    assert not mapping.matches_geometry(source, destination, coordinate_unit="angstrom")
    assert not mapping.matches_geometry(source[::-1], destination, coordinate_unit="nm")
    assert not mapping.matches_geometry(source, destination[::-1], coordinate_unit="nm")
    assert not mapping.matches_geometry(source, destination[:1], coordinate_unit="nm")

    with pyunitwizard.context(standard_units=["angstrom", "fs"]):
        assert mapping.matches_geometry(
            pyunitwizard.quantity(source, "nm"),
            pyunitwizard.quantity(destination * 10, "angstrom"),
            coordinate_unit="nm",
        )

    source[0, 0] = 0.125
    assert not mapping.matches_geometry(source, destination, coordinate_unit="nm")
    source[0, 0] = 0.0
    destination[0, 0] = np.nextafter(destination[0, 0], np.inf)
    assert not mapping.matches_geometry(source, destination, coordinate_unit="nm")
