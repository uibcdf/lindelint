# LinDelInt

[![MolSysSuite: Developer Tool](https://img.shields.io/badge/MolSysSuite-developer%20tool-6f42c1?labelColor=24292f)](https://github.com/uibcdf/molsyssuite/blob/main/devguide/repository_badges.md#developer-tool)
[![MolSysSuite policy](https://github.com/uibcdf/lindelint/actions/workflows/molsyssuite-policy.yml/badge.svg?branch=main)](https://github.com/uibcdf/lindelint/actions/workflows/molsyssuite-policy.yml)
[![Python 3.11 | 3.12 | 3.13](https://img.shields.io/badge/Python-3.11%20%7C%203.12%20%7C%203.13-3776AB?logo=python&logoColor=white)](https://github.com/uibcdf/molsyssuite/blob/main/devguide/python_policy.md)
[![License](https://img.shields.io/github/license/uibcdf/lindelint)](https://github.com/uibcdf/lindelint/blob/main/LICENSE)
[![Tests](https://github.com/uibcdf/lindelint/actions/workflows/CI.yaml/badge.svg?branch=main)](https://github.com/uibcdf/lindelint/actions/workflows/CI.yaml)
[![Codecov](https://codecov.io/github/uibcdf/lindelint/graph/badge.svg)](https://codecov.io/github/uibcdf/lindelint)
[![GitHub release](https://img.shields.io/github/v/release/uibcdf/lindelint)](https://github.com/uibcdf/lindelint/releases/latest)
[![Conda](https://img.shields.io/conda/vn/uibcdf/lindelint)](https://anaconda.org/uibcdf/lindelint)

Coverage: LinDelInt Python tests, uploaded from Linux/Python 3.13 on eligible full CI runs; weekly and conditional nightly recovery retain the existing cadence. The badge reflects the last uploaded report, which may lag later direct or skip-CI commits; it does not certify a full matrix or scientific correctness.

LinDelInt interpolates scalar and vector fields on scattered points in 2D and
3D. Within a given triangle or tetrahedron, it uses the same linear barycentric
rule as SciPy's `LinearNDInterpolator`.
[SciPy reference](https://docs.scipy.org/doc/scipy/reference/generated/scipy.interpolate.LinearNDInterpolator.html)

LinDelInt uses `scipy.spatial.Delaunay` to propose a mesh and checks both the
mesh and the interpolation weights. It can rebuild a rejected mesh or resolve
an uncertain query with exact arithmetic. For a query outside the convex hull,
it evaluates the field at the Euclidean closest point on the hull.
[Geometry implementation](devguide/architecture.md)

For fixed source and destination points, `PreparedMap` stores inspectable sparse
weights. Reuse the map to interpolate new fields and apply its adjoint to
transfer loads from the destinations to the source points.
[Interpolation user guide](docs/contents/user/interpolator/index.md)

Distribution status: the Conda badge reports historical public availability
(latest inspected release: 0.2.0). Current source targets Python 3.11–3.14;
the prepared single-file `noarch: python` route does not establish a new public
package or installed Python 3.14 support. Delivery and admission remain tracked
in [uibcdf/lindelint#14](https://github.com/uibcdf/lindelint/issues/14).
See [installation status](docs/contents/about/installation.md) and the
[publication controls](devtools/conda-build/README.md).

## License

This project is under an MIT License. [A copy of the license text is included in this repository](LICENSE).

### Copyright

Copyright (c) 2022 [The Mexico Children's Hospital Federico Gómez](http://himfg.com.mx/), [its Unit of Research on Computational
Biology and Drug Design](http://uibcdf.org), and [authors](https://github.com/uibcdf/OpenInterpolator/graphs/contributors).

## Acknowledgements

Project based on the [Computational Molecular Science Python Cookiecutter](https://github.com/molssi/cookiecutter-cms) version 1.5.

## Contributors

A complete list of contributors can be found checking [the insights section of this
repository](https://github.com/uibcdf/OpenInterpolator/graphs/contributors).

The main project authors and major contributors are:

- Liliana M. Moreno Vargas
- Diego Prada Gracia
