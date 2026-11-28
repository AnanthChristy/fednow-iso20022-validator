"""Independent fixtures, semantic field assertions, and snapshot adversarial checks."""

import ast
import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import FrozenInstanceError, replace
from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256
from pathlib import Path

import pytest
from fednow_iso20022.api import validate
from fednow_iso20022.builders.generic import GenericMessageBuilder
from fednow_iso20022.domain.errors import ValidationFailure
from fednow_iso20022.domain.messages import CreditTransfer, TransactionStatus
from fednow_iso20022.domain.models import Limits, Outcome, ValidationContext
from fednow_iso20022.generic_cli import main
from fednow_iso20022.profiles.generic import generic_profile
from fednow_iso20022.profiles.store import SnapshotStore
from fednow_iso20022.runtime.isolated import validate_isolated
from fednow_iso20022.validation.schema import BundledSchemaValidator
from fednow_iso20022_schemas import MESSAGE_IDS, manifest_bytes, schema_bytes
from lxml import etree

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests/fixtures/generic"
TIME = datetime(2026, 11, 18, 12, tzinfo=timezone.utc)
TRANSFER = CreditTransfer(
    "transfer-1",
    TIME,
    "e2e-1",
    Decimal("12.34"),
    "USD",
    "Synthetic Debtor",
    "TESTUS33XXX",
    "Synthetic Creditor",
    "DEMOUS44XXX",
    "CLRG",
    "SLEV",
)
REPORT = TransactionStatus(
    "status-1", TIME, "transfer-1", "pacs.008.001.08", "e2e-1", "RJCT", "SYNTHETIC_REASON"
)
BUILDER = GenericMessageBuilder(BundledSchemaValidator())


def check(content, p, operation=validate):
    return operation(content, p, ValidationContext(p.digest, Limits().digest))


@pytest.mark.parametrize(
    "message,expected",
    [
        (MESSAGE_IDS[0], "cf048155f70cacd03f1f1dfadf66cba8752be93c249c267351782fd6adb023f7"),
        (MESSAGE_IDS[1], "d14da6304db5178b1afc7d8ed6cc6073e6e1a143fc79d9ba66d3246d4a654e90"),
    ],
)
def test_official_bytes_and_namespace(message, expected):
    assert sha256(schema_bytes(message)).hexdigest() == expected
    tree = etree.fromstring(schema_bytes(message))
    assert tree.get("targetNamespace") == "urn:iso:std:iso:20022:tech:xsd:" + message
    etree.XMLSchema(tree)
    assert json.loads(manifest_bytes())["release"] == "1.0.0"


@pytest.mark.parametrize("name,message", [("transfer", MESSAGE_IDS[0]), ("status", MESSAGE_IDS[1])])
@pytest.mark.parametrize("operation", [validate, validate_isolated])
def test_independent_golden_fixtures(name, message, operation):
    result = check((FIXTURES / (name + ".xml")).read_bytes(), generic_profile(message), operation)
    assert result.outcome == Outcome.VALID
    assert result.scope == "document-structure"
    assert "external code list membership" in result.excluded_checks
    assert "FedNow conformance" in result.excluded_checks


@pytest.mark.parametrize("message,kind", [(TRANSFER, 0), (REPORT, 1)])
def test_builder_matches_independently_authored_tree(message, kind):
    content = BUILDER.build(message, generic_profile(MESSAGE_IDS[kind]))
    parser = etree.XMLParser(remove_blank_text=True)
    expected = etree.parse(str(FIXTURES / (["transfer", "status"][kind] + ".xml")), parser)
    actual = etree.fromstring(content, parser)
    assert etree.tostring(actual, method="c14n") == etree.tostring(expected, method="c14n")


@pytest.mark.parametrize(
    "before,after",
    [
        (b"<ChrgBr>SLEV</ChrgBr>", b""),
        (b"<SttlmMtd>CLRG</SttlmMtd>", b"<SttlmMtd>FAKE</SttlmMtd>"),
        (b' Ccy="USD"', b' Ccy="usd"'),
        (b"12.34", b"1.123456"),
        (b"pacs.008.001.08", b"pacs.008.001.09"),
        (b"TESTUS33XXX", b"INVALID"),
    ],
)
def test_negative_schema_mutations(before, after):
    xml = (FIXTURES / "transfer.xml").read_bytes().replace(before, after)
    assert check(xml, generic_profile(MESSAGE_IDS[0])).outcome == Outcome.INVALID


