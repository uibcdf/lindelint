# Testing strategy

Run the local suite with `python -m pytest` in the test environment. The
test profile includes Numba. The pytest configuration in `pyproject.toml`
registers the test markers and rejects unknown markers.

| Check | Evidence |
| --- | --- |
| `python -m pytest -m smoke` | Public entry points and a seeded CPU engine comparison. |
| `python -m pytest -m physical` | Analytic interpolation, independent hull projection, numerical contracts, and geometry regressions. |
| `python -m pytest -m integration` | Actual CuPy execution when CuPy and a CUDA device are available. The test reports a skip when CuPy is absent or the runtime reports zero devices. |
| `python -m pytest tests/physical/test_geometry_regressions.py` | Verify the cube, grid, thin-box, translation and hull-crossing regressions. |

## Optional engines and unit policy

`tests/test_engine_selection.py` covers automatic CPU fallback when an
optional backend is absent, when a backend import fails and when CUDA
reports zero devices or a runtime error. It also exercises explicit
requests for the same unavailable backend.

`tests/test_unit_policy.py` starts fresh processes to check two import
orders. A configured process keeps the application's form, parser,
standard units and provenance. An unconfigured process receives the
MolSysSuite defaults. The check uses the same Lindelint source or
installed package as its parent test.

## Independent geometric checks

Inside a simplex, affine fields reproduce their value at the query. Outside,
coordinate fields reconstruct the Euclidean closest point on the convex hull,
and the affine reference is evaluated at that projected point. The small-cloud
oracle enumerates affinely independent subsets of the source points and tests
the orthogonal projection onto each subset's affine span. It selects the
closest feasible convex combination without using Qhull or a LinDelInt
classification. The rectangular-grid and thin-box fixtures also use the
analytic coordinate-wise projection.

The tests exercise both dimensions, ordered and reordered arrays, rotation,
translation and uniform scaling. They check all queries, including generated
interior points. A piecewise affine field tests continuity across a common
simplex boundary. Separate checks cover exact copies of non-affine anchor
values, finite weights and partition of unity, distance and support metadata,
the adjoint identity, unit handling, empty inputs and invalid coordinates.

CPU parity tests use fixed seeds and explicit tolerances. Each engine applies
weights from the same geometry implementation. The independent references
check that geometry, and the CuPy routing simulation and device check
exercise the optional engine.
[Independent oracle](../tests/physical/test_geometry_oracle.py) ·
[Prepared map contracts](../tests/physical/test_prepared_map.py) ·
[Engine checks](../tests/test_engine_selection.py)

## Geometry regressions

The regression module checks the original failure fixtures and the second
cube edge case found during the correction study. It also covers
distance reporting and classification on both sides of the hull, large
translations and coincident anchors with agreeing or conflicting values.

| Fixture | Expected result | Result before correction |
| --- | --- | --- |
| Eight corners of the unit cube | Projection to `(0.2, 0, 0.45)` | Projection to the opposite face at `y = 1` on the prepared, vectorized and parallel paths. |
| Full-rank 3 × 3 × 3 grid | Evaluate the affine coordinate field inside and outside the box | `PreparedMap` rejects the hull as degenerate. |
| Box of height `1e-7` with its center included | Preserve the normalized height `0.25` when projecting onto the side | Returns about `0.255886`. |

