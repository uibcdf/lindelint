"""Validate random 2D and 3D vector fields against exact integer geometry."""

import argparse
import json
import warnings
from collections import Counter
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from time import perf_counter

import numpy as np

import lindelint
from devtools.validation_support import CPU_ENGINES, compare_arrays, environment
from devtools.vector_anomaly_cases import anomaly_cases
from devtools.vector_reference import AmbiguousGeometry, ExactDelaunay

SCHEMA = "lindelint.random-vector-audit/1"
GRID = 2**24
PROFILES = {
    "simplex": ((2, 3, 100), (3, 4, 1000)),
    "larger": ((2, 48, 2000), (3, 32, 4000)),
}


@dataclass(frozen=True)
class VectorCase:
    name: str
    source: np.ndarray
    vectors: np.ndarray
    queries: np.ndarray
    attempts: int
    coordinate_grid: int = GRID

    def fixture(self):
        return {
            "name": self.name,
            "source": self.source.tolist(),
            "vectors": self.vectors.tolist(),
            "queries": self.queries.tolist(),
            "attempts": self.attempts,
            "coordinate_grid": self.coordinate_grid,
        }

    @classmethod
    def from_fixture(cls, data):
        source, vectors, queries = (
            np.asarray(data[key]) for key in ("source", "vectors", "queries")
        )
        if (
            source.ndim != 2
            or source.shape[1] not in (2, 3)
            or len(source) <= source.shape[1]
            or vectors.shape != source.shape
            or queries.ndim != 2
            or queries.shape[1] != source.shape[1]
            or not len(queries)
            or any(array.dtype.kind not in "iu" for array in (source, vectors, queries))
        ):
            raise ValueError(
                "Invalid integer source, vector or query array in replay fixture."
            )
        grid = data.get("coordinate_grid", GRID)
        _check_coordinate_grid(source, queries, grid)
        return cls(data["name"], source, vectors, queries, data["attempts"], grid)


def _check_coordinate_grid(source, queries, grid):
    # Every numerator fits in an exact binary64 integer. Division by a
    # power of two then gives the same coordinates to both evaluators.
    if (
        not isinstance(grid, int)
        or grid <= 0
        or grid > 2**53
        or grid & (grid - 1)
        or any(
            array.min() < -(2**53) or array.max() > 2**53 for array in (source, queries)
        )
    ):
        raise ValueError("The coordinate grid must round-trip exactly through float64.")


def _case_specs(profile, trials):
    selected = PROFILES if profile == "all" else (profile,)
    for family in selected:
        for dimension, anchors, queries in PROFILES[family]:
            for trial in range(1, trials + 1):
                name = f"{family}-{dimension}d-{trial}"
                yield name, dimension, anchors, queries, trial


def generate(name, dimension, anchors, query_count, trial, seed):
    rng = np.random.default_rng(
        np.random.SeedSequence((seed, dimension, anchors, trial))
    )
    for attempts in range(1, 11):
        source = rng.integers(-GRID, GRID + 1, size=(anchors, dimension))
        try:
            reference = ExactDelaunay(source)
        except AmbiguousGeometry:
            continue
        break
    else:
        raise RuntimeError(f"Could not sample unambiguous source geometry for {name}.")

    vectors = rng.integers(-GRID, GRID + 1, size=(anchors, dimension))
    inside_count = query_count // 4
    weights = rng.dirichlet(np.ones(anchors), size=inside_count)
    interior = np.rint(weights @ source).astype(np.int64)
    margin = (source.max(axis=0) - source.min(axis=0) + 3) // 4
    scattered = rng.integers(
        source.min(axis=0) - margin,
        source.max(axis=0) + margin + 1,
        size=(query_count - inside_count, dimension),
    )
    queries = np.vstack((interior, scattered))
    rng.shuffle(queries)
    return VectorCase(name, source, vectors, queries, attempts), reference


def generate_anomaly(name, factory, seed):
    # Paired transforms use the same cloud and vector draws. During sampling
    # only the exact reference can reject a mathematically ambiguous fixture.
    design = name.replace("rotated-grid", "near-grid")
    if "-thin-" in design or "-offset-" in design:
        design = design.rsplit("-", 1)[0]
    rng = np.random.default_rng(np.random.SeedSequence((seed, *design.encode())))
    for attempts in range(1, 21):
        source, queries, grid = factory(rng)
        try:
            reference = ExactDelaunay(source)
        except AmbiguousGeometry:
            continue
        break
    else:
        raise RuntimeError(
            f"Could not sample an unambiguous directed geometry for {name}."
        )
    queries = np.unique(queries, axis=0)
    _check_coordinate_grid(source, queries, grid)
    rng.shuffle(queries)
    vectors = rng.integers(-GRID, GRID + 1, source.shape)
    return VectorCase(name, source, vectors, queries, attempts, grid), reference


