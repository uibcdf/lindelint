"""Numerical comparison and provenance shared by the interpolation audits."""

import hashlib
import platform
import sys
from pathlib import Path

import numpy as np
import scipy

import lindelint

CPU_ENGINES = ("prepared", "vectorized", "parallel")


def _scalar(value):
    return float(value) if np.isfinite(value) else None


def compare_arrays(name, actual, expected, tolerance):
    actual, expected = np.asarray(actual), np.asarray(expected)
    if actual.shape != expected.shape:
        return {
            "name": name,
            "status": "shape-mismatch",
            "actual_shape": list(actual.shape),
            "expected_shape": list(expected.shape),
        }
    errors = np.abs(actual - expected)
    finite = np.isfinite(errors)
    bad = ~finite | (errors > tolerance)
    check = {
        "name": name,
        "status": "failed" if bad.any() else "passed",
        "elements": int(errors.size),
        "violations": int(bad.sum()),
        "nonfinite": int((~finite).sum()),
        "atol": tolerance,
        "max_abs": float(errors[finite].max(initial=0)) if finite.any() else None,
    }
    if bad.any():
        index = np.unravel_index(
            np.argmax(np.where(finite, errors, np.inf)), errors.shape
        )
        check["worst"] = {
            "index": [int(slot) for slot in index],
            "actual": _scalar(actual[index]),
            "expected": _scalar(expected[index]),
        }
    return check


def environment(*tool_paths):
    package = Path(lindelint.__file__).parent
    runtime = [
        *package.glob("interpolator*.py"),
        package / "prepared_map.py",
        package / "_geometry.py",
        package / "_exact_geometry.py",
    ]
    native = {
        name: sys.modules[name].__version__
        for name in ("numba", "cupy")
        if name in sys.modules
    }
    return {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        **native,
        "lindelint": lindelint.__version__,
        "module_path": lindelint.__file__,
        "source_sha256": {
            path.name: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(runtime)
            if path.is_file()
        },
        "tool_sha256": {
            path.name: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in (*tool_paths, Path(__file__))
        },
    }
