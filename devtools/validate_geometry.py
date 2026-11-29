"""Sweep LinDelInt geometries against independent references and save failures."""

import argparse
import json
import warnings
from collections import Counter
from dataclasses import dataclass, fields
from itertools import product
from pathlib import Path

import numpy as np

import lindelint
from devtools.geometry_reference import closest_points
from devtools.validation_support import CPU_ENGINES, compare_arrays, environment

SCHEMA = "lindelint.geometry-audit/1"


@dataclass(frozen=True)
class GeometryCase:
    name: str
    family: str
    source: np.ndarray
    queries: np.ndarray
    projected: np.ndarray
    source_coordinates: np.ndarray
    expected_coordinates: np.ndarray
    interior: np.ndarray

    def fixture(self):
        data = {item.name: getattr(self, item.name) for item in fields(self)}
        return {
            key: value.tolist() if isinstance(value, np.ndarray) else value
            for key, value in data.items()
        }

    @classmethod
    def from_fixture(cls, fixture):
        case = cls(
            fixture["name"],
            fixture["family"],
            *(
                np.array(fixture[key], dtype=float)
                for key in (
                    "source",
                    "queries",
                    "projected",
                    "source_coordinates",
                    "expected_coordinates",
                )
            ),
            np.array(fixture["interior"], dtype=bool),
        )
        if (
            case.source.ndim != 2
            or case.source.shape[1] not in (2, 3)
            or len(case.source) <= case.source.shape[1]
            or case.queries.ndim != 2
            or case.queries.shape[1:] != case.source.shape[1:]
            or case.projected.shape != case.queries.shape
            or case.source_coordinates.shape != case.source.shape
            or case.expected_coordinates.shape != case.queries.shape
            or case.interior.shape != (len(case.queries),)
        ):
            raise ValueError(f"Invalid array shapes in fixture {case.name!r}.")
        for array in (
            case.source,
            case.queries,
            case.projected,
            case.source_coordinates,
            case.expected_coordinates,
        ):
            if not np.isfinite(array).all():
                raise ValueError(f"Non-finite coordinates in fixture {case.name!r}.")
        return case


def _box_cases(dimension, extended):
    corners = np.array(list(product((0.0, 1.0), repeat=dimension)))
    lattice = np.array(list(product((0.0, 0.5, 1.0), repeat=dimension)))
    centered = np.vstack((corners, np.full(dimension, 0.5)))
    unit = np.eye(dimension)
    origin = np.zeros(dimension)
    rng = np.random.default_rng(1843 + dimension)
    rotation, _ = np.linalg.qr(rng.normal(size=(dimension, dimension)))

    specs = [
        ("corners", "box", corners, unit, origin),
        ("grid", "grid", lattice, unit, origin),
        ("centered", "box", centered, unit, origin),
        (
            "thin-1e-7",
            "thin-box",
            centered,
            np.diag([1.0] * (dimension - 1) + [1e-7]),
            origin,
        ),
    ]
    if extended:
        specs.extend(
            [
                (
                    "reordered",
                    "box",
                    corners[rng.permutation(len(corners))],
                    unit,
                    origin,
                ),
                ("rotated", "box", centered, rotation, np.arange(dimension) * 2.0),
                ("small", "scale", centered, unit * 2.0**-20, origin),
                ("large", "scale", centered, unit * 2.0**20, origin),
                ("offset-2p24", "offset", centered, unit, np.full(dimension, 2.0**24)),
                ("offset-2p34", "offset", centered, unit, np.full(dimension, 2.0**34)),
            ]
        )
        for height in (1e-4, 1e-9, 1e-11):
            linear = np.diag([1.0] * (dimension - 1) + [height])
            specs.append((f"thin-{height:g}", "thin-box", centered, linear, origin))

    eps = 2.0**-24
    axis = (-0.25, -eps, 0.0, eps, 0.25, 0.5, 0.75, 1.0 - eps, 1.0, 1.0 + eps, 1.25)
    grid = np.array(list(product(axis, repeat=dimension)))
    probes = np.vstack(
        (grid, np.array([[0.2, -0.25, 0.45], [1.2, 0.6, 0.25]])[:, :dimension])
    )
    for label, family, axes, linear, offset in specs:
        source = axes @ linear + offset
        queries = probes @ linear + offset
        # The generated queries may round after translation. Use the stored
        # coordinates when constructing the reference, including boundary ties.
        inverse = np.linalg.inv(linear)
        local = (queries - offset) @ inverse
        expected = np.clip(local, 0.0, 1.0)
        interior = ((local > eps / 4) & (local < 1.0 - eps / 4)).all(axis=1)
        yield GeometryCase(
            f"{dimension}d-{label}",
            family,
            source,
            queries,
            expected @ linear + offset,
            (source - offset) @ inverse,
            expected,
            interior,
        )


