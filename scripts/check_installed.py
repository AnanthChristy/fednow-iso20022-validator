"""Run with a clean wheel-installed interpreter from outside the source tree."""

import importlib.util
import json
import os
import subprocess
import sys
from importlib.metadata import requires, version
from pathlib import Path

import fednow_iso20022
from fednow_iso20022.demo import validate_demo

assert fednow_iso20022.__version__ == version("fednow-iso20022")
assert Path(fednow_iso20022.__file__).resolve().is_relative_to(Path(sys.prefix).resolve())
assert validate_demo(sys.argv[1]), "Installed wheel cannot load its bundled schema"
for name in ("fastapi", "sqlalchemy", "psycopg", "fednow_simulator"):
    assert importlib.util.find_spec(name) is None, f"Unexpected installed dependency: {name}"
assert all(requirement.lower().startswith("lxml") for requirement in requires("fednow-iso20022"))
launcher = Path(sys.executable).parent / ("fednow-demo.exe" if os.name == "nt" else "fednow-demo")
result = subprocess.run(
    [
        str(
            Path(sys.executable).parent / ("fednow-demo.exe" if os.name == "nt" else "fednow-demo")
        ),
        sys.argv[1],
    ],
    capture_output=True,
    text=True,
)
assert result.returncode == 0, result.stderr
assert "No payment was sent or settled" in result.stdout
print("Installed wheel: schema resource, CLI, and dependency isolation passed.")

structured = subprocess.run(
    [str(launcher), sys.argv[1], "--json", "--isolated"],
    capture_output=True,
    text=True,
    timeout=10,
)
assert structured.returncode == 0, structured.stderr
payload = json.loads(structured.stdout)
assert payload["outcome"] == "valid_for_scope"
assert payload["scope"] == "demo-structure"
assert "FedNow conformance" in payload["excluded_checks"]
print("Installed wheel: structured isolated CLI passed.")