The baseline and corrected regressions were run on Linux with Python 3.14,
NumPy 2.5.5, SciPy 1.18.1 and Numba 0.68.1.
[Regression fixtures](../tests/physical/test_geometry_regressions.py) ·
[Geometry correction study](geometry_correction_study.md) ·
[3D geometry qualification](https://git.uibcdf.org/MolI/lindelint/issues/3)

## Reproducible geometry sweep

Run the diagnostic validator from the source checkout in the test environment.
The quick profile uses 10 geometries. The extended profile uses 34 and adds
translated, rotated and reordered boxes, more scales and thin axes, and
multiple point-cloud seeds. The defaults exercise the prepared, vectorized
and parallel routes. Select `--engine gpu` in an environment with CuPy and
a CUDA device.

```bash
python -m devtools.validate_geometry --profile extended --output /tmp/lindelint-audit.json
python -m devtools.validate_geometry --profile extended --list-cases
python -m devtools.validate_geometry --replay /tmp/lindelint-audit.json --case 3d-rotated
```

The sweep uses exact box projections and the independent exhaustive reference
for small point clouds. It checks coordinate and constant fields, prescribed
sample values at anchors, and, for prepared maps, support replay, weights,
distances, classification and the adjoint identity. Coordinate fields are
normalized to the generating geometry so that errors along a thin axis
remain visible. Comparisons of physical coordinates also allow for the
resolution of the stored floating-point coordinates.

A failed comparison or engine error returns exit status 1. The JSON records
each failed check's tolerance, worst index and values, errors by execution
phase, warnings, environment and source hashes. Failure records contain the
complete ordered inputs and independent references. Replay uses those arrays
with the saved engines and tolerance unless overridden. Changing the seed
only affects generated cloud fixtures.

The Linux/Python 3.14 extended run evaluated 34 geometries on three routes.
Of the 102 combinations, 60 passed, 26 gave numerical mismatches and 16
raised errors. Unit-width translated boxes were rejected in both dimensions
at an offset of `2**24`. The rotated 3D box yielded an error of 1.0 in a
normalized coordinate component and negative weights as low as about
`-1.19e-7` on prepared support. Thin 2D boxes also produced incorrect
projection and interior classification. These observations apply to the
recorded inputs and local provider versions.
[Validator](../devtools/validate_geometry.py) ·
[Independent small-cloud reference](../devtools/geometry_reference.py)

## Random vector fields against exact interpolation

Run the vector audit with the installed test dependencies from the source
checkout. Each row uses five independent anchored geometries by default.
Every anchor has an independently sampled two- or three-component vector. The query
sample combines random convex mixtures of the anchors and uniform draws
in a padded bounding box. This exercises the interior and the exterior.
`--trials` changes the number of geometries in each row while keeping
the query count per geometry fixed.

| Profile | Dimension | Anchors per situation | Queries per situation |
| --- | --- | ---: | ---: |
| `simplex` | 2D | 3 | 100 |
| `simplex` | 3D | 4 | 1,000 |
| `larger` | 2D | 48 | 2,000 |
| `larger` | 3D | 32 | 4,000 |

```bash
python -m devtools.validate_random_vectors --output /tmp/lindelint-vectors.json
python -m devtools.validate_random_vectors --trials 20 --seed 61039 --output /tmp/lindelint-vectors-expanded.json
python -m devtools.validate_random_vectors --profile simplex --seed 81722
python -m devtools.validate_random_vectors --replay /tmp/lindelint-vectors.json
```

The exact reference uses integer coordinates and vector components on
a binary grid. It enumerates the Delaunay cells by testing the empty
circumcircle or circumsphere property, with exact geometric predicates.
The generator retries mathematically ambiguous anchor sets and records
the attempt count. For each exterior query, the reference checks the
admissible projections onto boundary faces, segments and vertices and
chooses the least squared distance using integer arithmetic. Barycentric
weights and vector sums remain rational until conversion of the final
answers to floating point. Hand-computed cases check interior and exterior
projections, and two-cell fixtures check vectors that vary across simplices.
[Delaunay empty-sphere property](https://doc.cgal.org/latest/Triangulation_3/index.html)

The default run compares every component for both profiles through
`PreparedMap`, the vectorized engine and the parallel engine. The default
absolute tolerance is `1e-11` for vector components sampled in `[-1, 1]`.
The report includes geometry and engine provenance, measured regions,
maximum component errors and complete integer fixtures for any failures.
Use replay on a report with saved failures. The earlier geometry sweep
exercises structured and nearly singular inputs.
[Vector validator](../devtools/validate_random_vectors.py) ·
[Exact reference](../devtools/vector_reference.py) ·
[Reference tests](../devtools/tests/test_validate_random_vectors.py)

The Linux/Python 3.14 runs with seeds 55109 and 81722 each evaluated
35,500 queries across 20 situations. All 60 case/engine combinations
passed for each seed. The largest absolute component errors were
`7.83e-15` and `3.82e-14`, respectively. Each invocation took about
27–29 seconds on one Intel Xeon E5-2630 v4 core, including imports
and Numba compilation. Both runs exercised interior queries and exterior
projections onto edges, faces and vertices.

The larger sample with seed 61039 and 20 trials per row evaluated 80
geometries and 142,000 queries. The exact reference classified 56,857
queries as interior and 85,143 as exterior. All 240 case/engine
combinations passed. The largest absolute vector component error was
`1.33e-13` in `larger-3d-14` on the vectorized engine. The full command
took about 84 seconds on one CPU core. Geometry-dependent failures can
affect several queries on one triangulation, so the independent geometry
count and the query count describe different evidence.

### Directed vector stress cases

Append 32 directed situations to the 80-geometry run, or run the directed
cases by themselves.

```bash
python -m devtools.validate_random_vectors --trials 20 --seed 61039 --anomalies --output /tmp/lindelint-directed-vectors.json
python -m devtools.validate_random_vectors --profile anomalies --seed 61039
python -m devtools.validate_random_vectors --replay /tmp/lindelint-directed-vectors.json --case anomaly-3d-spherical-34
```

In both dimensions these cases include almost rank-deficient clouds with
one axis scaled down by `2**-20` through `2**-40`, almost cocircular or
cospherical shells, two almost coincident anchors, lightly perturbed grids
with and without rotation, and translations of the same cloud by `2**24`
and `2**34` with an unshifted control. Separate queries cross a shared simplex
boundary and the convex hull near faces, edges and vertices, down to a step
of `2**-48`. Exact Delaunay predicates select unambiguous triangulations
on the stored dyadic coordinates.

Failure fixtures preserve the coordinate grid so both evaluators receive
the same representable inputs on replay. The vector tolerance stays at
`1e-11` by default. Physical coordinate checks allow for the spacing of
the stored float64 coordinates. The prepared route checks classification
in both directions and records the independent distance range of any
missed exterior queries. A classification discrepancy close to the numerical
boundary can occur with a passing vector comparison.
[Directed case generators](../devtools/vector_anomaly_cases.py)

The initial Linux/Python 3.14 run evaluated 112 situations and 150,137
queries in about 80 seconds on one CPU core. The original 80 geometries
reproduced all 240 passing case/engine comparisons. The 32 directed
situations added 8,137 queries. They gave 46 passing comparisons, 38
mismatches and 12 construction errors across the three engines.

The largest absolute vector-component error was 1.44 in the 3D cloud
with a pair of anchors separated by `2**-42`. In the almost cospherical
`anomaly-3d-spherical-34` case, the exact reference and the vectorized
geometry used different tetrahedra for an interior query. One component
was `-0.5381483661` in the reference and `0.4826864701` in the prepared
map. The shifted controls reproduced numerical construction failures in
both dimensions. The hull-crossing cases found 11 exterior classification
discrepancies in 2D and 47 in 3D, at distances between about `2e-15` and
`6.2e-15`. The vector comparisons passed for those boundary probes.
The cospherical, close-pair and hull-crossing results were reproduced
from the saved integer fixtures.

The corrected implementation passed the same 112 situations and 150,137
queries on all three CPU routes in 84 seconds. It also passed the 34-case
extended sweep. The regression suite now checks the original failure
fixtures with ordinary assertions.
[Corrected results and preparation timings](geometry_correction_study.md#corrected-implementation-2026-11-29)
