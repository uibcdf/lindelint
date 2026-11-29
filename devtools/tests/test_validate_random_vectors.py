import json

import numpy as np
import pytest

from devtools import validate_random_vectors as validator
from devtools.vector_anomaly_cases import anomaly_cases
from devtools.vector_reference import AmbiguousGeometry, ExactDelaunay


@pytest.mark.parametrize(
    ("query", "projected", "expected"),
    [
        ((1, 1), (1, 1), (2, 2)),
        ((-2, 1), (0, 1), (0, 1)),
        ((4, 4), (2, 2), (3, 5)),
        ((5, -1), (4, 0), (9, 3)),
    ],
)
def test_exact_triangle_vector_values(query, projected, expected):
    reference = ExactDelaunay(((0, 0), (4, 0), (0, 4)))
    vectors = ((1, -1), (9, 3), (-3, 7))
    match = reference.locate(query)
    assert match.apply(reference.source) == projected
    assert match.apply(vectors) == expected
    assert match.inside == (query == projected)


@pytest.mark.parametrize(
    ("query", "projected", "expected"),
    [
        ((1, 1, 1), (1, 1, 1), (4, 2, 2.5)),
        ((1, 1, -2), (1, 1, 0), (2, 3, 1)),
        ((2, -1, -3), (2, 0, 0), (4, 0, 0)),
        ((6, -1, -3), (4, 0, 0), (6, -4, 2)),
        ((3, 3, 3), (4 / 3, 4 / 3, 4 / 3), (14 / 3, 4 / 3, 4)),
    ],
)
def test_exact_tetrahedron_vector_values(query, projected, expected):
    reference = ExactDelaunay(((0, 0, 0), (4, 0, 0), (0, 4, 0), (0, 0, 4)))
    vectors = ((2, 4, -2), (6, -4, 2), (-2, 8, 6), (10, 0, 4))
    match = reference.locate(query)
    assert match.apply(reference.source) == projected
    assert match.apply(vectors) == expected
    assert match.inside == (query == projected)


def test_nonaffine_vectors_on_two_triangles():
    reference = ExactDelaunay(((0, 0), (4, 0), (0, 4), (4, 5)))
    vectors = ((0, 0), (0, 0), (0, 0), (17, -3))
    assert reference.cell_count == 2
    assert reference.locate((1, 1)).apply(vectors) == (0, 0)
    assert reference.locate((3, 3)).apply(vectors) == (6.8, -1.2)
    assert reference.locate((2, 2)).apply(vectors) == (0, 0)


def test_nonaffine_vectors_on_two_tetrahedra():
    reference = ExactDelaunay(((0, 0, 0), (4, 0, 0), (0, 4, 0), (1, 1, 8), (1, 1, -8)))
    zero = (0, 0, 0)
    vectors = (zero, zero, zero, (8, -16, 32), (-8, 24, 0))
    assert reference.cell_count == 2
    assert reference.locate((1, 1, 2)).apply(vectors) == (2, -4, 8)
    assert reference.locate((1, 1, -2)).apply(vectors) == (-2, 6, 0)
    assert reference.locate((1, 1, 0)).apply(vectors) == zero


def test_reference_reports_nonunique_delaunay():
    with pytest.raises(AmbiguousGeometry, match="circumcircle"):
        ExactDelaunay(((0, 0), (4, 0), (0, 4), (4, 4)))


