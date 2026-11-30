---
summary: Evaluate interior 2D queries through the public vectorized interpolator.
issue: https://git.uibcdf.org/MolI/lindelint/issues/4
status: resolved
opened: 2026-11-26
closed: 2026-11-29
severity: medium
verification: measured
area: [geometry, interpolation]
guard: tests/physical/test_geometry_regressions.py::test_vectorized_interpolates_a_two_dimensional_triangle
normative: docs/contents/user/interpolator/index.md
blocked_by: []
supersedes: []
---

# Interior 2D point failed in the vectorized interpolator

## What

On `5dbdae0`, a query at `(0.25, 0.25)` inside the triangle with vertices
`(0, 0)`, `(1, 0)` and `(0, 1)` raised `IndexError`. The affine field `f(x, y) = x`
should return `0.25`.

## How

The former 2D route reached a hard-coded 3D affine-transform row. The shared
geometry introduced in `6986a29` uses the input dimension to locate a simplex
and compute its weights. The public vectorized engine applies those weights.

## Why

This failure prevented an ordinary triangle from being interpolated by the
2D engine and affected callers using vectorized fallback.

## What is measured and what is assumed

The direct reproduction returned `[[0.25]]` from `6697a7e` on Linux with
Python 3.11.11, 3.12.8 and 3.14.10. The source gate and independent vector
and affine audits also exercised 2D handling and retained the 3D cases.
[Testing strategy](../testing_strategy.md)

## Alternatives and refuted paths

The shared locator now supplies weights to both dimensions, including the
edge and vertex supports used by exterior 2D queries.

## Scope and exclusions

The regression covers the public `Interpolator` entry point with a finite,
full-dimensional triangle and the vectorized engine.

## Acceptance criteria

The regression runs the original reproduction and asserts the analytic result
exactly. The hull projection tests cover 2D boundary features and multi-column
fields alongside the 3D controls.
