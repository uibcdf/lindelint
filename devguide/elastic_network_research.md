# Research record for elastic-network interpolation

Opened 2026-11-26. Keep dated observations, candidate methods and their
closest known precedents here. When a result is reproduced, append its
source revisions, input identities, comparison methods, metrics and limits.
A preliminary literature search informs the candidate claims below. Specific
novelty remains to be established through a fuller literature review and
independent benchmarks.

## Molecularly scoped displacement transfer

**Candidate.** Use the chains, connected components or domains selected in
MolSysMT to restrict which anchors can contribute to each interpolated atom.
Keep modeled atom displacements exact and make the treatment of groups
without anchors explicit. This retains the interchain coupling already
present in the ENM displacement or covariance while controlling mixing
introduced by the interpolation. A future map can also record each target's
support, distance from the convex hull and exterior fallback.

**Observed.** The 1TCD control translated the 249 Cα anchors of chain B
by 2 Å along x and held the 248 anchors of A fixed. Using all 497 anchors in
one mesh moved 241 of 1,906 heavy atoms in A by more than 0.1 Å and moved one
by 1.37 Å. An A-only interpolation returned zero at all A targets. This
quantifies mixing in a prescribed displacement field on a real geometry.
The current ElastNetMT consumer can select the global, chain or component
scope and evaluates modeled atoms directly, including a valid three-anchor
ANM on its own nodes. In the 181L first-mode animation, 2 Å maximum
displacement across the output moved benzene as much as 0.531 Å with global
projection. The component-scoped projection left it fixed. The output atom
selection determines the axis for normalizing the modal amplitude.

A candidate exterior rule fits the rigid part of the motion to a group's
anchors, evaluates it at the actual target positions and interpolates the
remaining deformation. In a tetrahedron control, the standard exterior
projection evaluated an infinitesimal rotation at the projected boundary
point and changed its displacement by 0.4 input units in one component.
Test rigid-body exactness and residual strain independently before using
this decomposition in a molecular trajectory.

