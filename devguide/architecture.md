# Architecture

LinDelInt interpolates on a Delaunay triangulation in two or three dimensions.

## Data Flow

1. Center the source and destination coordinates in the same local frame
   with a single power-of-two scale.
2. Construct a candidate Delaunay mesh with SciPy and validate cell
   orientation, adjacency, source inclusion, the convex boundary and the
   local empty-circle or empty-sphere condition. Use integer predicates on
   the stored coordinates when rounding leaves a sign uncertain. Rebuild
   a rejected candidate by inserting anchors into an exact triangulation.
3. Verify the barycentric weights in the selected triangle or tetrahedron
   for interior queries. Project exterior queries onto the Euclidean closest
   point of the convex hull, with a normal-cone check on the selected
   boundary feature. Resolve uncertain locations and weights in exact
   arithmetic.
4. Apply the weights to the supplied properties. `PreparedMap` stores the
   sparse interpolation operator for repeated application on fixed geometry.

## Modular Engines

All engines select support indices and weights using the same CPU geometry.

- **Vectorized** applies the weights through a SciPy sparse matrix.
- **Parallel** applies 3D weights with Numba and uses the vectorized route for 2D.
- **GPU** applies 3D weights with CuPy and uses the vectorized route for 2D.
- **Sequential** selects the vectorized engine for compatibility.
