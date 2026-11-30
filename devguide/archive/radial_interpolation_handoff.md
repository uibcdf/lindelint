---
summary: Hand radial ANM reconstruction using SciPy to ElastNetMT.
issue: https://git.uibcdf.org/MolI/lindelint/issues/5
status: superseded
opened: 2026-11-26
closed: 2026-11-29
verification: measured
area: [interpolation, integration]
guard:
normative: devguide/interpolation_plan.md
blocked_by: []
supersedes: []
---

# Radial interpolation handoff

## What

The proposal evaluated a ModeHunter-style radial interpolation route for
reconstructing repeated displacement fields.

## How

The research compared SciPy's `RBFInterpolator` with a linear kernel, degree
one and zero smoothing against ProDy and an independent solve. The paired
molecular comparisons used identical prescribed nodal displacements.

## Why

The tested SciPy configuration supplies the radial interpolator. ElastNetMT
owns the choice of reconstruction method, molecular scope and checks on the
resulting structures.

## What is measured and what is assumed

The research records the numerical agreement, 304 paired terminal structures
and the conditioning limits of the tested systems.
[Research evidence](../elastic_network_research.md#additional-mode-mixtures-and-held-out-anchors-2026-11-29)

## Alternatives and refuted paths

The implementation decision uses SciPy directly for the radial method and
LinDelInt's prepared map for Delaunay interpolation.

## Scope and exclusions

The research evidence remains part of the developer guide. ElastNetMT owns
consumer implementation and acceptance.

## Acceptance criteria

The scoped proposal and verification cases have been handed to the consumer.
[#14 in ElastNetMT](https://git.uibcdf.org/MolI/elastnetmt/issues/14)