def _cloud_case(dimension, seed):
    rng = np.random.default_rng(seed)
    anchors = rng.normal(size=(8, dimension))
    coefficients = rng.uniform(0.2, 1.0, size=(12, len(anchors)))
    coefficients /= coefficients.sum(axis=1, keepdims=True)
    probes = np.vstack((coefficients @ anchors, 2 * rng.normal(size=(64, dimension))))
    expected = closest_points(anchors, probes)
    rotation, _ = np.linalg.qr(rng.normal(size=(dimension, dimension)))
    offset = np.arange(1.0, dimension + 1.0)
    source_order = rng.permutation(len(anchors))
    query_order = rng.permutation(len(probes))
    return GeometryCase(
        f"{dimension}d-cloud-{seed}",
        "cloud",
        anchors[source_order] @ rotation + offset,
        probes[query_order] @ rotation + offset,
        expected[query_order] @ rotation + offset,
        anchors[source_order],
        expected[query_order],
        query_order < len(coefficients),
    )


def generate_cases(profile, seeds=None):
    extended = profile == "extended"
    if seeds is None:
        seeds = (7301, 81722, 55109, 71218) if extended else (7301,)
    for dimension in (2, 3):
        yield from _box_cases(dimension, extended)
        for seed in seeds:
            yield _cloud_case(dimension, seed)


def _map_checks(mapping, case, destination, expected_projection, values, actual, atol):
    span = float(np.ptp(case.source, axis=0).max())
    resolution = float(np.spacing(np.abs(destination).max()))
    coordinate_atol = max(atol * span, 8 * resolution)
    distances = np.linalg.norm(destination - expected_projection, axis=1)
    measured_exterior = np.isin(mapping.kinds, ("face", "edge", "vertex"))
    required_exterior = distances > coordinate_atol
    expected_anchor = np.arange(len(case.source))
    invalid_indices = (mapping.indices < -1) | (mapping.indices >= len(case.source))
    loads = np.cos(np.arange(actual.size, dtype=float)).reshape(actual.shape)
    adjoint_loads = mapping.adjoint(loads)
    # Use the size of the summands for the inner-product tolerance, even when
    # signed loads nearly cancel in the sum.
    left = actual * loads
    right = values * adjoint_loads
    work_scale = max(1.0, float(np.abs(left).sum()), float(np.abs(right).sum()))
    checks = [
        compare_arrays(
            "projected_coordinates",
            mapping.projected_points,
            expected_projection,
            coordinate_atol,
        ),
        compare_arrays("hull_distances", mapping.distances, distances, coordinate_atol),
        compare_arrays(
            "exterior_classification",
            measured_exterior[required_exterior].astype(int),
            np.ones(required_exterior.sum()),
            0.0,
        ),
        compare_arrays(
            "interior_classification",
            np.isin(
                mapping.kinds[: len(case.queries)][case.interior], ("anchor", "simplex")
            ).astype(int),
            np.ones(case.interior.sum()),
            0.0,
        ),
        compare_arrays(
            "partition_of_unity",
            mapping.weights.sum(axis=1),
            np.ones(len(destination)),
            atol,
        ),
        compare_arrays(
            "negative_weights",
            np.minimum(mapping.weights, 0),
            np.zeros_like(mapping.weights),
            atol,
        ),
        compare_arrays(
            "support_index_bounds",
            invalid_indices.astype(int),
            np.zeros(mapping.indices.shape),
            0.0,
        ),
        compare_arrays(
            "unused_slots",
            np.where(mapping.indices == -1, mapping.weights, 0.0),
            np.zeros_like(mapping.weights),
            0.0,
        ),
        compare_arrays(
            "exact_anchor_index",
            mapping.indices[-len(case.source) :, 0],
            expected_anchor,
            0.0,
        ),
        compare_arrays(
            "exact_anchor_classification",
            (mapping.kinds[-len(case.source) :] == "anchor").astype(int),
            np.ones(len(case.source)),
            0.0,
        ),
        compare_arrays(
            "adjoint_inner_product",
            left.sum() / work_scale,
            right.sum() / work_scale,
            atol,
        ),
    ]
    if not invalid_indices.any():
        support = case.source[np.maximum(mapping.indices, 0)]
        reconstructed = np.einsum("ij,ijk->ik", mapping.weights, support)
        checks.append(
            compare_arrays(
                "support_replay", reconstructed, expected_projection, coordinate_atol
            )
        )
    return checks