@pytest.mark.parametrize(
    "amount",
    [
        1.1,
        Decimal("NaN"),
        Decimal("Infinity"),
        Decimal("-1"),
        Decimal("0"),
        Decimal("1e999999"),
        Decimal("0.000001"),
    ],
)
def test_amounts_fail_without_float_conversion_or_huge_serialization(amount):
    with pytest.raises(ValueError):
        BUILDER.build(replace(TRANSFER, amount=amount), generic_profile(MESSAGE_IDS[0]))


@pytest.mark.parametrize(
    "change",
    [
        {"created_at": datetime(2026, 1, 1)},
        {"message_id": ""},
        {"message_id": "a" * 36},
        {"debtor_name": "\x00"},
    ],
)
def test_invalid_builder_inputs(change):
    with pytest.raises((ValueError, ValidationFailure)):
        BUILDER.build(replace(TRANSFER, **change), generic_profile(MESSAGE_IDS[0]))


def test_escaping_determinism_and_wrong_profile():
    p = generic_profile(MESSAGE_IDS[0])
    m = replace(TRANSFER, debtor_name="A & <B>")
    assert BUILDER.build(m, p) == BUILDER.build(m, p)
    assert b"A &amp; &lt;B&gt;" in BUILDER.build(m, p)
    with pytest.raises(ValueError):
        BUILDER.build(m, generic_profile(MESSAGE_IDS[1]))
    with pytest.raises(ValueError):
        generic_profile("../../demo")


def test_status_is_explicit_and_does_not_infer_settlement():
    p = generic_profile(MESSAGE_IDS[1])
    content = BUILDER.build(replace(REPORT, transaction_status="ZZZZ"), p)
    assert check(content, p).outcome == Outcome.VALID  # XSD is length-only, not code membership.
    tree = etree.fromstring(content)
    assert tree.xpath("string(//*[local-name()='TxSts'])") == "ZZZZ"
    assert not tree.xpath("//*[local-name()='GrpSts' or local-name()='FctvIntrBkSttlmDt']")
    with pytest.raises(ValidationFailure):
        BUILDER.build(replace(REPORT, transaction_status="TOOLONG"), p)


def test_activation_preserves_pinned_snapshots_and_rejects_tampering(tmp_path):
    store = SnapshotStore(tmp_path, BundledSchemaValidator())
    first, second = (generic_profile(m) for m in MESSAGE_IDS)
    store.activate(store.stage(first))
    pinned = store.current()
    store.activate(store.stage(second))
    assert store.current() == second
    assert pinned == first
    with pytest.raises(FrozenInstanceError):
        pinned.version = "other"
    path = tmp_path / (first.digest + ".json")
    path.chmod(0o600)
    record = json.loads(path.read_bytes())
    record["source_digest"] = "changed"
    path.write_text(json.dumps(record))
    with pytest.raises(ValueError):
        store.load(first.digest)
    with pytest.raises(ValueError):
        store.stage(first)
    assert check((FIXTURES / "transfer.xml").read_bytes(), pinned).outcome == Outcome.VALID


def test_activation_missing_corrupt_and_symlink(tmp_path):
    store = SnapshotStore(tmp_path, BundledSchemaValidator())
    with pytest.raises(FileNotFoundError):
        store.current()
    p = generic_profile(MESSAGE_IDS[0])
    store.activate(store.stage(p))
    for invalid in ("../active", "z" * 64):
        with pytest.raises(ValueError):
            store.activate(invalid)
    with pytest.raises(FileNotFoundError):
        store.activate("0" * 64)
    assert store.current() == p
    path = tmp_path / (p.digest + ".json")
    path.unlink()
    path.symlink_to(tmp_path / "active")
    with pytest.raises(OSError):
        store.load(p.digest)


