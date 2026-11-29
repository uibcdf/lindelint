import json

import numpy as np
import pytest

from devtools import validate_geometry as validator
from devtools.geometry_reference import closest_points


def test_rotated_box_reference_agrees_with_exhaustive_projection():
    case = next(
        case
        for case in validator.generate_cases("extended")
        if case.name == "3d-rotated"
    )
    queries = slice(None, None, 73)
    independent = closest_points(case.source, case.queries[queries])
    np.testing.assert_allclose(independent, case.projected[queries], rtol=0, atol=1e-11)


def test_report_replays_exact_inputs_and_keeps_mismatches_visible(
    tmp_path, monkeypatch
):
    class BadInterpolator:
        def __init__(self, source, values, *, engine):
            self.columns = values.shape[1]

        def do_your_thing(self, queries):
            result = np.zeros((len(queries), self.columns))
            result[0, 0] = np.nan
            return result

    monkeypatch.setattr(validator.lindelint, "Interpolator", BadInterpolator)
    output = tmp_path / "report.json"
    assert (
        validator.main(
            [
                "--case",
                "2d-corners",
                "--engine",
                "vectorized",
                "--output",
                str(output),
            ]
        )
        == 1
    )
    first = json.loads(output.read_text())
    result = first["cases"][0]["results"][0]
    assert result["status"] == "failed"
    assert result["checks"][0]["nonfinite"] == 1
    assert result["checks"][0]["worst"]["actual"] is None

    def no_regeneration(*args):
        pytest.fail("Replaying must use the saved arrays.")

    monkeypatch.setattr(validator, "generate_cases", no_regeneration)
    repeated = tmp_path / "replay.json"
    assert validator.main(["--replay", str(output), "--output", str(repeated)]) == 1
    second = json.loads(repeated.read_text())
    assert first["cases"] == second["cases"]


def test_missing_backend_is_an_error(tmp_path, monkeypatch):
    def missing(*args, **kwargs):
        raise ImportError("Test backend unavailable")

    monkeypatch.setattr(validator.lindelint, "Interpolator", missing)
    output = tmp_path / "report.json"
    assert (
        validator.main(
            [
                "--case",
                "2d-centered",
                "--engine",
                "parallel",
                "--output",
                str(output),
            ]
        )
        == 1
    )
    record = json.loads(output.read_text())["cases"][0]
    assert record["results"][0]["error"] == {
        "phase": "construction",
        "type": "ImportError",
        "message": "Test backend unavailable",
    }
    assert "fixture" in record
