# LinDelInt interpolation and Rust plan

Opened 2026-11-26. Deliver reusable numerical geometry for repeated
interpolation in the local Linux/Python 3.14 checkout. The initial consumer
will reconstruct atomistic structures from ANM displacements. The same
prepared map should support scalar fields and directional response.
The companion workflow is in `elastnetmt/devguide/anm_sampling_plan.md`.
The initial ElastNetMT pilot can qualify its existing vectorized route.
Prepared maps and Rust delivery have independent acceptance.
[LinDelInt #3](https://git.uibcdf.org/MolI/lindelint/issues/3) ·
[ElastNetMT #12](https://git.uibcdf.org/MolI/elastnetmt/issues/12)

## Current implementation decision

Use the validated SciPy/Qhull CPU path and `PreparedMap`. The measured
Rust and CUDA prototypes are research evidence. The current application
results support checked map reuse for fixed-geometry sweeps and batched
interpolation for moving adaptive parents. Qualify a reviewed, installable
LinDelInt revision for adoption through ElastNetMT #12. The local installed
wheel checkpoint already exercises both workflows with a temporary adapter.
[Current consumer evidence](elastic_network_research.md#consumer-checkpoint-after-cpu-point-location-optimization-2026-11-29) ·
[Geometry and engine measurements](geometry_correction_study.md)

## Evidence and first decision

The 1TCD geometry took 7.7 ms for bare SciPy Delaunay, 248.0 ms to construct
the existing LinDelInt interpolator and 35.7 ms to evaluate 24 fields. These
are separate warm measurements. On the same triangulation, looking up each
boundary face's opposite vertex through its Delaunay neighbor took 0.49 ms
instead of 180.7 ms in the current search and returned the same indices.
That timing covers only the lookup. Batched application in ElastNetMT already
reduced the measured 181L sampling run from 1.713 to 0.323 s with identical
structures and ancestry.

Implement and remeasure the adjacency-based geometry pass first. This gives
the Rust work a corrected baseline and identifies the remaining costs.
Retain SciPy/Qhull triangulation for the first native backend.
[Measured cases and raw data](elastic_network_research.md#reusable-geometry-and-rust) ·
[Quickhull](https://doi.org/10.1145/235815.235821)

## Geometry and API

Prepare an immutable map from ordered source and destination coordinates.
For each supported destination record source indices and barycentric weights,
the classification of its support, and, for exterior points, the projected
point or its distance from the hull. An exact anchor can use a single
unit-weight entry. State how boundary ties and numerically degenerate inputs
are handled. Give callers enough information to inspect which destinations
use a simplex, a hull face, an edge or a vertex. Preserve the established
3D exterior projection where it is validated. Define the exterior reference
as the closest point on the convex hull and compare the projected point
before comparing support labels. Where multiple simplices represent a shared
boundary, test reconstructed coordinates and affine fields. Persist the
chosen support for replay with non-affine fields.

Keep geometry independent of the supplied properties. Apply a prepared map
to a scalar or to a batch of fields with the same source axis. Reuse it for
the same source and destination coordinates, units, ordering, precision and
projection settings. Make the map's geometry independent of later mutation
of the caller's arrays. Prepare a new map when reference or accepted geometry
changes. Distinguish degenerate input and unsupported targets from a valid
row with a physical zero value.

For a fixed map `W`, a consumer can map the two or three selected modes once.
Mapping a signed linear combination of displacements must agree with combining
the mapped modes, including rows supported by exterior projection and exact
anchors. Verify both orders for scalar and Cartesian fields and benchmark the
consumer's full batch. Keep the per-destination support compact.

Local 181L and 1TCD sampling now verifies the signed combinations and
measures end-to-end reuse. Reuse reduced the duration of repeated traversals
on the same geometry by 23–26%. Building a fresh map for each moving parent
gave comparable times to the existing batched interpolation. This supports
reuse where the consumer can identify unchanged ordered geometry.
[ElastNetMT sampling evidence](elastic_network_research.md#elastnetmt-sampling-with-a-prepared-map-2026-11-28)

Use the forward map on covariance factors and its adjoint to transfer loads
from the destination axis to the source axis, using the same support and
weight conventions. Test equality of inner products on the two axes.
For real scalar or Cartesian fields, compare `sum((W @ values) * load)`
with `sum(values * (W.T @ load))` within a declared tolerance.
Molecular grouping and coordinate assembly are owned by MolSysMT.
ElastNetMT chooses the molecular scope, anchor correspondence and handling
of groups without anchors.

Maintain the existing `Interpolator` entry point and supported backends.
Qualify native 3D parity first and track 2D independently. In the review a
valid triangle raised an index error on its interior query because the 2D
vectorized evaluation dispatches to the 3D routine. Include existing backend
and dependency fallback cases in the audit before default selection changes.
[LinDelInt #4](https://git.uibcdf.org/MolI/lindelint/issues/4) ·
[Auto fallback issue](https://git.uibcdf.org/MolI/lindelint/issues/1)
Keep quantity conversion and shape checks at the Python boundary using
PyUnitWizard and ArgDigest. Use DepDigest and SMonitor for optional native
execution and diagnosable geometry failures.

## Optional radial interpolation

Follow the ProDy `interpolateModel` reference with an optional 3D radial
interpolation route for the same fixed-geometry field interface. The
ModeHunter-style formulation uses the Euclidean distance kernel with an
affine tail. Prototype using SciPy's exact linear radial interpolation
with zero smoothing and degree one. Compare raw displacements against
ProDy at `norm=False` and an independent distance-plus-affine solve.
Test anchor exactness, affine reproduction, degeneracy and duplicate
anchors. Keep the method's choice of coordinates, support, numerical
tolerance and exterior extrapolation inspectable.
[ProDy source](https://github.com/prody/ProDy/blob/cfbbacc60722074c9e91f802f04dba0caee2f1f9/prody/dynamics/editing.py#L501) ·
[ModeHunter](https://pmc.ncbi.nlm.nih.gov/articles/PMC12285575/) ·
[SciPy's RBF interface](https://docs.scipy.org/doc/scipy/reference/generated/scipy.interpolate.RBFInterpolator.html)

Profile shared geometry preparation and batched right-hand sides before
choosing native kernels. The radial method uses global support and may
require a dense factorization. Use separate time and memory measurements
for the radial and compact Delaunay routes. Validate how each method treats
exterior atoms and its effect on bonds and clashes on matched 181L and 1TCD
targets. Deliver this method as a selectable reconstruction after those
checks. The Delaunay prepared-map milestone has its own acceptance.
[LinDelInt radial interpolation proposal](https://git.uibcdf.org/MolI/lindelint/issues/5)

## Implementation and qualification

1. Capture a tested Python reference. Replace the boundary tetrahedron scan
   with the adjacency lookup and preserve opposite vertices, face orientation
   and projected coordinates. Pin numerical expectations for interior and
   exterior points. Cover small and empty inputs, duplicate coordinates,
   rank-deficient anchors, nearly singular simplices, hull ties and reordered
   points. For a defined case, require finite weights, partition of unity,
   exact anchor copies and affine reproduction inside a simplex. Compare
   exterior answers with an independent closest-boundary calculation and
   establish tolerances from the geometry.
2. Separate map preparation from evaluation in Python, reusing the qualified
   geometry. Compare single and batched scalar/vector fields, the exterior
   metadata and the adjoint against the established calculation. Settle how
   map and compatibility results report invalid inputs before moving kernels.
3. Implement and profile Rust preparation on the same triangulation. Start
   with the face and edge geometry and support/weight construction, then move
   batched forward or adjoint evaluation when it improves the measured path.
   Keep the compiled backend explicitly selectable while it is qualified.
   Compare against the adjacency-corrected Python baseline on equal geometry,
   dtype and outputs. Record import/build configuration, cold preparation,
   warm repeated evaluation, peak memory, and end-to-end consumer time.
   Compare a single field, a coefficient sweep on fixed geometry, and
   regeneration when geometry changes. Record geometry tolerance and the
   minimum useful speedup for the consumer before claiming a default change.
   Use repeated runs with matched threads and the same output checks.
4. Run 181L, 1TCD, analytic fields and controlled degenerate geometries with
   the same inputs across engines. Adopt a Rust default for the validated route
   when parity and repeatable application-level gains support it. Consider a
   different triangulation backend after profiling the remaining triangulation
   share and defining equivalence for hull and degenerate cases. This milestone
   is source validation in the local checkout.

Use existing Ackredit conventions in the local consumer to record the method,
backend and versions taken by a published workflow. Review relevant geometry
and software citations with Ackredit when defining provider attribution.
Record scientific hypotheses and benchmark evidence in the research record
with reproducible inputs and source versions.
[Elastic-network research record](elastic_network_research.md)