def evaluate(case, engine, atol):
    """Evaluate one backend with raw numeric outcomes and execution diagnostics."""
    count = len(case.source)
    queries = np.vstack((case.queries, case.source))
    reference = np.vstack((case.projected, case.source))
    coordinates = np.vstack((case.expected_coordinates, case.source_coordinates))
    tag = np.sin(np.arange(count))
    values = np.column_stack((np.ones(count), case.source_coordinates, tag))
    result = {"engine": engine, "status": "passed", "checks": []}
    with warnings.catch_warnings(record=True) as emitted:
        warnings.simplefilter("always")
        phase = "construction"
        try:
            if engine == "prepared":
                mapping = lindelint.PreparedMap(case.source, queries)
                phase = "evaluation"
                actual = mapping.apply(values)
            else:
                interpolator = lindelint.Interpolator(
                    case.source, values, engine=engine
                )
                phase = "evaluation"
                actual = interpolator.do_your_thing(queries)
            phase = "comparison"
            if actual.shape != (len(queries), values.shape[1]):
                raise ValueError(f"Invalid field output shape {actual.shape}.")
            checks = [
                compare_arrays(
                    "constant_field", actual[:, 0], np.ones(len(queries)), atol
                ),
                compare_arrays(
                    "affine_coordinate_fields", actual[:, 1:-1], coordinates, atol
                ),
                compare_arrays(
                    "sample_values_at_anchors", actual[-count:, -1], tag, atol
                ),
            ]
            if engine == "prepared":
                checks.extend(
                    _map_checks(mapping, case, queries, reference, values, actual, atol)
                )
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


def audit(cases, engines, atol):
    records = []
    for case in cases:
        results = [evaluate(case, engine, atol) for engine in engines]
        record = {
            "name": case.name,
            "family": case.family,
            "source_count": len(case.source),
            "destination_count": len(case.queries) + len(case.source),
            "results": results,
        }
        if any(result["status"] != "passed" for result in results):
            record["fixture"] = case.fixture()
        records.append(record)
    return records


def _print_summary(records):
    counts = Counter(result["status"] for row in records for result in row["results"])
    print(
        f"{len(records)} geometries | {counts['passed']} passed | {counts['failed']} mismatched | {counts['error']} errors"
    )
    for row in records:
        for result in row["results"]:
            if result["status"] == "error":
                error = result["error"]
                print(
                    f"{row['name']} / {result['engine']} / {error['phase']}: {error['type']}"
                )
            elif result["status"] == "failed":
                labels = ", ".join(
                    check["name"]
                    for check in result["checks"]
                    if check["status"] != "passed"
                )
                print(f"{row['name']} / {result['engine']}: {labels}")
    return int(bool(counts["failed"] or counts["error"]))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=("quick", "extended"), default="quick")
    parser.add_argument(
        "--seed",
        type=int,
        action="append",
        help="Override the cloud seeds. Repeat to add seeds.",
    )
    parser.add_argument("--engine", choices=(*CPU_ENGINES, "gpu"), action="append")
    parser.add_argument(
        "--case",
        action="append",
        help="Select an exact case name. Repeat to select several.",
    )
    parser.add_argument("--list-cases", action="store_true")
    parser.add_argument(
        "--output", type=Path, help="Write results and full failure fixtures as JSON."
    )
    parser.add_argument(
        "--replay", type=Path, help="Use failure fixtures from an earlier audit."
    )
    parser.add_argument(
        "--atol", type=float, help="Absolute tolerance in normalized field units."
    )
    args = parser.parse_args(argv)
    if args.replay and args.output and args.replay.resolve() == args.output.resolve():
        parser.error("Use a different output path when replaying a report.")
    if args.seed and any(seed < 0 for seed in args.seed):
        parser.error("Seeds must be nonnegative.")

    previous = {}
    try:
        if args.replay:
            previous = json.loads(args.replay.read_text())
            if previous["schema"] != SCHEMA:
                raise ValueError("Unsupported geometry audit schema.")
            cases = [
                GeometryCase.from_fixture(row["fixture"])
                for row in previous["cases"]
                if "fixture" in row
            ]
        else:
            seeds = list(dict.fromkeys(args.seed)) if args.seed else None
            cases = list(generate_cases(args.profile, seeds))
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.error(str(error))
    if args.case:
        names = {case.name for case in cases}
        if missing := set(args.case) - names:
            parser.error(f"Unknown case names: {', '.join(sorted(missing))}")
        cases = [case for case in cases if case.name in args.case]
    if not cases:
        parser.error("No geometry fixtures to evaluate.")
    if args.list_cases:
        print("\n".join(case.name for case in cases))
        return 0
    atol = args.atol if args.atol is not None else previous.get("atol", 1e-10)
    if not isinstance(atol, (int, float)) or not np.isfinite(atol) or atol <= 0:
        parser.error("Tolerance must be positive and finite.")
    engines = tuple(dict.fromkeys(args.engine or previous.get("engines", CPU_ENGINES)))
    if not engines or any(engine not in (*CPU_ENGINES, "gpu") for engine in engines):
        parser.error("Select at least one supported engine.")
    records = audit(cases, engines, atol)
    if args.output:
        report = {
            "schema": SCHEMA,
            "profile": "replay" if args.replay else args.profile,
            "engines": engines,
            "atol": atol,
            "environment": environment(
                Path(__file__), Path(__file__).with_name("geometry_reference.py")
            ),
            "cases": records,
        }
        args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    return _print_summary(records)


if __name__ == "__main__":
    raise SystemExit(main())
