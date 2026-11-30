# API Conventions

To ensure consistency within the **MolSysSuite**, LinDelInt follows strict conventions for its computational interface.

## Core Interface: `Interpolator`

The primary class is `Interpolator`. It is initialized with base data and provides a unified method for interpolation.

`do_your_thing(points)` evaluates the fields supplied at construction. See the
[interpolation user guide](../docs/contents/user/interpolator/index.md) for the
public geometry, unit and array contracts of `Interpolator` and `PreparedMap`.

### Input Standards

- **Points:** Must be a 2D NumPy array of shape `(N, D)`, where `D` is 2 or 3.
- **Properties:** Must be a 2D NumPy array of shape `(N, P)`, where `P` is the number of properties to interpolate.
- **Data Types:** `float64` is preferred for coordinates to avoid precision issues in Delaunay triangulation.

Coincident source coordinates in `Interpolator` use one anchor when their
field values agree. Conflicting values raise `ValueError`.

## Parameter Handling

- All public methods must be decorated with `@arg_digest()` to ensure point arrays are correctly formed.
- Execution engines are selected at instantiation. `auto` tries to import
  Numba first, then tries CuPy with a usable CUDA device for 3D inputs.
  If neither route is available, it uses the vectorized engine. Explicit
  engine requests report their dependency or runtime errors.
- On import, LinDelInt keeps an active PyUnitWizard policy. In a fresh process,
  it declares the MolSysSuite standard units and identifies their provenance
  as `lindelint`.

## Fixed-geometry interpolation

```python
from lindelint import PreparedMap

mapping = PreparedMap(source_points, destination_points)
destination_values = mapping.apply(source_values)
source_loads = mapping.adjoint(destination_loads)
```

Prepare a new map when either coordinate array or its order changes. Reuse a
map for fields of shape `(N, ...)`, where the leading axis matches the order
of the source points. Scalar fields can have shape `(N,)`. The adjoint accepts
the corresponding leading destination axis and preserves all trailing axes.

Before reusing a cached map across calls, use
`mapping.matches_geometry(source_points, destination_points, coordinate_unit=...)`
with the same unit declaration as at construction. LinDelInt compares the
ordered float64 coordinates against the map's immutable construction
snapshots. Any difference requires a new map. Molecular correspondence
and the lifetime of the cached map belong to the caller.

The read-only `indices`, `weights`, and `kinds` identify the support chosen for
every destination. Mask out indices of `-1` when replaying that support.
`projected_points` and `distances` report the closest point on the closed
convex hull and its distance to the query. Exact anchors use a single
unit-weight entry. Anchors are presented to the triangulator in coordinate
order. On an exactly cocircular or cospherical set, valid triangulations
can yield different non-affine interpolants. The chosen mesh is shared by
all engines and its weights refer back to the caller's original order.

Bare coordinate arrays must share a unit. For quantity inputs, pass an
explicit `coordinate_unit` string such as `"nm"`. The projected points and
distances are magnitudes in that unit. Supply field magnitudes in the
desired output unit. The map requires finite, distinct, full-dimensional
source points and accepts an empty destination array of shape `(0, D)`.

Construction raises `ValueError` if the floating-point mesh fails the
geometry checks and exact reconstruction cannot finish within its work
limit. The limit counts candidate sphere tests in reconstruction. A validated
SciPy candidate uses the native mesh regardless of that reconstruction budget.
