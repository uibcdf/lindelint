# Execution engines and performance

The engines share one CPU implementation of Delaunay point location, closest
hull projection and weight calculation. The geometry is validated before
application. It uses exact arithmetic when floating-point checks leave a
geometric decision uncertain.

| Engine | Weight application | Optional dependency |
| --- | --- | --- |
| `vectorized` | SciPy sparse matrix in 2D and 3D | |
| `parallel` | Numba in 3D and the vectorized route in 2D | Numba |
| `gpu` | CuPy in 3D and the vectorized route in 2D | CuPy |
| `sequential` | The vectorized route for compatibility | |

The default `auto` selection first tries to import the Numba engine. For 3D
inputs it then considers CuPy and checks for a usable CUDA device. If neither
engine is available, LinDelInt uses the vectorized route. An explicit engine
request reports its dependency or runtime errors.

## Performance evidence

Separate fresh-map construction from repeated field application in a
benchmark. `PreparedMap` stores a sparse operator for repeated fields on fixed
ordered source and target coordinates. For new maps, the measured CPU
point-location and projection improvement reduced end-to-end preparation time
by 20% on 181L, 39% on 1TCD and 28% on a 4,000-anchor uniform cloud. The
optional triangulation prototypes and their workloads are recorded in the
geometry study.
[Prepared map contract](api_conventions.md#fixed-geometry-interpolation) ·
[Measured CPU and GPU experiments](geometry_correction_study.md)

Choose an engine with matched application-level timing and an explicit
thread budget. Include geometry setup, field application and transfers when
they are part of the workflow. Report warm repeated application separately
when geometry and data stay resident.
