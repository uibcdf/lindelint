import os
import subprocess
import sys
from pathlib import Path

import pytest

import lindelint

_CHECK_IMPORT = """
import sys

import pyunitwizard as puw

assert not puw.configure.has_active_policy()
if sys.argv[1] == "configured":
    puw.configure.set_default_form("pint")
    puw.configure.set_default_parser("pint")
    puw.configure.set_standard_units(["angstrom", "fs"], provenance="application")
    before = puw.configure.report()
    unit, provenance = "angstrom", "application"
else:
    unit, provenance = "nm", "lindelint"

import lindelint

after = puw.configure.report()
assert after["provenance"] == provenance, after
assert puw.has_unit(puw.standardize(puw.quantity(1.0, "nm")), unit), after
if sys.argv[1] == "configured":
    for key in ("default_form", "default_parser", "standard_units"):
        assert after[key] == before[key], (key, before, after)
"""


@pytest.mark.parametrize("policy", ["configured", "unconfigured"])
def test_import_preserves_an_active_unit_policy_or_declares_defaults(tmp_path, policy):
    package_root = str(Path(lindelint.__file__).resolve().parents[1])
    paths = [package_root, os.environ.get("PYTHONPATH")]
    environment = {**os.environ, "PYTHONPATH": os.pathsep.join(filter(None, paths))}
    result = subprocess.run(
        [sys.executable, "-c", _CHECK_IMPORT, policy],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert result.returncode == 0, result.stderr
