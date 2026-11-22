"""Adversarial Phase 2 regressions: lifecycle, serialization and release boundaries."""

import base64
import json
from dataclasses import asdict, replace
from hashlib import sha256
from pathlib import Path

import pytest
from fednow_iso20022.domain.models import SchemaAsset
from fednow_iso20022.profiles.generic import generic_profile
from fednow_iso20022.profiles.store import SnapshotStore
from fednow_iso20022.validation.schema import BundledSchemaValidator
from lxml import etree
from test_phase2 import BUILDER, MESSAGE_IDS, TRANSFER


def write_snapshot(root, profile):
    record = asdict(profile)
    for asset in record["assets"]:
        asset["content"] = base64.b64encode(asset["content"]).decode()
    (root / (profile.digest + ".json")).write_text(json.dumps(record))


def test_store_relative_root_survives_working_directory_change(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    store = SnapshotStore(Path("profiles"), BundledSchemaValidator())
    profile = generic_profile(MESSAGE_IDS[0])
    store.activate(store.stage(profile))
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    assert store.current() == profile


def test_stage_does_not_replace_dangling_symlink(tmp_path):
    store = SnapshotStore(tmp_path, BundledSchemaValidator())
    profile = generic_profile(MESSAGE_IDS[0])
    path = tmp_path / (profile.digest + ".json")
    path.symlink_to(tmp_path / "missing")
    with pytest.raises(OSError):
        store.stage(profile)
    assert path.is_symlink()


def test_activation_rechecks_schema_compilation(tmp_path):
    store = SnapshotStore(tmp_path, BundledSchemaValidator())
    profile = generic_profile(MESSAGE_IDS[0])
    store.activate(store.stage(profile))
    bad = b"<not-a-schema/>"
    forged = replace(
        profile, assets=(SchemaAsset(profile.root_schema, bad, sha256(bad).hexdigest()),)
    )
    write_snapshot(tmp_path, forged)
    with pytest.raises(ValueError, match="compilation"):
        store.activate(forged.digest)
    assert store.current() == profile


@pytest.mark.parametrize("value", ["A\rB", "A\r\nB", "A\nB", "A\tB", "A & <B>"])
def test_builder_preserves_text_after_xml_parse(value):
    xml = BUILDER.build(replace(TRANSFER, debtor_name=value), generic_profile(MESSAGE_IDS[0]))
    assert (
        etree.fromstring(xml).xpath("string(//*[local-name()='Dbtr']/*[local-name()='Nm'])")
        == value
    )


@pytest.mark.parametrize(
    "field,value",
    [
        ("version", "99.0.0"),
        ("rule_version", "unknown-rules"),
        ("policy_version", "unknown-policy"),
    ],
)
def test_builder_rejects_unsupported_profile_contract(field, value):
    profile = replace(generic_profile(MESSAGE_IDS[0]), **{field: value})
    with pytest.raises(ValueError, match="version mismatch"):
        BUILDER.build(TRANSFER, profile)


@pytest.mark.parametrize(
    "arguments", [["--capabilities"], ["unused.xml", "--profile", MESSAGE_IDS[0]]]
)
def test_cli_corrupt_release_is_controlled(arguments, monkeypatch, capsys):
    from fednow_iso20022 import generic_cli

    def broken(_):
        raise ValueError("SECRET_PATH schema release integrity failure")

    monkeypatch.setattr(generic_cli, "generic_profile", broken)
    assert generic_cli.main(arguments) == 1
    captured = capsys.readouterr()
    result = json.loads(captured.out)
    assert result["outcome"] == "error"
    assert result["code"] == "SCHEMA_CONFIGURATION"
    assert "SECRET_PATH" not in captured.out + captured.err


def test_schema_dependency_and_supported_release_are_explicitly_aligned(monkeypatch):
    import tomllib

    from fednow_iso20022.domain.generic_contract import SCHEMA_RELEASE
    from fednow_iso20022.profiles import generic
    from test_phase2 import ROOT

    sdk = tomllib.loads((ROOT / "pyproject.toml").read_text())
    schemas = tomllib.loads((ROOT / "packages/iso-schemas/pyproject.toml").read_text())
    assert schemas["project"]["version"] == SCHEMA_RELEASE
    assert f"fednow-iso20022-schemas=={SCHEMA_RELEASE}" in sdk["project"]["dependencies"]
    monkeypatch.setattr(generic, "__version__", "99.0.0")
    with pytest.raises(ValueError, match="Unsupported schema package release"):
        generic.generic_profile(MESSAGE_IDS[0])


def test_concurrent_staging_never_replaces_published_snapshot(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    store = SnapshotStore(tmp_path, BundledSchemaValidator())
    profile = generic_profile(MESSAGE_IDS[0])
    with ThreadPoolExecutor(max_workers=4) as pool:
        assert set(pool.map(store.stage, [profile] * 12)) == {profile.digest}
    path = tmp_path / (profile.digest + ".json")
    original_inode = path.stat().st_ino
    store.stage(profile)
    assert path.stat().st_ino == original_inode
    assert store.load(profile.digest) == profile
    assert not list(tmp_path.glob(".staging-*"))


def test_failed_activation_preserves_previous_pointer(tmp_path, monkeypatch):
    from fednow_iso20022.profiles import store as module

    store = SnapshotStore(tmp_path, BundledSchemaValidator())
    first, second = (generic_profile(message) for message in MESSAGE_IDS)
    store.activate(store.stage(first))
    store.stage(second)

    def broken(*args):
        raise OSError("simulated publication failure")

    monkeypatch.setattr(module.os, "replace", broken)
    with pytest.raises(OSError):
        store.activate(second.digest)
    assert store.current() == first
    assert not list(tmp_path.glob(".staging-*"))


def test_builder_and_store_keep_concrete_adapters_out_of_their_imports():
    import ast
    import sys

    from test_phase2 import ROOT

    sdk = ROOT / "packages/sdk/src/fednow_iso20022"
    for path in [sdk / "builders/generic.py", sdk / "profiles/store.py"]:
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.ImportFrom):
                if node.level:
                    assert node.module.split(".")[0] in ("domain", "ports")
                else:
                    assert node.module.split(".")[0] in sys.stdlib_module_names
            elif isinstance(node, ast.Import):
                assert all(n.name.split(".")[0] in sys.stdlib_module_names for n in node.names)