def _expected(case, reference):
    values = tuple(tuple(map(int, row)) for row in case.vectors)
    expected, projected, regions = [], [], []
    for query in case.queries:
        match = reference.locate(query)
        expected.append(match.apply(values, scale=GRID))
        projected.append(match.apply(reference.source, scale=case.coordinate_grid))
        positive = sum(weight > 0 for weight in match.weights)
        regions.append(
            "inside" if match.inside else ("vertex", "edge", "face")[positive - 1]
        )
    return np.array(expected), np.array(projected), np.array(regions)


def _evaluate(case, engine, expected, projected, regions, atol):
    source = case.source / case.coordinate_grid
    queries = case.queries / case.coordinate_grid
    vectors = case.vectors / GRID
    result = {"engine": engine, "status": "passed", "checks": []}
    phase = "construction"
    with warnings.catch_warnings(record=True) as emitted:
        warnings.simplefilter("always")
        try:
            if engine == "prepared":
                interpolator = lindelint.PreparedMap(source, queries)
                phase = "evaluation"
                actual = interpolator.apply(vectors)
            else:
                interpolator = lindelint.Interpolator(source, vectors, engine=engine)
                phase = "evaluation"
                actual = interpolator.do_your_thing(queries)

            phase = "comparison"
            checks = [compare_arrays("vectors", actual, expected, atol)]
            worst = checks[0].get("worst")
            if worst:
                row = worst["index"][0]
                worst["query"] = queries[row].tolist()
                worst["region"] = regions[row].item()
            if engine == "prepared":
                coordinate_atol = max(
                    atol, 8 * float(np.spacing(np.abs(queries).max()))
                )
                checks.append(
                    compare_arrays(
                        "projected_points",
                        interpolator.projected_points,
                        projected,
                        coordinate_atol,
                    )
                )
                if case.name.startswith("anomaly-"):
                    exterior = regions != "inside"
                    classified = np.isin(interpolator.kinds, ("face", "edge", "vertex"))
                    missed = exterior & ~classified
                    classification = compare_arrays(
                        "exterior_classification",
                        classified.astype(int),
                        exterior.astype(int),
                        0.0,
                    )
                    if missed.any():
                        distances = np.linalg.norm(
                            queries[missed] - projected[missed], axis=1
                        )
                        classification["reference_distance_range"] = [
                            float(distances.min()),
                            float(distances.max()),
                        ]
                    checks.append(classification)
            result["checks"] = checks
            if any(check["status"] != "passed" for check in checks):
                result["status"] = "failed"
        except Exception as error:
            result.update(
                status="error",
                error={
                    "phase": phase,
                    "type": type(error).__name__,
                    "message": str(error),
                },
            )
    result["warnings"] = sorted(
        {f"{warning.category.__name__}: {warning.message}" for warning in emitted}
    )
    return result


def audit_case(case, reference, engines, atol):
    expected, projected, regions = _expected(case, reference)
    results = [
        _evaluate(case, engine, expected, projected, regions, atol)
        for engine in engines
    ]
    record = {
        "name": case.name,
        "dimension": case.source.shape[1],
        "source_count": len(case.source),
        "query_count": len(case.queries),
        "coordinate_grid": case.coordinate_grid,
        "cell_count": reference.cell_count,
        "source_draw_attempts": case.attempts,
        "reference_support_counts": dict(Counter(regions.tolist())),
        "results": results,
    }
    if any(result["status"] != "passed" for result in results):
        record["fixture"] = case.fixture()
    return record


