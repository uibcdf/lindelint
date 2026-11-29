"""Independent closest-point reference for small, normalized point clouds."""

from itertools import combinations

import numpy as np


def closest_points(source, queries, *, weight_tolerance=1e-12):
    """Minimize distance over the simplices spanned by the source points.

    Every point of the hull in dimension D has a convex representation with
    at most D + 1 affinely independent vertices. Enumerate those supports and
    retain the closest admissible projection. The cost is combinatorial.
    """
    closest = np.broadcast_to(source[0], queries.shape).copy()
    squared_distance = np.sum((queries - closest) ** 2, axis=1)
    for size in range(1, source.shape[1] + 2):
        for slots in combinations(range(len(source)), size):
            simplex = source[list(slots)]
            origin = simplex[0]
            if size == 1:
                candidate = origin
                admissible = True
            else:
                basis = (simplex[1:] - origin).T
                coefficients, _, rank, _ = np.linalg.lstsq(
                    basis, (queries - origin).T, rcond=None
                )
                if rank != size - 1:
                    continue
                origin_weight = 1.0 - coefficients.sum(axis=0)
                admissible = (coefficients >= -weight_tolerance).all(axis=0) & (
                    origin_weight >= -weight_tolerance
                )
                candidate = origin + (basis @ coefficients).T
            distance = np.sum((queries - candidate) ** 2, axis=1)
            improved = admissible & (distance < squared_distance)
            closest[improved] = np.broadcast_to(candidate, queries.shape)[improved]
            squared_distance[improved] = distance[improved]
    return closest