def test_concurrent_activation_returns_whole_snapshots(tmp_path):
    store = SnapshotStore(tmp_path, BundledSchemaValidator())
    profiles = [generic_profile(m) for m in MESSAGE_IDS]
    for p in profiles:
        store.stage(p)
    store.activate(profiles[0].digest)

    def change(i):
        store.activate(profiles[i % 2].digest)
        assert store.current() in profiles

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(change, range(20)))
    assert not list(tmp_path.glob(".staging-*"))


def test_profile_digest_covers_policy_and_provenance():
    p = generic_profile(MESSAGE_IDS[0])
    for field in ("source_digest", "policy_version", "rule_version", "version"):
        assert replace(p, **{field: "changed"}).digest != p.digest


def test_schema_package_has_no_sdk_dependency():
    package = ROOT / "packages/iso-schemas/src/fednow_iso20022_schemas"
    for file in package.glob("*.py"):
        for node in ast.walk(ast.parse(file.read_text())):
            if isinstance(node, ast.ImportFrom):
                assert not (node.module or "").startswith("fednow_iso20022.")
    assert "dependencies" not in (ROOT / "packages/iso-schemas/pyproject.toml").read_text()


def test_generic_cli(capsys):
    assert main(["--capabilities"]) == 0
    assert len(json.loads(capsys.readouterr().out)["profiles"]) == 2
    assert main([str(FIXTURES / "transfer.xml"), "--profile", MESSAGE_IDS[0]]) == 0
    assert json.loads(capsys.readouterr().out)["scope"] == "document-structure"
    assert main(["/does-not-exist", "--profile", MESSAGE_IDS[0]]) == 1
    assert "INPUT_UNAVAILABLE" in capsys.readouterr().out


def test_release_manifest_and_asset_tampering_fail(tmp_path, monkeypatch):
    import shutil
    from importlib.resources import files

    import fednow_iso20022_schemas as package

    shutil.copytree(str(files(package)), tmp_path / "release")
    monkeypatch.setattr(package, "files", lambda _: tmp_path / "release")
    data = tmp_path / "release/data"
    manifest = (data / "manifest.json").read_bytes()
    (data / "manifest.json").write_bytes(manifest + b" ")
    with pytest.raises(ValueError, match="manifest integrity"):
        package.schema_bytes(MESSAGE_IDS[0])
    (data / "manifest.json").write_bytes(manifest)
    (data / (MESSAGE_IDS[0] + ".xsd")).write_bytes(b"tampered")
    with pytest.raises(ValueError, match="release integrity"):
        package.schema_bytes(MESSAGE_IDS[0])


@pytest.mark.parametrize(
    "name,index,before,after",
    [
        ("transfer", 0, b"12.34", b"21.43"),
        ("transfer", 0, b"Synthetic Debtor", b"Synthetic Creditor"),
        ("status", 1, b"transfer-1", b"wrong-reference"),
        ("status", 1, b"RJCT", b"ACSC"),
    ],
)
def test_semantic_mutations_need_independent_oracle(name, index, before, after):
    original = (FIXTURES / (name + ".xml")).read_bytes()
    mutated = original.replace(before, after)
    assert check(mutated, generic_profile(MESSAGE_IDS[index])).outcome == Outcome.VALID
    parser = etree.XMLParser(remove_blank_text=True)
    assert etree.tostring(etree.fromstring(mutated, parser), method="c14n") != etree.tostring(
        etree.fromstring(original, parser), method="c14n"
    )


def test_stage_rejects_invalid_schema_and_asset_mutation(tmp_path):
    import base64

    from fednow_iso20022.domain.models import SchemaAsset

    store = SnapshotStore(tmp_path, BundledSchemaValidator())
    profile = generic_profile(MESSAGE_IDS[0])
    bad = b'<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"><xs:include schemaLocation="https://example.com/x.xsd"/></xs:schema>'
    asset = SchemaAsset(profile.root_schema, bad, sha256(bad).hexdigest())
    with pytest.raises(ValueError, match="compilation"):
        store.stage(replace(profile, assets=(asset,)))
    digest = store.stage(profile)
    path = tmp_path / (digest + ".json")
    path.chmod(0o600)
    record = json.loads(path.read_bytes())
    record["assets"][0]["content"] = base64.b64encode(bad).decode()
    path.write_text(json.dumps(record))
    with pytest.raises(ValueError, match="digest mismatch"):
        store.load(digest)
