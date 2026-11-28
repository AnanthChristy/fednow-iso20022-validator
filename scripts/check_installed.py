"""Run with a clean wheel-installed interpreter from outside the source tree."""

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from decimal import Decimal
from importlib.metadata import requires, version
from importlib.resources import files
from pathlib import Path

import fednow_iso20022
from fednow_iso20022.builders.generic import GenericMessageBuilder
from fednow_iso20022.demo import validate_demo
from fednow_iso20022.domain.generic_contract import SCHEMA_RELEASE
from fednow_iso20022.domain.messages import CreditTransfer, TransactionStatus
from fednow_iso20022.profiles.generic import generic_profile
from fednow_iso20022.profiles.store import SnapshotStore
from fednow_iso20022.validation.schema import BundledSchemaValidator
from fednow_iso20022_schemas import MESSAGE_IDS, schema_bytes

assert fednow_iso20022.__version__ == version("fednow-iso20022")
assert Path(fednow_iso20022.__file__).resolve().is_relative_to(Path(sys.prefix).resolve())
assert validate_demo(sys.argv[1]), "Installed wheel cannot load its bundled schema"
for name in ("fastapi", "sqlalchemy", "psycopg", "fednow_simulator"):
    assert importlib.util.find_spec(name) is None, f"Unexpected installed dependency: {name}"
assert all(
    requirement.lower().startswith(("lxml", "fednow-iso20022-schemas"))
    for requirement in requires("fednow-iso20022")
)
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


assert version("fednow-iso20022-schemas") == SCHEMA_RELEASE
assert not requires("fednow-iso20022-schemas")
for message in MESSAGE_IDS:
    assert generic_profile(message).assets[0].content == schema_bytes(message)
assert (
    files("fednow_iso20022_schemas")
    .joinpath("data/SWIFTStandards_LIC_OUT_V5_.pdf")
    .read_bytes()
    .startswith(b"%PDF")
)
generic_launcher = Path(sys.executable).parent / "fednow-validate"
result = subprocess.run(
    [str(generic_launcher), "--capabilities"], capture_output=True, text=True, check=True
)
assert len(json.loads(result.stdout)["profiles"]) == 2
print("Installed schema wheel: both official assets, manifest, license and generic CLI passed.")

if len(sys.argv) > 2:
    result = subprocess.run(
        [str(generic_launcher), sys.argv[2], "--profile", "pacs.008.001.08", "--isolated"],
        capture_output=True,
        text=True,
        check=True,
        timeout=10,
    )
    payload = json.loads(result.stdout)
    assert payload["outcome"] == "valid_for_scope"
    assert payload["scope"] == "document-structure"
    assert payload["rule_version"] == "generic-xsd-only-v1"
    print("Installed wheels: isolated official-schema validation passed.")


# Exercise both builders and the local store against installed resources only.
with tempfile.TemporaryDirectory() as directory:
    validator = BundledSchemaValidator()
    store = SnapshotStore(Path(directory), validator)
    transfer_profile, status_profile = [generic_profile(message) for message in MESSAGE_IDS]
    store.activate(store.stage(transfer_profile))
    pinned = store.current()
    store.activate(store.stage(status_profile))
    assert pinned == transfer_profile
    assert store.current() == status_profile
    created_at = datetime(2026, 11, 21, tzinfo=timezone.utc)
    builder = GenericMessageBuilder(validator)
    assert builder.build(
        CreditTransfer(
            "wheel-transfer",
            created_at,
            "wheel-e2e",
            Decimal("1.23"),
            "USD",
            "Synthetic Debtor",
            "TESTUS33XXX",
            "Synthetic Creditor",
            "DEMOUS44XXX",
            "CLRG",
            "SLEV",
        ),
        pinned,
    )
    assert builder.build(
        TransactionStatus(
            "wheel-status",
            created_at,
            "wheel-transfer",
            "pacs.008.001.08",
            "wheel-e2e",
            "RJCT",
            "SYNTHETIC_REASON",
        ),
        status_profile,
    )
print("Installed wheels: transfer/status builders and pinned snapshot activation passed.")
