---
summary: Fall back to the vectorized engine when optional engines are unavailable.
issue: https://git.uibcdf.org/MolI/lindelint/issues/1
status: resolved
opened: 2026-09-26
closed: 2026-11-29
severity: medium
verification: measured
area: [interpolation, integration, compatibility]
guard: tests/test_engine_selection.py::test_auto_uses_vectorized_when_an_optional_backend_cannot_import
normative: docs/contents/user/interpolator/index.md
blocked_by: []
supersedes: []
---

# Automatic engine fallback

## What

The trajectory reported in [the original GitHub issue](https://github.com/uibcdf/lindelint/issues/8)
failed when Numba could not import and CuPy was unavailable. `engine="auto"`
selected the unavailable GPU engine and raised an import error.

## How

`6697a7e` keeps trying the available options when an optional backend cannot
load. It checks that CUDA has a usable device and selects the vectorized
engine when neither optional path can run. Explicit requests report dependency
or runtime errors for the requested engine.

## Why

ElastNetMT can construct a trajectory with automatic selection in a CPU
environment without requiring the CUDA stack.

## What is measured and what is assumed

The focused provider checks passed on Linux with Python 3.11.11, 3.12.8 and
3.14.10. The ElastNetMT trajectory test at `36aa41f` passed on Python 3.11.11
and 3.12.8. The test called the current trajectory method with `engine="auto"`
via its `interpolation_engine` argument, simulated a failed Numba import and
unavailable CuPy in the test process, and observed the 3D vectorized route.
The consumer uses an explicit vectorized default today. The harness selected
`auto` to exercise the reported path. [Consumer test](https://git.uibcdf.org/MolI/elastnetmt/src/commit/36aa41f71dc1aacca81cdc0018d430db8ddea3ae/tests/integration/test_anm_trajectory.py)

## Alternatives and refuted paths

Forcing a GPU attempt after a failed CPU import caused the reported failure.
Automatic selection checks each provider before choosing the fallback.

## Scope and exclusions

The verified reproduction covers the provider regression and its Linux
consumer path. macOS package qualification remains in the delivery plan.

## Acceptance criteria

The regression forces an optional backend import to fail and verifies that
automatic selection completes interpolation with the vectorized engine.
The trajectory checks verify the original consumer outcome on both affected
Python minors under the same trigger.