**Comparison and acceptance.** Compare the same input displacements under
global Delaunay interpolation, molecular scopes and a residue-translation
baseline. Use a rigid translation, rotation and independent-chain control
before studying experimental structures. Report both within-group strain and
distortion across covalent boundaries if a chain is subdivided into domains.
In 181L, the first ANM mode with a 12 Å cutoff and 2 Å maximum Cα displacement
gave 0.029 Å RMS change for bonds between residues with LinDelInt and 0.146 Å
with residue translation. LinDelInt produced a maximum change of 0.476 Å
inside a residue. The 181L protein also had 366 of 1,289 target atoms outside
the Cα hull. Include bond lengths, clashes and exterior error in subsequent
comparisons. ProDy's residue extension is an established reference.
[ProDy mode extension](https://bahargroup.org/prody/manual/reference/dynamics/editing.html#extendmode)

## Refinement of adaptive paths and pocket ensembles

**Candidate.** Extend each accepted step from an adaptive ENM path to the
mapped atomistic system, with separate anchor sets for components or domains
and a declared ligand treatment. Use MolSysMT for coordinate assembly and
optional refinement. Use TopoMT to track fixed pocket sites across structures
and BindingMT to quantify changes at explicitly mapped interfaces. The
testable contribution is the effect of the interpolation rule on accurate
pocket and interface measurements at a fixed nodal path or sampling budget.

**Precedent and validation.** ClustENM combines iterative mode sampling,
clustering and energy minimization at atomic resolution and includes a
triosephosphate isomerase case. Compare residue translations and geometric
projection with identical modes, RMS displacement, seeds and refinement
settings. Track clashes, energy, drift at Cα anchors, distances to held-out
experimental structures and reproducibility of the pocket geometry and
contacts. Verify repeated steps as well as single displacements.
[Kurkcuoglu, Bahar and Doruker 2016](https://doi.org/10.1021/acs.jctc.6b00319)

## Restrained atomistic reconstruction along ENM modes

**Candidate recorded 2026-11-26.** Use scoped LinDelInt to initialize
successive atomistic structures from a prescribed nodal path. Minimize each
under identical force-field settings and harmonic restraints on the selected
nodes. Compare against per-residue translation and direct continuation
starting with the preceding relaxed structure. Test the rigid-motion plus
residual variant on domain-scale rotations and evaluate whether it improves
the final relaxed geometry as well as the initial prediction.

**Closest precedents.** ProDy ANMD extends single modes and minimizes the
resulting structures. ANM-restrained MD and coMD already use nodal motions
to guide atomic simulations. The research question is the effect of the
reconstruction rule and molecular scope at matched nodal targets, force
field, bias and compute budget. The candidate result is a measurable gain in
geometry, target fidelity, pocket contacts or time to a reproducible path
at equal accuracy. Track both gains and cases where relaxation erases the
effect of the interpolation.
[ProDy ANMD](https://www.bahargroup.org/prody/anmd/) ·
[Isin et al. 2008](https://doi.org/10.1529/biophysj.107.120691) ·
[Gur et al. 2013](https://doi.org/10.1016/j.bpj.2013.07.058)

The planned comparisons and stages for restrained minimization, guided
dynamics and umbrella sampling are in
`elastnetmt/devguide/anm_sampling_plan.md`.

## Pocket breathing, screening and target placement

**Candidates recorded 2026-11-26.** Compare selected combinations of two or
three ANM modes at matched nodal amplitude and proposal count. Use identical
nodal targets for residue translation, scoped LinDelInt and force-field
continuation. Carry the mapped structures and chemical state into each
downstream analysis. Compare the reference alone with the reconstructed
ensemble, and compare the separate reconstruction methods on the same ensemble
design. This isolates the effect of the interpolation from proposal count.
[ElastNetMT #12](https://git.uibcdf.org/MolI/elastnetmt/issues/12)

- **Screening.** Measure whether shape variation adds active chemotypes or
  improves enrichment at controlled false-positive rates. Use a steric
  negative model and complementary features derived from the same receptor
  structure for each fit. Compare with a static receptor using held-out
  compounds. Dynamic pharmacophores are an established comparison.
  [Dynamic receptor models](https://doi.org/10.1021/ci200371z) ·
  [ElastNetMT #13](https://git.uibcdf.org/MolI/elastnetmt/issues/13) ·
  [BindingMT #103](https://git.uibcdf.org/MolI/bindingmt/issues/103) ·
  [PharmacophoreMT #194](https://git.uibcdf.org/MolI/pharmacophoremt/issues/194)
- **Topography.** Measure openings, closures, mouth clearance, channel
  bottlenecks and co-variation at distant sites. Test whether comparing
  these responses adds information to static pocket similarity and helps
  identify selective sites or representative structures for screening.
  [CASTpFold](https://doi.org/10.1093/nar/gkae415) ·
  [MDpocket](https://doi.org/10.1093/bioinformatics/btr550) ·
  [TRAPP](https://doi.org/10.1093/nar/gkx277) ·
  [TopoMT #154](https://git.uibcdf.org/MolI/topomt/issues/154) ·
  [TopoMT #155](https://git.uibcdf.org/MolI/topomt/issues/155)
- **Interfaces and peptide placement.** Test whether mapped contact changes
  and local ENM perturbations prioritize residues affecting interface opening
  or closing. Compare placement hypotheses for allosteric, interface or
  active-site effects with geometry-only controls and independent evidence.
  [BindingMT #101](https://git.uibcdf.org/MolI/bindingmt/issues/101) ·
  [BindingMT #102](https://git.uibcdf.org/MolI/bindingmt/issues/102) ·
  [PeptideMT #20](https://git.uibcdf.org/MolI/peptidemt/issues/20)

Report coverage and agreement on held-out controls at the stated amplitude,
probe, structural preparation and method. Label whether evidence comes from
elastic-network proposals, equilibrium sampling or a direct experimental
test. Credit executed methods and their references through Ackredit.

## Radial interpolation as a reconstruction control

ProDy's `interpolateModel` uses a linear radial kernel with an affine tail,
following the ModeHunter approach for lifting modes to atomistic resolution.
This is an additional comparison for scoped Delaunay reconstruction and
residue translation. Hold the ANM directions, nodal targets and atom
correspondence fixed. Measure anchor error, deformation near and beyond
the hull, bond geometry, pocket or interface observables, and cost.
[ModeHunter](https://pmc.ncbi.nlm.nih.gov/articles/PMC12285575/) ·
[LinDelInt radial interpolation proposal](https://git.uibcdf.org/MolI/lindelint/issues/5)

In a local control with NumPy seed 883, SciPy's exact linear radial
interpolator with an affine tail matched the independent positive-distance
kernel solve to 2.18e-14 across 25 destinations and nine fields. The maximum
error at the 14 source anchors was 7.55e-15. This measures numerical
agreement on the synthetic fixture. The molecular comparisons and direct
execution against ProDy are the follow-up tests.

### Matched radial and Delaunay displacements, 2026-11-29

The 181L protein and 1TCD chain B were reconstructed from the same Cα modes
within each case. MolSysMT provided the ordered atom coordinates and stored
bonds. The ProDy ANM used a 12 Å cutoff and modes 0, 2 and 5. Their relative
weights were `[1, -0.5, 0.25]`, scaled to 1 Å terminal nodal RMS in each
direction of a nine-structure path. Both methods copied the prescribed
anchor displacements to numerical precision.

SciPy's degree-one linear radial interpolator matched both the independent
distance-plus-affine solve and ProDy 2.6.1 `interpolateModel(norm=False)`.
The maximum component differences against ProDy were `3.55e-15` on 181L
and `8.07e-15` on 1TCD for the unscaled mode fields. The affine test also
passed at the atom positions outside the hull.
[SciPy linear radial kernel](https://docs.scipy.org/doc/scipy/reference/generated/scipy.interpolate.RBFInterpolator.html) ·
[ProDy interpolation interface](https://bahargroup.org/prody/manual/reference/dynamics/editing.html)

| System | Exterior targets | Maximum bond RMS change, Delaunay / radial | Largest bond change, Delaunay / radial |
| --- | ---: | ---: | ---: |
| 181L | 366 | 0.059 / 0.038 Å | 0.672 / 0.288 Å |
| 1TCD chain B | 361 | 0.108 / 0.057 Å | 1.786 / 0.797 Å |

Bond statistics are maxima over the nine structures and changes relative to
the stored bond lengths. On 1TCD, the maximum number of new atom pairs
within 2 Å was two for Delaunay and zero for the radial route. On 181L it was
zero for both. This contact check excludes bonded pairs and pairs connected
by two bonds. It is a distance-based measure prior to any force-field
refinement.

On one CPU core, five warm trials with nine field columns gave fresh
construction and evaluation medians of 23.08 / 2.98 ms for Delaunay / SciPy
radial on 181L and 28.32 / 6.57 ms on 1TCD. Reapplying the Delaunay map took
0.12 and 0.13 ms. Reusing the independent radial factorization and dense
target basis took 0.42 and 0.92 ms, including each new right-hand-side
solve. These two paths support testing a selectable radial reconstruction
across multiple mode mixtures and amplitudes.
[Radial comparison handoff](archive/radial_interpolation_handoff.md)

### Additional mode mixtures and held-out anchors, 2026-11-29

The extended comparison used the same 181L protein and 1TCD chain B atom
and bond sets, and Delaunay source `6697a7e`. The ANM used the first six
non-rigid modes from ProDy 2.6.1 with a 12 Å cutoff. Each system contributed
six single modes, six two-mode mixtures, six three-mode mixtures and the
previous three-mode mixture. The new signed weights and sets use NumPy
seed 55109. Each direction was tested with both signs at terminal nodal
RMS amplitudes of 0.25, 0.5, 1 and 2 Å. Both routes used the same prescribed
nodal displacements on all 304 paired terminal structures.

| System | Median bond RMS change at 1 Å, Delaunay / radial | Random-fold displacement RMSE, Delaunay / radial | Sequence-gap displacement RMSE, Delaunay / radial |
| --- | ---: | ---: | ---: |
| 181L | 0.065 / 0.045 Å | 0.324 / 0.176 Å | 0.711 / 0.343 Å |
| 1TCD chain B | 0.148 / 0.091 Å | 0.738 / 0.570 Å | 0.707 / 0.506 Å |

The radial route reduced the within-structure RMS bond change in all 304
pairs and the largest bond change in 300. New atom pairs within 2 Å
decreased in 147 pairs and tied in 157 after excluding the original close
pairs and pairs separated by up to two bonds. The worst 1TCD structure
at 2 Å nodal RMS had a 15.37 Å displacement at one node. The largest bond
change in that structure was 13.27 Å with Delaunay and 9.00 Å with radial
interpolation. These are measurements of unrelaxed reconstructions under
prescribed elastic-network fields.

Eight random folds withheld each Cα once from the interpolator fits. Two
additional tests withheld runs of 12 consecutive nodes. Each route predicted
the six full-model displacements at the held-out sites with each mode
normalized to 1 Å nodal RMS. These checks measure spatial recovery of known
ANM displacements on the original geometry. For random folds, the 53
exterior targets in each system had displacement RMSE of 0.440 / 0.236 Å
on 181L and 1.299 / 1.015 Å on 1TCD for Delaunay / radial.

### Numerical limits of the linear radial system

The SciPy comparison used 14 synthetic anchors and 25 query points from
seed 19403, with three field columns. An independent distance-plus-affine
solve used decimal arithmetic on the original binary64 coordinates. The
85- and 115-digit calculations agreed to the tested tolerance. Centering
and uniform power-of-two scaling recovered the two extreme-scale cases
(`2**-550` and `2**520`) with maximum query error below `8e-15`. The raw
SciPy calls raised a singular-matrix error on those inputs.

Exact duplicate anchors with conflicting values returned finite magnitudes up
to `6.47e14` in the raw call. The prototype checks uniqueness and affine rank
before factorization and rejects duplicates and coplanar anchors. With
distinct anchors separated by `2**-42`, the normalized SciPy route still had
maximum anchor error of `4.94e-4` and query error of `8.29e-4`. An extended
precision residual correction reduced query error to about `3.53e-7` on the
same case. A correction with a `2**-20` separation gave query error
`4.80e-14`. The reciprocal condition estimates for the normalized systems
were `2.33e-4` on 181L, `1.45e-4` on 1TCD and `1.98e-14` for the closest pair.

These measurements inform the optional SciPy radial reconstruction in
ElastNetMT, including coordinate normalization and checks for uniqueness,
affine rank and numerical conditioning.
[ElastNetMT #14](https://git.uibcdf.org/MolI/elastnetmt/issues/14) ·
[SciPy linear radial input requirements](https://docs.scipy.org/doc/scipy/reference/generated/scipy.interpolate.RBFInterpolator.html)

## Perturbation response on atoms and pocket surfaces

**Candidate.** Prepare separate interpolation weights for source and
receiver points. For 3D displacements, let T be the corresponding Cartesian
lift, W ⊗ I₃. If C is a nodal covariance or compliance, the lifted operator
on one shared axis is T C Tᵀ. With different source and receiver maps,
the cross block is T_receiver C T_sourceᵀ. For a force on the new axis,
Tᵀ maps it to the original nodes and preserves virtual work. Project the
low-rank covariance factors before taking squared PRS block norms. A surface
coloring can also interpolate an already computed scalar field for display.

A chain-scoped map leaves the original C_AB block available to transfer
real ENM coupling into the mapped cross-chain response. Document the
support and exterior rule per point, and the handling of zero self-response.
Measure separate errors for directional responses, raw PRS reciprocity,
normalized sensitivity and pocket rankings across cutoffs and mode windows.
Use held-out atomistic ANMs and, when the omitted degrees of freedom were
explicitly modeled, harmonic reconstruction through a Schur complement as
comparators.

**Precedent.** Original PRS uses response to forces on residues. Delaunay
geometry has also been used to define ENM spring edges, and VSA supplies a
mechanical subsystem treatment. The research question here concerns an
explicit molecularly scoped geometric map of a previously solved response
to off-node sites, with source-force consistency and independently measured
errors. Novelty of that combination and the extent of agreement with
atomistic response remain open.
[Atilgan and Atilgan 2009](https://doi.org/10.1371/journal.pcbi.1000544) ·
[Koehl, Orland and Delarue 2021](https://doi.org/10.1002/jcc.26701) ·
[Woodcock et al. 2008](https://doi.org/10.1063/1.3013558)

## Reusable geometry and Rust

**Observed engineering result.** Batching the eight candidate fields for
one 181L parent reduced end-to-end ElastNetMT sampling from 1.713 to 0.323 s
on one Intel Xeon E5-2630 v4 core, using median times over five paired warm
runs. The nine output structures, atom mapping, generation and ancestry
were identical. The same input was an isolated unit-spring Cα ANM at 12 Å,
using three certified sparse modes, seed 79, one generation, 1 Å RMS
amplitude and no refinement. The LinDelInt call received 24 displacement
columns once per parent, instead of eight separate calls with three columns.

| Input | Bare SciPy triangulation | LinDelInt constructor including triangulation | LinDelInt evaluation, 24 fields |
| --- | ---: | ---: | ---: |
| 181L, 162 anchors and 1,127 destinations | 2.0 ms | 172.5 ms | 20.4 ms |
| 1TCD, 497 anchors and 3,321 destinations | 7.7 ms | 248.0 ms | 35.7 ms |

The preparation and evaluation figures come from separate, warm,
single-core measurements using the vectorized engine. The raw evidence
retains both compound and component timings. The algebraic reuse of weights
and batching are established computational techniques. A measured, reproducible
improvement for molecular reconstruction is a candidate engineering result.

**Native implementation to evaluate.** Start by obtaining the tetrahedron
opposite each surface face directly from its Delaunay neighbor sentinel.
Use the resulting adjacency to prepare exterior projections. A Python
microbenchmark reproduced the current opposite-vertex mapping exactly and
reduced that lookup from 127.4 ms to 0.32 ms on 181L and from 180.7 ms to
0.49 ms on 1TCD. These are lookup-only timings on an already constructed
triangulation. Measure the corrected geometry pass before selecting native
kernels. Keep
SciPy/Qhull triangulation as the initial reference, then move preparation of
face and edge data, weight construction and application to Rust. Represent the
prepared geometry as anchor indices, weights and an exterior classification
per destination. A compact sparse map also enables an adjoint for forces.
Measure preparation, cold and repeated application, and memory separately
before choosing a Rust triangulation backend.

Validate exact-copy rows, partition of unity, affine fields inside each
simplex, boundary cases and projected-point agreement outside the hull.
Control numerical tolerances, near-coplanar inputs, duplicate anchors and
changes in the basis when rotating a structure. Benchmark single fields and
multiple modes, and record the scientific identity and attribution for each
backend. LinDelInt owns numerical geometry and weight reuse. MolSysMT owns
molecular grouping and coordinate handling. ElastNetMT owns mode analysis,
scoped projection and scientific acceptance.

**Independent geometry check.** On LinDelInt `5dbdae0`, Python 3.14.10
and SciPy 1.18.1, the current 3D vectorized route matched the closest
points of the convex hull in 224 exterior queries. The maximum position
difference was 1.99e-15 in the input units. The fixture used 16 normal
3D anchors and 256 normal queries scaled by 1.8 from NumPy's generator
with seed 7301. Convex-hull plane tests chose the exterior queries.
The reference evaluated each triangle's face and segment candidates.
A separate 2D interior query failed with an out-of-bounds transform index.
[Prepared-map qualification](https://git.uibcdf.org/MolI/lindelint/issues/3) ·
[2D reproduction](https://git.uibcdf.org/MolI/lindelint/issues/4)

[Interpolation and Rust plan](interpolation_plan.md) ·
[Raw controls and benchmark settings](artifacts/elastic_network_interpolation_20261126.json)

## Adjacency and native hull preparation, 2026-11-28

The 3D constructor now uses Delaunay adjacency to find the opposite vertex
of each boundary face. The lookup preserves the order and orientation of
the hull faces. On both structures, the opposite vertex indices, prepared
geometry and interpolated values were identical to those of `459f198`.
[SciPy Delaunay attributes](https://docs.scipy.org/doc/scipy/reference/generated/scipy.spatial.Delaunay.html)

Two local prototypes prepared the same face and edge geometry in batches
with NumPy and in Rust through `ctypes`. All four routes used SciPy/Qhull
with `QJ`, the same hull order and the existing NumPy evaluator. The input
used the same PDB files as the earlier experiment, with Cα `ATOM` records as
anchors and the other `ATOM` records as destinations. Coordinates were in
nanometers. The 24 synthetic property columns were float64 with NumPy seed
81722. The medians below use nine timed repetitions after warmup, rotating
the order of the routes on one Xeon E5-2630 v4 core.

| Case and operation | Original Python | Adjacency Python | Batched NumPy | Rust |
| --- | ---: | ---: | ---: | ---: |
| 181L, hull from the same mesh | 190.53 ms | 47.40 ms | 1.60 ms | 0.71 ms |
| 181L, constructor | 186.79 ms | 49.20 ms | 3.64 ms | 2.91 ms |
| 181L, constructor and first evaluation | 208.39 ms | 72.36 ms | 25.77 ms | 24.89 ms |
| 1TCD, hull from the same mesh | 270.48 ms | 58.58 ms | 2.11 ms | 0.92 ms |
| 1TCD, constructor | 279.39 ms | 66.61 ms | 10.56 ms | 9.35 ms |
| 1TCD, constructor and first evaluation | 316.31 ms | 103.85 ms | 47.80 ms | 46.95 ms |

The hull-only and complete constructor measurements were timed separately.
Rust prepared the hull about 2.3 times as fast as batched NumPy. The
difference between their median times for the constructor and first
evaluation was 0.88 ms for 181L and 0.85 ms for 1TCD. Warm evaluation took
about 20 ms and 28 ms respectively across the four routes. These timings
cover a single LinDelInt call.

The maximum absolute difference in a returned property was 4.00e-15 for Rust
and 4.88e-15 for batched NumPy on the two structures. Both prototypes also
passed a seeded 3D cloud comparison and analytic tetrahedron checks with
scalar and Cartesian fields, including exterior queries. The adjacency
change preserved the prior outcomes for fewer than four anchors, a duplicate
anchor, a planar tetrahedron and a nearly singular tetrahedron. Those checks
compare behavior on the selected fixtures. Native geometry and batched
NumPy remain exploratory for degenerate inputs.

Batched NumPy provides a faster reference for subsequent native comparisons.
The fixed-geometry map is the next experiment for reducing repeated
evaluation cost. The evidence records raw timings, source hashes, compiler
options and the temporary directory with the runnable prototype.
[Benchmark evidence](artifacts/hull_preparation_benchmark_20261128.json)

## Integrated Python geometry and reusable map, 2026-11-28

The vectorized engine now prepares the boundary geometry in batches. The
standalone `PreparedMap` uses the same support search and stores the weights
as a sparse operator. Its forward and adjoint operations map between the
leading source and destination axes and preserve trailing field dimensions.
[API conventions](api_conventions.md#fixed-geometry-interpolation)

The table compares the integrated routines with the earlier adjacency-only
version. The first-call timings include triangulation and evaluation of
24 fields. Repeated direct evaluation reuses the interpolator and searches
for support again. The map application reuses all indices and weights.

| Case | Adjacency-only first call | Integrated first call | Map preparation and first apply | Warm direct evaluation | Map application |
| --- | ---: | ---: | ---: | ---: | ---: |
| 181L | 71.15 ms | 21.32 ms | 22.59 ms | 14.43 ms | 0.122 ms |
| 1TCD | 100.30 ms | 37.03 ms | 40.49 ms | 16.97 ms | 0.240 ms |

Both routes matched the adjacency-only field values within 4.89e-15. For
every molecular exterior destination, the residual from its projected point
had a nonpositive dot product with the direction to every source vertex
within 8.61e-15 nm². The duplicate-anchor and nearly singular tetrahedron
controls matched the previous direct evaluation. The map diagnoses
duplicate and rank-deficient anchors at construction.

The measurement used the same PDB inputs, field seed and single CPU core as
the hull-preparation probe. Medians use nine runs after warmup. Application
timings average 100 calls per run. The inputs use synthetic fields and the
timed scope is a LinDelInt call. A consumer measurement can include mode
construction, molecular scope and atomistic assembly.
[Raw measurements and inputs](artifacts/prepared_map_benchmark_20261128.json)

## ElastNetMT sampling with a prepared map, 2026-11-28

The public ElastNetMT workflows `traverse_modes` and `sample_conformations`
ran with the integrated vectorized engine and a process-local prepared-map
adapter at the scoped interpolation call. MolSysMT loaded each structure
before timing. The same local model, dense NumPy eigensolver and isolated
12 Å cutoff were used across routes. The 181L case used all 162 Cα anchors
and component scope. The 1TCD case used the 249 Cα anchors of chain B and
chain scope. Both returned all atoms. The table reports medians of five
paired timings after warmup on one core.

| Case and workflow | Vectorized interpolation | Fresh map at each call | Reuse on the same geometry |
| --- | ---: | ---: | ---: |
| 181L, fixed traversal of nine structures | 75.54 ms | 81.52 ms | 55.90 ms |
| 1TCD, fixed traversal of nine structures | 95.79 ms | 96.91 ms | 73.71 ms |
| 181L, two adaptive generations | 367.96 ms | 368.46 ms | |
| 1TCD, two adaptive generations | 748.74 ms | 752.90 ms | |

The fixed traversal projects the nine Cartesian fields of three modes and
generates the signed path. Its interpolation call fell from 21.02 to 0.16 ms
on 181L and from 22.98 to 0.21 ms on 1TCD when reusing the map across
traversals. Lookup included exact comparison of the ordered source and
destination coordinates. Mapping the signed mixture before or after
combining the three modes agreed within 1.78e-15 for Cartesian and scalar
fields. Those controls included 366 and 361 exterior destinations.

The adaptive case made three interpolation calls, one per parent. Each call
already evaluated all of its candidate fields together. The two routes
produced identical coordinates, generation and parent indices, atom maps
and chemical states. The fixed traversals also had identical coordinates
and coefficients. In every route, the unanchored benzene in 181L and chain A
of 1TCD remained fixed.

The consumer evidence supports map reuse across sweeps on an unchanged
ordered geometry. For moving parents, a fresh map costs about the same as
the existing batched call because the geometry search is performed once
per parent in both routes. The run used a temporary adapter. The record
includes the checkout revisions and hashes of the interpolation modules
used from the local worktrees.
[Raw timings and checks](artifacts/prepared_map_consumer_20261128.json)

### Validation before map reuse

`PreparedMap.matches_geometry` validates the ordered source and destination
coordinates and the declared unit against immutable construction snapshots.
The regression covers source and destination reordering, small coordinate
changes, different unit declarations and quantity conversion under a
non-default PyUnitWizard policy.

The consumer comparison was repeated using this public check in a temporary
adapter with a snapshot of the ElastNetMT package. The complete nine-structure
traversals took 75.81 ms without reuse and 54.81 ms with checked reuse on 181L,
and 99.70 ms and 76.30 ms on 1TCD. The timed interpolation call with the
check and map application took 0.26 ms and 0.30 ms, respectively. Coordinates,
correspondence and adaptive ancestry matched. The two adaptive comparisons
showed little change in total time when building each map afresh.
[Raw checked-reuse timings](artifacts/prepared_map_checked_reuse_20261128.json) ·
[Consumer adoption proposal](https://git.uibcdf.org/MolI/elastnetmt/issues/12)

### Consumer checkpoint after CPU point-location optimization, 2026-11-29

The same fixed traversals and two adaptive generations were rerun through the
local ElastNetMT checkout with a process-local adapter. The paired control
restores the previous LinDelInt point-location and projection methods in
memory. Each column uses the same ElastNetMT and MolSysMT code, numerical
inputs and one CPU core. Times are complete workflow medians over five warm
interleaved trials on Python 3.14. The reuse column includes the geometry check
and excludes the one-time map construction.

| Workflow | Before location optimization | Current batched interpolation | Checked reuse | Fresh map per parent |
| --- | ---: | ---: | ---: | ---: |
| 181L, fixed traversal | 83.57 ms | 74.46 ms | 50.62 ms | |
| 1TCD, fixed traversal | 112.47 ms | 100.36 ms | 67.92 ms | |
| 181L, adaptive generations | 392.58 ms | 367.85 ms | | 366.31 ms |
| 1TCD, adaptive generations | 731.53 ms | 702.61 ms | | 691.29 ms |

All routes returned identical coordinates. They preserved atom order,
chemical states, fixed atoms and the corresponding traversal coefficients
or adaptive ancestry. The fixed controls covered 366 exterior targets for
181L and 361 for 1TCD. The measured reuse applies to repeated traversals on
the same ordered geometry and coordinate unit. A map rebuilt for every
moving parent has a similar cost to one batched interpolation per parent.
[CPU geometry optimization](geometry_correction_study.md#cpu-point-location-and-projection) ·
[Provider qualification](https://git.uibcdf.org/MolI/lindelint/issues/3)

A local wheel from the same working source was installed into a temporary
directory with its declared Python range enforced. Imports of `PreparedMap`
and both geometry modules were verified against the installed paths. The
prepared-map and geometry-regression suites passed all 29 tests on Python
3.14 with Numba available. The wheel SHA-256 is
`b2640d0ba2eb2ba6db939b95ab81e3e8a5fe5aa6a5cef128a9ccfbade6eb12e5`.

The same process-local consumer adapter was run with LinDelInt imported
from that wheel. The nine-structure traversals took 82.60 ms batched and
52.86 ms with checked reuse on 181L, and 100.68 ms and 74.36 ms on 1TCD.
No measured traversal rebuilt its cached map. The adaptive runs took
354.99 ms batched and 360.43 ms with fresh maps on 181L, and 758.00 ms and
712.40 ms on 1TCD, where the timing ranges overlapped. Coordinates and
the workflow metadata checks agreed in both installed experiments. This
checkpoint covers the local Linux/Python 3.14 wheel with a temporary adapter.
Consumer adoption targets a reviewed installable revision.
