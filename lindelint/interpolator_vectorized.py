import numpy as np
import smonitor
from scipy.sparse import csr_matrix

from ._geometry import _DelaunayGeometry


def _support_matrix(indices, weights, n_source):
    present = (indices >= 0) & (weights != 0)
    offsets = np.r_[0, np.cumsum(present.sum(axis=1))]
    return csr_matrix(
        (weights[present], indices[present], offsets),
        shape=(len(indices), n_source),
    )


class InterpolatorVectorized(_DelaunayGeometry):
    """NumPy implementation of Linear Delaunay Interpolation."""

    def __init__(self, points, properties):
        _, representatives, inverse = np.unique(
            points, axis=0, return_index=True, return_inverse=True
        )
        if len(representatives) != len(points):
            if not np.array_equal(
                properties, properties[representatives[inverse.ravel()]], equal_nan=True
            ):
                raise ValueError(
                    "Coincident source points must have identical properties."
                )
            representatives.sort()
            points, properties = points[representatives], properties[representatives]
        self.properties = properties
        self.dim_properties = properties.shape[1]
        super().__init__(points)

    def do_your_thing(self, points):
        indices, weights, kinds = self._locate(points)
        smonitor.emit(
            "DEBUG",
            "lindelint.interpolator.breakdown",
            source="lindelint.InterpolatorVectorized",
            extra={
                "inside": int(np.count_nonzero(kinds == "simplex")),
                "triangles": int(np.count_nonzero(kinds == "face")),
                "edges": int(np.count_nonzero(kinds == "edge")),
                "corners": int(np.count_nonzero(kinds == "vertex")),
            },
        )
        result = _support_matrix(indices, weights, self.n_points) @ self.properties
        return result.astype(float, copy=False)
