---
summary: Prepare reusable Delaunay maps for fixed source and destination geometry.
issue: https://git.uibcdf.org/MolI/lindelint/issues/3
status: resolved
opened: 2026-11-26
closed: 2026-11-29
verification: measured
area: [geometry, interpolation, performance]
guard: tests/physical/test_prepared_map.py
normative: docs/contents/user/interpolator/index.md
blocked_by: []
supersedes: []
---

# Reusable Delaunay maps

## What

Prepare, inspect and reuse the interpolation weights between fixed, ordered
source and destination points. Share the same geometry with `Interpolator`
and provide the adjoint for transferring loads to the source points.

## How

`PreparedMap` stores sparse weights together with the source indices and
location of each query or its closest point on the convex hull. The geometry
validates the SciPy/Qhull candidate and uses exact decisions when needed.

## Why

ElastNetMT can reuse the weights for signed displacement mixtures on fixed
geometry. Its adaptive workflow can prepare geometry for each moving parent.

## What is measured and what is assumed

The Linux/Python 3.14 validation of `6697a7e` passed 103 source tests and six
ElastNetMT integration checks. The independent vector audit passed 336
comparisons on 112 geometries and 150,123 queries, with maximum absolute
component error `2.5e-14`. The installed pilot from `6986a29` produced the
same coordinates as the existing batched route on 181L and 1TCD. Reusing the
map with the geometry check reduced measured fixed-traversal time by 30%
and 32%, respectively. [Installed pilot](https://git.uibcdf.org/MolI/lindelint/issues/3#issuecomment-12484) ·
[Geometry correction study](../geometry_correction_study.md)

## Alternatives and refuted paths

The measured consumer workloads support SciPy/Qhull on CPU and checked map
reuse. Rust and CUDA prototypes remain part of the performance study.
[Implementation decision](../interpolation_plan.md#current-implementation-decision)

## Scope and exclusions

The map covers Delaunay interpolation of 2D and 3D geometry. It defines weights
between ordered coordinates. Molecular correspondence belongs to the consumer.

## Acceptance criteria

The prepared-map tests exercise fixed geometry, scalar and batched fields,
projection metadata, unit conversion, reordering and the adjoint identity.
The [user guide](../../docs/contents/user/interpolator/index.md) records the
released contract. The source implementation and local consumer pilot satisfy
the prepared-map milestone.
