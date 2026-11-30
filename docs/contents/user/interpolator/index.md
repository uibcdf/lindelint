# Linear Delaunay interpolation

LinDelInt interpolates fields from scattered source points in two or three
dimensions. The source points must be finite and span the full coordinate
dimension. A query at a source point returns its value. For a query outside
the convex hull, LinDelInt evaluates the field at the Euclidean closest point
on the hull.

The triangulation is built from the source coordinates. LinDelInt checks the
mesh and weights and can use exact arithmetic for uncertain geometry. When
several Delaunay triangulations are valid, as with points on an exact circle
or sphere, their interpolated values can differ for non-affine fields.

## Prepared maps

`PreparedMap(source_points, destination_points, *, coordinate_unit=None)`
prepares the weights once for fixed, ordered coordinates. Pass source and
destination arrays of shape `(N, D)` and `(M, D)`, respectively, with `D` equal
to 2 or 3. Source coordinates must be distinct. An empty destination array
of shape `(0, D)` is supported.

```python
import numpy as np

from lindelint import PreparedMap

source = np.array([[0.0, 0.0], [1.0, 0.0], [0.0, 1.0]])
destination = np.array([[0.25, 0.25], [0.75, 0.75]])
mapping = PreparedMap(source, destination)

scalar = mapping.apply(np.array([0.0, 1.0, 2.0]))  # [0.75, 1.5]
vectors = mapping.apply(source)  # [[0.25, 0.25], [0.5, 0.5]]
source_loads = mapping.adjoint(np.array([1.0, 1.0]))  # [0.5, 0.75, 0.75]
```

`apply` accepts numeric values of shape `(N, ...)` and returns `(M, ...)`.
`adjoint` applies the transpose of the same weight matrix to loads of shape
`(M, ...)` and returns `(N, ...)`. Both preserve the trailing axes.

The map stores its own coordinates. Use
`mapping.matches_geometry(source, destination, coordinate_unit=unit)` before
reusing a map across calls. It compares the ordered coordinates after conversion
to the construction unit and `float64`. Use `unit=None` for a map constructed
without a unit declaration. Build a new map if either array or its order changes.

Bare coordinate arrays must use a common unit. For PyUnitWizard quantities,
specify a `coordinate_unit` such as `"nm"`. `projected_points` and `distances`
contain magnitudes in that unit. Pass values and loads as numeric arrays in
the desired result unit.

The map exposes read-only arrays for inspecting each destination. `indices`
and `weights` refer to the original source order. An unused slot has index
`-1` and zero weight. `kinds` records `anchor`, `simplex`, `face`, `edge` or
`vertex`. `projected_points` and `distances` give the closest point on the
closed hull and its distance from the query. For an interior query, the
projected point is the query itself and the distance is zero.

Invalid geometry raises `ValueError`. Construction can also raise `ValueError`
when exact reconstruction exceeds its work limit or a projection distance
exceeds the supported numerical range.

## Interpolator

`Interpolator(points, properties, engine="auto").do_your_thing(points)` is the
entry point that takes fields at construction time. Supply source coordinates
of shape `(N, D)` and a property array of shape `(N, P)`. Use a single column
for a scalar field. A query array of shape `(M, D)` produces a result of shape
`(M, P)`.

```python
from lindelint import Interpolator

interpolator = Interpolator(source, np.array([[0.0], [1.0], [2.0]]))
values = interpolator.do_your_thing(destination)  # [[0.75], [1.5]]
```

`Interpolator` combines coincident source points when their properties agree
and raises `ValueError` for conflicting values. The `auto` engine tries
Numba, then CuPy with a usable CUDA device for 3D coordinates, and otherwise
uses the vectorized engine. `vectorized`, `parallel` and `gpu` select those
routes explicitly. `sequential` selects the vectorized route for compatibility.
All engines share CPU geometry. For 2D fields, the optional engines apply
weights through the vectorized route.

## Gaussian Network Model example

```{eval-rst}
.. toctree::
   :maxdepth: 2

   Test_GNM.ipynb
```
