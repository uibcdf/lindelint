"""Dyadic stress fixtures with exact, generally unique interpolation references."""

from functools import partial
from itertools import product

import numpy as np

BASE_GRID = 2**12


def _scattered_queries(source, rng, count):
    margins = (np.ptp(source, axis=0) + 3) // 4
    weights = rng.dirichlet(np.ones(len(source)), size=count // 4)
    interior = np.rint(weights @ source).astype(np.int64)
    scattered = rng.integers(
        source.min(axis=0) - margins,
        source.max(axis=0) + margins + 1,
        (count - len(interior), source.shape[1]),
    )
    return np.vstack((source, interior, scattered))


def _thin(dimension, exponent, rng):
    source = rng.integers(-BASE_GRID, BASE_GRID + 1, (8, dimension))
    queries = _scattered_queries(source, rng, 240)
    stretch = np.full(dimension, 2**exponent, dtype=np.int64)
    stretch[-1] = 1
    return source * stretch, queries * stretch, BASE_GRID * 2**exponent


def _shifted(dimension, exponent, rng):
    source = rng.integers(-BASE_GRID, BASE_GRID + 1, (8, dimension))
    queries = _scattered_queries(source, rng, 240)
    offset = 0 if exponent is None else BASE_GRID * 2**exponent
    return source + offset, queries + offset, BASE_GRID


def _nearly_spherical(dimension, exponent, rng):
    if dimension == 2:
        shell = np.array(((5, 0), (3, 4), (-3, 4), (-5, 0), (-3, -4), (3, -4)))
    else:
        shell = np.vstack(
            (5 * np.eye(3, dtype=np.int64), -5 * np.eye(3, dtype=np.int64))
        )
        shell = np.vstack((shell, [[3, 4, 0], [-3, -4, 0], [4, 0, 3], [-4, 0, -3]]))
    grid = 2**exponent
    source = shell * (grid // 8) + rng.integers(-4, 5, shell.shape)
    return source, _scattered_queries(source, rng, 320), grid


def _close_pair(dimension, exponent, rng):
    grid = 2**exponent
    source = rng.integers(-BASE_GRID, BASE_GRID + 1, (8, dimension)) * (
        grid // BASE_GRID
    )
    separations = np.zeros(dimension, dtype=np.int64)
    separations[-1] = 4
    source = np.vstack((source, source[0] + separations))
    queries = _scattered_queries(source, rng, 240)
    between = source[0] + np.arange(-2, 7)[:, None] * (separations // 4)
    return source, np.vstack((between, queries)), grid


def _near_grid(dimension, rotated, rng):
    grid = 2**34
    lattice = np.array(list(product((-1, 0, 1), repeat=dimension)))
    source = lattice * (grid // 32) + rng.integers(-8, 9, lattice.shape)
    queries = _scattered_queries(source, rng, 270)
    if rotated:
        # This integer transform rotates and uniformly dilates, preserving
        # Euclidean angles and exact representability on the same dyadic grid.
        rotation = np.array(((3, -4, 0), (4, 3, 0), (0, 0, 5)))[:dimension, :dimension]
        if dimension == 3:
            rotation = rotation @ np.array(((5, 0, 0), (0, 3, -4), (0, 4, 3)))
        source, queries = source @ rotation, queries @ rotation
    return source, queries, grid


def _hull_crossings(dimension, rng):
    grid = 2**48
    source = np.vstack(
        (np.zeros(dimension, dtype=np.int64), grid * np.eye(dimension, dtype=np.int64))
    )
    steps = (2**24, 2**12, 2**4, 1)
    queries = list(source)
    # Use 0, 1 or 2 nonzero tangent coordinates to approach edges/vertices
    # as well as the interiors of facets. Flip the sign on every normal axis.
    for normal_count in range(1, dimension + 1):
        tangent_count = dimension - normal_count
        for _ in range(8):
            tangential = rng.integers(1, 4, tangent_count) * (grid // 16)
            for step in steps:
                queries.extend(
                    np.r_[np.asarray(signs) * step, tangential]
                    for signs in product((-1, 0, 1), repeat=normal_count)
                )
    for _ in range(8):
        tangential = rng.integers(1, 4, dimension - 1) * (grid // 16)
        for step in steps:
            queries.extend(
                np.r_[tangential, grid - tangential.sum() + sign * step]
                for sign in (-1, 0, 1)
            )
    return source, np.array(queries), grid


def _simplex_crossings(dimension, rng):
    grid = 2**48
    base = np.vstack(
        (
            np.zeros(dimension, dtype=np.int64),
            grid * np.eye(dimension, dtype=np.int64)[:-1],
        )
    )
    tangent = np.full(dimension - 1, grid // 4)
    source = np.vstack((base, np.r_[tangent, 2 * grid], np.r_[tangent, -2 * grid]))
    steps = (grid // 32, 2**24, 2**12, 2**4, 1)
    queries = list(source)
    for _ in range(12):
        tangent = rng.integers(1, 4, dimension - 1) * (grid // 16)
        for step in steps:
            queries.extend(np.r_[tangent, sign * step] for sign in (-1, 0, 1))
    return source, np.array(queries), grid


def anomaly_cases():
    """Return named generators for the directed cases, in a stable order."""
    generators = {}
    for dimension in (2, 3):
        prefix = f"anomaly-{dimension}d"
        for label, function, exponents in (
            ("thin", _thin, (20, 28, 36, 40)),
            ("offset", _shifted, (24, 34)),
            ("spherical", _nearly_spherical, (24, 34, 44)),
            ("close-pair", _close_pair, (32, 44)),
        ):
            for exponent in exponents:
                generators[f"{prefix}-{label}-{exponent}"] = partial(
                    function, dimension, exponent
                )
        generators[f"{prefix}-offset-control"] = partial(_shifted, dimension, None)
        generators[f"{prefix}-near-grid"] = partial(_near_grid, dimension, False)
        generators[f"{prefix}-rotated-grid"] = partial(_near_grid, dimension, True)
        generators[f"{prefix}-hull-crossings"] = partial(_hull_crossings, dimension)
        generators[f"{prefix}-simplex-crossings"] = partial(
            _simplex_crossings, dimension
        )
    return generators