def test_vector_audit_retains_and_replays_a_failure(tmp_path, monkeypatch):
    class WrongVectors:
        def __init__(self, source, vectors, *, engine):
            self.dimension = vectors.shape[1]

        def do_your_thing(self, queries):
            return np.zeros((len(queries), self.dimension))

    monkeypatch.setattr(validator.lindelint, "Interpolator", WrongVectors)
    first = tmp_path / "first.json"
    assert (
        validator.main(
            [
                "--case",
                "simplex-2d-1",
                "--engine",
                "vectorized",
                "--output",
                str(first),
            ]
        )
        == 1
    )
    report = json.loads(first.read_text())
    case = report["cases"][0]
    assert case["query_count"] == 100
    assert case["source_count"] == 3
    assert case["reference_support_counts"]["inside"] > 0
    assert case["results"][0]["status"] == "failed"

    def no_sampling(*args):
        pytest.fail("Replay should use the original sampled coordinates and vectors.")

    monkeypatch.setattr(validator, "generate", no_sampling)
    second = tmp_path / "second.json"
    assert validator.main(["--replay", str(first), "--output", str(second)]) == 1
    assert json.loads(second.read_text())["cases"] == report["cases"]
    with pytest.raises(SystemExit) as raised:
        validator.main(["--replay", str(first), "--seed", "1"])
    assert raised.value.code == 2


def test_vector_audit_can_sample_beyond_the_default_five_situations(tmp_path):
    output = tmp_path / "extended.json"
    assert (
        validator.main(
            [
                "--profile",
                "simplex",
                "--trials",
                "6",
                "--case",
                "simplex-2d-6",
                "--engine",
                "prepared",
                "--output",
                str(output),
            ]
        )
        == 0
    )
    report = json.loads(output.read_text())
    assert report["trials_per_group"] == 6
    assert [case["name"] for case in report["cases"]] == ["simplex-2d-6"]


@pytest.mark.parametrize("dimension", (2, 3))
def test_offset_cases_keep_the_same_cloud_queries_and_vectors(dimension):
    generators = anomaly_cases()
    origin = f"anomaly-{dimension}d-offset-control"
    translated = f"anomaly-{dimension}d-offset-34"
    baseline, _ = validator.generate_anomaly(origin, generators[origin], 61039)
    shifted, _ = validator.generate_anomaly(translated, generators[translated], 61039)
    offset = shifted.coordinate_grid * 2**34
    np.testing.assert_array_equal(shifted.source - offset, baseline.source)
    np.testing.assert_array_equal(shifted.queries - offset, baseline.queries)
    np.testing.assert_array_equal(shifted.vectors, baseline.vectors)


@pytest.mark.parametrize("dimension", (2, 3))
def test_boundary_probes_straddle_faces_at_the_smallest_dyadic_step(dimension):
    name = f"anomaly-{dimension}d-hull-crossings"
    case, reference = validator.generate_anomaly(name, anomaly_cases()[name], 61039)
    assert case.coordinate_grid == 2**48
    exterior = next(q for q in case.queries if q[0] == -1 and (q[1:] > 0).all())
    interior = exterior.copy()
    interior[0] = 1
    assert np.any((case.queries == interior).all(axis=1))
    assert reference.locate(interior).inside
    match = reference.locate(exterior)
    assert not match.inside
    projected = match.apply(reference.source, scale=case.coordinate_grid)
    np.testing.assert_array_equal(projected[1:], exterior[1:] / case.coordinate_grid)
    assert projected[0] == 0.0


def test_directed_replay_preserves_the_coordinate_scale(tmp_path, monkeypatch):
    captured = []

    class WrongVectors:
        def __init__(self, source, vectors, *, engine):
            self.dimension = vectors.shape[1]
            captured.append(source.copy())

        def do_your_thing(self, queries):
            captured.append(queries.copy())
            return np.zeros((len(queries), self.dimension))

    monkeypatch.setattr(validator.lindelint, "Interpolator", WrongVectors)
    report = tmp_path / "directed.json"
    assert (
        validator.main(
            [
                "--profile",
                "anomalies",
                "--case",
                "anomaly-2d-thin-40",
                "--engine",
                "vectorized",
                "--output",
                str(report),
            ]
        )
        == 1
    )
    data = json.loads(report.read_text())
    assert data["includes_anomalies"]
    assert data["cases"][0]["fixture"]["coordinate_grid"] == 2**52
    assert validator.main(["--replay", str(report)]) == 1
    np.testing.assert_array_equal(captured[0], captured[2])
    np.testing.assert_array_equal(captured[1], captured[3])