def _summarize(records, elapsed):
    counts = Counter(result["status"] for case in records for result in case["results"])
    vector_errors = [
        check["max_abs"]
        for case in records
        for result in case["results"]
        for check in result["checks"]
        if check["name"] == "vectors" and check.get("max_abs") is not None
    ]
    print(
        f"{len(records)} situations | {sum(case['query_count'] for case in records)} queries "
        f"| {counts['passed']} passed | {counts['failed']} mismatched | {counts['error']} errors "
        f"| {elapsed:.2f} s"
    )
    if vector_errors:
        print(f"Maximum absolute vector component error: {max(vector_errors):.3g}")
    for case in records:
        for result in case["results"]:
            if result["status"] == "error":
                detail = result["error"]
                print(
                    f"{case['name']} / {result['engine']} / {detail['phase']}: {detail['type']}"
                )
            elif result["status"] == "failed":
                labels = ", ".join(
                    check["name"]
                    for check in result["checks"]
                    if check["status"] != "passed"
                )
                print(f"{case['name']} / {result['engine']}: {labels}")
    return int(bool(counts["failed"] or counts["error"]))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--profile", choices=(*PROFILES, "all", "anomalies"), default="all"
    )
    parser.add_argument(
        "--anomalies", action="store_true", help="Append the directed stress cases."
    )
    parser.add_argument(
        "--seed", type=int, help="Master seed for independent situations."
    )
    parser.add_argument(
        "--trials",
        type=int,
        help="Independent geometries per profile and dimension (default: 5).",
    )
    parser.add_argument("--engine", choices=(*CPU_ENGINES, "gpu"), action="append")
    parser.add_argument(
        "--case", action="append", help="Select an exact situation name."
    )
    parser.add_argument(
        "--output", type=Path, help="Write JSON evidence and full failure fixtures."
    )
    parser.add_argument(
        "--replay", type=Path, help="Repeat failure fixtures from a saved report."
    )
    parser.add_argument(
        "--atol", type=float, help="Absolute tolerance per vector component."
    )
    args = parser.parse_args(argv)
    if args.replay and args.output and args.replay.resolve() == args.output.resolve():
        parser.error("Use a different output path when replaying a report.")
    if args.replay and (
        args.seed is not None or args.trials is not None or args.anomalies
    ):
        parser.error("Replay uses the saved fixtures rather than sampling new trials.")
    trials = args.trials if args.trials is not None else 5
    if trials <= 0:
        parser.error("The number of trials must be positive.")
    previous = {}
    try:
        if args.replay:
            previous = json.loads(args.replay.read_text())
            if previous["schema"] != SCHEMA or previous["grid"] != GRID:
                raise ValueError("Unsupported random vector audit schema or grid.")
            fixtures = {
                row["name"]: VectorCase.from_fixture(row["fixture"])
                for row in previous["cases"]
                if "fixture" in row
            }
        else:
            fixtures = {}
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.error(str(error))
    seed = args.seed if args.seed is not None else previous.get("seed", 55109)
    if not isinstance(seed, int) or seed < 0:
        parser.error("Seed must be a nonnegative integer.")
    generators = {}
    if not args.replay:
        if args.profile != "anomalies":
            generators.update(
                (spec[0], partial(generate, *spec, seed))
                for spec in _case_specs(args.profile, trials)
            )
        if args.anomalies or args.profile == "anomalies":
            generators.update(
                (name, partial(generate_anomaly, name, factory, seed))
                for name, factory in anomaly_cases().items()
            )
    cases = fixtures if args.replay else generators
    names = list(dict.fromkeys(args.case)) if args.case else list(cases)
    if not names or set(names) - cases.keys():
        parser.error("Select available cases from the chosen profile or replay file.")
    atol = args.atol if args.atol is not None else previous.get("atol", 1e-11)
    if not isinstance(atol, (int, float)) or not np.isfinite(atol) or atol <= 0:
        parser.error("Tolerance must be positive and finite.")
    engines = tuple(dict.fromkeys(args.engine or previous.get("engines", CPU_ENGINES)))
    if not engines or any(engine not in (*CPU_ENGINES, "gpu") for engine in engines):
        parser.error("Select at least one supported engine.")

    records = []
    start = perf_counter()
    for name in names:
        if args.replay:
            case = fixtures[name]
            reference = ExactDelaunay(case.source)
        else:
            case, reference = generators[name]()
        records.append(audit_case(case, reference, engines, atol))
    elapsed = perf_counter() - start
    if args.output:
        script = Path(__file__)
        report = {
            "schema": SCHEMA,
            "grid": GRID,
            "profile": "replay" if args.replay else args.profile,
            "includes_anomalies": any(name.startswith("anomaly-") for name in names),
            "seed": seed,
            "trials_per_group": previous.get("trials_per_group")
            if args.replay
            else trials,
            "engines": engines,
            "atol": atol,
            "elapsed_s": elapsed,
            "environment": environment(
                script,
                script.with_name("vector_reference.py"),
                script.with_name("vector_anomaly_cases.py"),
            ),
            "cases": records,
        }
        args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    return _summarize(records, elapsed)


if __name__ == "__main__":
    raise SystemExit(main())
