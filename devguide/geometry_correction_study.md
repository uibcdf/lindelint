# LinDelInt geometry correction study

The 2026-11-28 study compared isolated geometry changes against the same
independent references used in the test strategy. The immediate priorities are
to center the coordinates and correct the closest-point search. Reliable
Delaunay decisions and reliable interpolation weights require separate checks.
[Testing strategy](testing_strategy.md) ·
[Geometry qualification](https://git.uibcdf.org/MolI/lindelint/issues/3)

## Results on the existing cases

The prototypes ran through `PreparedMap` with temporary process-local changes.
Each column counts geometries, with all the queries in a geometry required to
pass. The 32 directed cases use exact integer predicates and weights for
arbitrary vector fields, with a component tolerance of `1e-11`. The prototype
comparison checks region labels in both directions. The 34 extended cases
use analytic or independent closest-point references and include coordinate
fields normalized along thin axes. Their field tolerance is `1e-10`.
The comparison used Linux, Python 3.14.10, NumPy 2.5.5 and SciPy 1.18.1.
[Exact vector audit](../devtools/validate_random_vectors.py) ·
[Extended affine audit](../devtools/validate_geometry.py)

| Geometry prototype | Directed passes | Vector or projection mismatches | Classification only | Construction errors | Extended passes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original implementation | 14 | 12 | 2 | 4 | 20 of 34 |
| Center and uniformly scale, keep `QJ` | 18 | 12 | 2 | 0 | 24 of 34 |
| Center and uniformly scale, use SciPy defaults | 24 | 5 | 3 | 0 | 22 of 34 |
| Orient hull normals using the source mean, keep the original coordinates and triangulation | 14 | 12 | 2 | 4 | 21 of 34 |
| Center and uniformly scale, use SciPy defaults, orient normals using the source mean | 24 | 5 | 3 | 0 | 28 of 34 |

The last combination also passed all 240 ordinary case/engine comparisons
over 80 geometries and 142,000 queries through `PreparedMap`, `vectorized`
and `parallel`. The worst absolute vector-component error was `5.25e-14`.
That run took 81 seconds on one CPU core, including the exact reference
evaluation on seed 61039.

### Large translations

Centering at the midpoint of the source bounds and dividing every axis by
one power of two recovered all four shifted cases in the directed audit, at
`2**24` and `2**34` in 2D and 3D. It recovered four more shifted cases in the
extended audit with the original Qhull options. The highest vector error on the
four directed translated cases was `6.94e-16`. A common translation and scale
preserve Euclidean closest points, barycentric weights and Delaunay cells in
exact arithmetic. Scaling the axes independently would change the metric.
At large offsets the stored inputs already have limited spatial resolution.
[Qhull precision notes](https://www.qhull.org/html/qh-impre.htm)

### Hull faces, edges and vertices

The cube reproduced four inward-facing normals. Two tetrahedra in the
current triangulation have zero volume in the input coordinates. For the
affected faces the adjacent tetrahedron's opposite vertex can lie on the face,
leaving the sign of the normal undecided. Using the source mean to orient the
normals corrects the original cube on all 1,333 queries, reducing the maximum
coordinate-field error from `1.0` to `2.78e-16`.
[Current hull preparation](../lindelint/interpolator_vectorized.py)

The same test with centered coordinates and SciPy defaults still found a
cube failure with all normals pointing outward. At
`(1, 0, 1 + 2**-24)` the search accepted an edge on `z = 0`; the closest
point is `(1, 0, 1)`. An exhaustive search of the same mesh's boundary
returned the correct projection. A candidate point `p` on the hull is the
closest point to `q` exactly when
`dot(q - p, v - p) <= 0` for every hull vertex `v`. The incorrect edge
violates this condition by about 1 in the unit cube. This check detects a
wrong feature choice even when the candidate has valid-looking weights.

The full-rank 27-point grid exposes a mesh defect. The current candidate
contains 48 zero-volume tetrahedra and five zero-area hull triangles.
Centered SciPy defaults remove those surface triangles but leave 12
zero-volume tetrahedra. The combination with corrected normals passes
the grid's affine queries and anchor checks. A production mesh still
needs valid cell coverage and a boundary derived from those cells.
Deleting zero-area faces from the current list can leave holes.

An isolated exterior prototype projected onto the segments and triangles of
the **exact reference boundary**, considered their admissible subfaces,
and selected the minimum distance. It used QR for weights and extended
precision for distance accumulation. On 4,590 known exterior queries it
reproduced the reference vectors within `3.0e-15`. The oracle supplied both
the boundary and the exterior labels in this experiment. In the large-offset
cases comparison of projected coordinates must allow for rounding when
converting back to the original frame.
[Exact reference boundary and projection](../devtools/vector_reference.py) ·
[Point–triangle distance derivation](https://www.geometrictools.com/Documentation/DistancePoint3Triangle3.pdf)

### Delaunay topology and conditioning

`QJ` perturbs input coordinates before lifting them onto the paraboloid.
That can change the triangulation of the stored coordinates and the value of a
piecewise-linear field. The centered SciPy defaults use Qhull without that
perturbation. They recovered all three nearly cocircular or cospherical cases
that failed in the baseline. For `anomaly-3d-spherical-34`, the symmetric
difference with the exact cell set fell from five cells to zero. Its worst
vector error fell from about `1.02` to `5.55e-16`.
[Qhull options](https://www.qhull.org/html/qh-optq.htm) ·
[SciPy Delaunay](https://docs.scipy.org/doc/scipy/reference/generated/scipy.spatial.Delaunay.html)

Five directed cases still differ numerically after the combined change. They
need two different remedies.

| Case after centering and using SciPy defaults | Diagnostic | Implication |
| --- | --- | --- |
| 2D and 3D clouds with a thin axis scaled by `2**-40` | The cell sets agree with the oracle, but 3 and 7 barycentric transforms, respectively, are nonfinite. | A correct mesh needs a reliable locator and barycentric solve for these cells. |
| 3D close pair separated by `2**-42` | The cell sets agree, and 4 transforms are nonfinite. The maximum vector error remains about `0.76`. QR on the exact supports alone still gave a vector error of about `0.01`. | Check coordinate conditioning and resolve difficult weights in higher precision. |
| 3D perturbed grid | Qhull returns 93 cells against the oracle's 95. Its adjacent-cell empty-sphere checks found zero violations. | Check cell orientation, adjacency and boundary coverage as well as the empty-sphere predicate. |
| Rotated 3D perturbed grid | Both meshes have 95 cells, with 12 differing entries in the symmetric difference. The candidate has 4 exact local empty-sphere violations and 2 nonfinite transforms. | Check topology before trusting the transforms or comparing non-affine values. |

The local empty-sphere diagnostic compares adjacent full-volume cells using
integer determinants on the exact binary values of the coordinates. The
perturbed grid shows why a separate coverage check is necessary. The same
diagnostic was run on local PDB Cα clouds for 181L (162 anchors, 866 tetrahedra)
and 1TCD chain B (249 anchors, 1,465 tetrahedra). The baseline and
centered-default meshes had identical cell sets within each structure and
zero observed local violations. On the centered-default meshes a Python
integer pass took about 46 and 75 ms, respectively, as medians of five scans.
These measurements are for fixed anchor geometry.

### Classification at the boundary

SciPy's `find_simplex` allows a tolerance of `100 * eps` by default in its
inside check. The current prepared route gives zero hull distance to a query
accepted into a simplex. Setting `tol=0` removed the 11 and 47 missed
exterior labels in the axis-aligned 2D and 3D crossing cases. On exact dyadic
queries on oblique facets the same change made `find_simplex` reject
74 of 288 edge points in 2D and 129 of 384 face points in 3D. The default
accepted all those surface points. The directed hull-crossing vector errors
were below `8e-15` with the default tolerance. The centered-default prototype
also routed three queries belonging to the closed hull in the 2D close-pair
case through the boundary search. Their vector and projected-coordinate
errors stayed below `7e-16`.
[SciPy point location](https://docs.scipy.org/doc/scipy/reference/generated/scipy.spatial.Delaunay.find_simplex.html) ·
[Map classification and distances](../lindelint/prepared_map.py)

## Proposed implementation

1. **Center and uniformly scale in shared geometry preparation.** Use the
   same local frame for queries and anchors. Keep exact anchor matching and
   map identity on the original ordered coordinates in their declared unit.
   Reconstruct projected coordinates in the original frame and compute
   distances from local residuals before restoring the common scale. Check
   finite ranges and loss of distinct anchors during normalization. Gate
   this change on the paired translations, scales, units and 80 ordinary
   cases. It can be reviewed independently of a triangulation change.
2. **Correct the exterior search on a validated boundary.** Establish the
   projection implementation first on meshes with independently checked
   coverage, then qualify it on the volume meshes from the next step. Orient
   supporting faces from the interior and validate that the hull encloses the
   sources.
   Derive its segments and triangles from the accepted volume mesh so a
   non-affine field has the same trace when approached from inside and
   outside. Implement minimum-distance projection over those features as the
   reference exterior path. Retain a fast candidate search where its result
   can be checked with feasibility and the closest-point condition. Use a
   stable solve and a higher-precision fallback when competing features or
   the inequality signs are unresolved. Exercise coplanar seams, vertices,
   the cube, the grid, rotated boxes and the analytic thin boxes.
3. **Qualify the unperturbed Delaunay candidate and an exact-predicate route.**
   Check source inclusion, full-volume cells, consistent adjacency and
   coverage, then check ambiguous orientations and empty-circle or
   empty-sphere signs on the stored coordinates. The local predicate result
   assumes a valid triangulation. Recover small general-position clouds with
   exact arithmetic for comparison and evaluate a scalable filtered
   predicate implementation for larger cases. The exhaustive validator
   enumerates every possible cell, which is practical for reference clouds.
   Adaptive predicates can check decisions cheaply away from roundoff limits.
   Benchmark Qhull with those checks and use an exact-predicate triangulator
   as a comparison for cases that need reconstruction. An exact zero can
   represent several valid triangulations. Specify a deterministic tie rule for
   a fixed coordinate frame, independent of input ordering, while
   mapping weights back to the original anchor indices. In an exactly
   cocircular square, either diagonal is valid. A value of 1 at just one
   corner gives 0 or 0.5 at the square center, depending on the diagonal.
   Test that rule separately from agreement on uniquely triangulated cases.
   [Adaptive orientation and in-sphere predicates](https://www.cs.cmu.edu/~quake/robust.html) ·
   [CGAL 3D Delaunay and validity](https://doc.cgal.org/latest/Triangulation_3/index.html#Triangulation_3Delaunay)
4. **Certify point location and weights.** Treat SciPy's cell as a candidate.
   For well-conditioned supports, check finite weights, their sum, geometric
   feasibility and the residual in local coordinates. A small residual
   can still permit large weight errors in a thin cell. Combine the residual
   with a conditioning or forward-error check and recompute signs and
   weights with adaptive precision for ambiguous queries. Decide exterior
   membership using hull geometry with a documented numerical resolution in
   physical units. Test absolute position, thin-axis fields and distance
   together. Give an explicit geometry error if the chosen implementation
   cannot reliably resolve the input.

The acceptance run should exercise the three CPU entry points with a shared
geometry policy, then verify GPU parity on a CUDA device. Require the known
regressions to pass as ordinary tests and run the 34 extended and 112 combined
exact situations. Check anchors, affine and non-affine fields, continuity,
signed hull crossings, projection, distance, weight sums and the adjoint.
Classify any remaining unsupported cases explicitly in the API and qualify
them with tests. Compare construction and repeated map application on the
fixed 181L and 1TCD workloads before choosing a compiled implementation.
[Existing regression fixtures](../tests/physical/test_geometry_regressions.py) ·
[Consumer timing baseline](elastic_network_research.md#elastnetmt-sampling-with-a-prepared-map-2026-11-28)

## Reproduction

```bash
python -m devtools.validate_geometry --profile extended --engine prepared
python -m devtools.validate_random_vectors --profile anomalies --seed 61039 --engine prepared
python -m devtools.validate_random_vectors --trials 20 --seed 61039 --anomalies
```

For the ablations, apply the same coordinate transform to source points
and queries before calling the public API, and invert it for reported physical
coordinates. Compare `qhull_options="QJ"` with SciPy defaults and substitute
`mean(source) - face_origin` for the opposite-vertex direction in face
orientation. Preserve the current edge and vertex search when measuring the
orientation change alone. Compare sorted sets of simplex indices against the
exact directed reference, and inspect nonfinite transforms independently.

## Corrected implementation, 2026-11-29

The CPU geometry prepares a common coordinate frame, checks the unperturbed
SciPy candidate and reconstructs rejected meshes with exact incremental
Delaunay insertion. The exact route uses the stored binary coordinates and
breaks sphere ties by symbolic increments on the lifted heights. Interior
queries use a residual and conditioning check. Exterior queries search the
boundary, with a normal-cone check on the winning projection. Uncertain
results use exact support weights and closest-point decisions. All three
engines and `PreparedMap` use those same weights.
[Architecture](architecture.md) ·
[Bowyer, Computing Dirichlet tessellations](https://doi.org/10.1093/comjnl/24.2.162) ·
[Watson, Computing the n-dimensional Delaunay tessellation](https://doi.org/10.1093/comjnl/24.2.167)

The vector audit passed all 336 case/engine comparisons over 112 geometries
and 150,137 queries in 84.01 seconds on one CPU core. The maximum absolute
component error was `4.62e-14`, or `3.00e-15` within the 32 directed cases.
The separately forced incremental meshes matched the independent enumerator
on all 32 directed geometries. The extended affine audit passed all 102
case/engine comparisons. Additional `4 × 4 × 4`, `5 × 5 × 5` and
`6 × 6 × 6` grids reproduced the analytic projection within `1.12e-16`.
The full local suite gave 94 passed and one skip for unavailable CuPy.
[Validation commands and fixtures](testing_strategy.md)

The fixed molecular benchmark used PDB Cα anchors, the remaining `ATOM`
coordinates as targets and 24 synthetic fields at seed 81722 in nm. Median
times use nine samples on one CPU core. Field values agreed with the earlier
adjacency implementation to within `3.58e-14`, and exterior projections
satisfied the closest-point inequality to within `1.48e-14` nm².

| Structure | Anchors / targets | Earlier map construction | Corrected map construction | Earlier map application | Corrected map application |
| --- | ---: | ---: | ---: | ---: | ---: |
| 181L | 162 / 1,127 | 22.54 ms | 31.31 ms | 0.12 ms | 0.12 ms |
| 1TCD | 497 / 3,321 | 38.51 ms | 83.87 ms | 0.24 ms | 0.26 ms |

The geometry checks increase the cost of preparing a fresh map, especially
on 1TCD. Repeated map application still uses the stored sparse operator.
Exact reconstruction has a work limit on sphere tests.
[Earlier benchmark inputs and timings](artifacts/prepared_map_benchmark_20261128.json) ·
[API limits](api_conventions.md#fixed-geometry-interpolation)

## Local CUDA validation and larger exact meshes

The CUDA integration test passed on a local NVIDIA GeForce RTX 2080 Ti
using Python 3.12.12, NumPy 2.2.6, SciPy 1.16.3 and CuPy 13.6.0 with CUDA
12.9. The 3D vector audit exercised CuPy device arrays on all 56 geometries
and 104,227 queries. It recovered the exact reference vectors within a
maximum component error of `2.88e-14` in 93.92 seconds, including reference
evaluation. The same GPU passed all 17 cases of the 3D extended affine
sweep. The 2D route uses CPU geometry and evaluation.
[CUDA integration test](../tests/test_engine_selection.py)

Integer grids up to `9 × 9 × 9` passed with the earlier exact reconstruction.
The cubic grid, the same grid under an integer rotation and common scale,
and the grid with one axis scaled by `2**-36` all hit the sphere-test work
limit at `10 × 10 × 10`. The fallback now walks through neighboring cells
to locate an insertion seed and visits only adjacent cells to collect the
connected conflict cavity. The mesh still goes through the full geometry
checks before interpolation.
[Conflict-cavity reference](https://doc.cgal.org/4.12.2/Triangulation_3/classCGAL_1_1Delaunay__triangulation__3.html)

| Geometry with 1,000 anchors | Sphere tests before, work limit reached | Sphere tests after, completed |
| --- | ---: | ---: |
| Cubic grid | 1,997,271 | 94,336 |
| Rotated grid | 1,999,300 | 75,766 |
| Thin grid | 1,998,604 | 127,749 |

Each completed case matched the analytic affine field on 101 queries,
including anchors and interior, face, edge and corner points. The analytic
checks passed for all three 2,744-anchor variants, with at most 645,738
sphere tests. The rotated and thin cases of that size completed in a
bounded follow-up after the combined size sweep reached its time budget.
A regression test forces exact reconstruction of the 1,000-anchor grid
independently of the SciPy candidate.
[Large-grid regression](../tests/physical/test_geometry_regressions.py)

The revised incremental meshes matched the independent enumerator on all
64 directed geometries from seeds 61039 and 19321. The CPU directed vector
and extended affine sweeps passed all 96 and 102 case/engine comparisons,
respectively. The CPU suite passed 95 tests and omitted its CUDA test,
which passed in the separate device environment.

## gReg3D with zero weights

A process-local prototype used the retained OpenCASTp `greg-resident`
adapter on a local RTX 2080 Ti. The executable SHA-256 is
`c7e8f65931a57d606e5b670c5138fab7586eeb0d67741b1b2901d40c626717c9`.
The adapter received original binary64 coordinates in ångströms with
zero weights. The PDB fixtures use all Cα anchors and the remaining
`ATOM` coordinates as targets. The synthetic fixtures use prefixes of one
4,000-point uniform cloud from seed 55109 and the same 3,000 queries.
The molecular grids used 32 voxels per dimension and the timed synthetic
grids used 128. The provider returned the same tetrahedra as Qhull in all
five ordinary geometries and passed LinDelInt's mesh checks.

The complete-map experiment wraps the returned cells with a small CPU
point locator. It starts from the nearest tetrahedron centroid and walks
through adjacent cells. LinDelInt checks the weights and exterior
projection and uses exact recovery for uncertain queries. The Qhull control
with the same prototype locator isolates its cost from the mesh-provider cost. All
maps agree with the standard route on classification and projection.
Interpolation of 24 seeded fields agrees within `2.97e-14` per component.

Times are medians in milliseconds of five interleaved trials on one host
core. The gReg3D worker already has its CUDA context. Its proposal time
includes local process handoff and reading the tetrahedra. Full map time
also includes certification, point location, projection and construction
of the sparse operator.

| Fixture | Anchors | Qhull proposal | gReg3D proposal | Standard map | Qhull with prototype locator | gReg3D map |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 181L | 162 | 2.55 | 12.79 | 32.22 | 33.76 | 44.75 |
| 1TCD | 497 | 8.92 | 18.34 | 109.62 | 116.25 | 122.12 |
| Uniform cloud | 1,000 | 18.54 | 22.61 | 181.55 | 185.58 | 190.13 |
| Uniform cloud | 2,000 | 41.80 | 31.20 | 306.87 | 312.62 | 298.14 |
| Uniform cloud | 4,000 | 85.29 | 37.85 | 560.57 | 561.96 | 511.70 |

The resident worker starts in 309–422 ms and closes in 103–206 ms,
measured separately. The 2,000- and 4,000-anchor cases improve in all
five pairs against the standard map. The 4,000-anchor case saves 8.7%
in total map preparation. Point location and projection still take about
242 ms for that case on both routes.

On seed 61039, gReg3D also returns the exact meshes for the nearly
cospherical shell and the perturbed 3D grid. Maps from those meshes
match the independent reference on 627 vector queries. The thin cloud,
close pair and large-translation fixtures hit a five-second request limit.
Those three cases also reach the limit with a finer voxel grid. The unshifted
translation control also reaches the limit. The adapter rejects the
four-point tetrahedron at its input-size check. This evidence supports
using the current CPU path for the measured molecular sizes and retaining
gReg3D as an isolated candidate for repeated large, well-conditioned
builds with mesh validation and CPU recovery.

## CPU point location and projection

Profiling the complete map showed repeated exact cell searches for queries
that already had a usable hull projection candidate. The exact locator now
checks whether that candidate has positive barycentric weights and a nonzero
residual in the hull's normal cone. For candidate projection `p`, query
`q`, and each hull vertex `v`, this test evaluates
`dot(q - p, v - p) <= 0` on the original binary coordinates. The residual
is perpendicular to the candidate's affine span, so a support vertex can
stand in for `p` in the dot product. A certified nonzero residual proves
the query lies outside. A zero residual still requires a cell check so points
on the hull keep their interior classification. See
[Boyd and Vandenberghe, §8.1](https://web.stanford.edu/~boyd/cvxbook/bv_cvxbook.pdf).

When SciPy proposes a cell whose floating-point weights need recovery, the
exact locator accepts that cell directly if its exact weights are strictly
positive. Queries on a shared feature keep the mesh's search order. The
exhaustive route builds its cell bounds on first use. The floating-point
projection also checks the one or two tail weights directly in each feature
block, avoiding array reductions over every query–feature pair.

Both builds below use Qhull and the public `PreparedMap` constructor. Times
are warm medians in milliseconds from nine interleaved trials on one Xeon
E5-2630 v4 core with Python 3.14.10, NumPy 2.5.5 and SciPy 1.18.1. The five
3D workloads reuse the geometries and queries from the gReg3D experiment.
The synthetic workloads draw uniform anchors in `[-12, 12]` and queries in
`[-15, 15]` with seed 55109. Each benchmark map agreed exactly
with its baseline on classifications, projected coordinates, distances and
interpolated values for 24 normal fields drawn with seed 81722.

| Fixture | Anchors | Queries | Previous map | Updated map | Time saved |
| --- | ---: | ---: | ---: | ---: | ---: |
| 181L | 162 | 1,127 | 33.21 | 26.63 | 19.8% |
| 1TCD | 497 | 3,321 | 117.91 | 71.42 | 39.4% |
| Uniform 3D cloud | 1,000 | 3,000 | 187.78 | 140.09 | 25.4% |
| Uniform 3D cloud | 2,000 | 3,000 | 303.48 | 227.22 | 25.1% |
| Uniform 3D cloud | 4,000 | 3,000 | 599.08 | 429.03 | 28.4% |
| Triangle | 3 | 3,000 | 12.82 | 12.65 | 1.3% |
| Uniform 2D cloud | 500 | 3,000 | 27.29 | 24.01 | 12.0% |
| Tetrahedron | 4 | 3,000 | 18.81 | 18.04 | 4.1% |

On the 4,000-anchor cloud, point location including projection dropped from
254.83 to 89.05 ms. The exact normal-cone check certified all 80 exterior
hints that reached it. The 23 remaining exact queries supplied cell hints.
The regression exercises a valid projection hint just outside the hull,
a zero residual on the hull, a query in the interior and a rejected hint
for a query outside a different face.

The independent integer vector audit with seed 55109 and
`--trials 20 --anomalies` passed all 336 CPU engine comparisons across 112
geometries and 150,123 queries. The maximum absolute component error was
`2.5e-14`. The extended affine audit passed all 102 comparisons across 34
geometries. The Python 3.14 suite passed 96 tests and skipped its optional
CUDA integration case. That case passed separately on the local RTX 2080 Ti
with Python 3.12 and CuPy 13.6.0. On the same GPU, the three directed vector
cases for the perturbed grid, large offset and thin cloud passed for all 793
queries with seed 61039 and a maximum component error of `1.28e-15`.
