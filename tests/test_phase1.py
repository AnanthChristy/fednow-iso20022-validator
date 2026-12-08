import ast
import itertools
import json
import subprocess
import sys
from dataclasses import FrozenInstanceError, replace
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path

import pytest
from fednow_iso20022.api import validate
from fednow_iso20022.application.validation import ValidationService
from fednow_iso20022.domain.errors import ValidationFailure
from fednow_iso20022.domain.models import (
    Check,
    Code,
    Evidence,
    Limits,
    Outcome,
    ProfileSnapshot,
    SchemaAsset,
    Status,
    ValidationContext,
    aggregate,
)
from fednow_iso20022.parsing.xml import SafeXmlParser
from fednow_iso20022.profiles.demo import demo_profile
from fednow_iso20022.runtime.isolated import ExecutionBudget, _execute, validate_isolated

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = (ROOT / "data/samples/valid_payment.xml").read_bytes()


def context(profile, limits=Limits(), **kwargs):
    return ValidationContext(profile.digest, limits.digest, **kwargs)


def check(content=SAMPLE, limits=Limits(), profile=None, **kwargs):
    profile = profile or demo_profile()
    return validate(content, profile, context(profile, limits, **kwargs), limits=limits)


def codes(result):
    return {c.code for c in result.checks}


@pytest.mark.parametrize("statuses", list(itertools.product(list(Status), repeat=3)))
def test_aggregation_precedence(statuses):
    checks = tuple(Check(str(i), s) for i, s in enumerate(statuses))
    expected = (
        Outcome.INVALID
        if Status.FAIL in statuses
        else Outcome.ERROR
        if Status.ERROR in statuses
        else Outcome.INCOMPLETE
        if Status.UNAVAILABLE in statuses
        else Outcome.VALID
        if Status.PASS in statuses
        else Outcome.INCOMPLETE
    )
    assert aggregate(checks) == expected


def test_advisories_do_not_override_required_pass():
    assert (
        aggregate((Check("schema", Status.PASS), Check("advisory", Status.FAIL, required=False)))
        == Outcome.VALID
    )
    assert aggregate(()) == Outcome.ERROR


def test_frozen_context_and_determinism():
    profile = demo_profile()
    ctx = context(
        profile, evaluation_time=datetime(2026, 1, 1, tzinfo=timezone(timedelta(hours=2)))
    )
    assert ctx.evaluation_time.hour == 22
    with pytest.raises(FrozenInstanceError):
        ctx.role = "sender_under_test"
    assert validate(SAMPLE, profile, ctx) == validate(SAMPLE, profile, ctx)
    with pytest.raises(ValueError):
        context(profile, evaluation_time=datetime(2026, 1, 1))
    with pytest.raises(ValueError):
        context(profile, evidence=[])
    with pytest.raises(ValueError):
        Evidence("caller", datetime(2026, 1, 1), datetime(2026, 1, 2))


def test_missing_context_and_known_failure_precedence():
    profile = replace(demo_profile(), requires_evaluation_time=True)
    assert check(profile=profile).outcome == Outcome.INCOMPLETE
    assert check(b"<bad", profile=profile).outcome == Outcome.INVALID
    p = demo_profile()
    assert validate(SAMPLE, p, replace(context(p), profile_digest="wrong")).outcome == Outcome.ERROR


@pytest.mark.parametrize(
    "xml",
    [
        b'<!DOCTYPE x [<!ENTITY e "secret">]><x>&e;</x>',
        b'<!DOCTYPE x SYSTEM "file:///etc/passwd"><x/>',
        b'<!DOCTYPE x SYSTEM "https://invalid.example/schema"><x/>',
        '<!DOCTYPE x [<!ENTITY e "secret">]><x>&e;</x>'.encode("utf-16"),
    ],
)
def test_dtd_rejected_before_tree_parsing(xml):
    result = check(xml)
    assert result.outcome == Outcome.INVALID
    assert Code.DTD_FORBIDDEN in codes(result)


@pytest.mark.parametrize("encoding", ["utf-8", "utf-16", "utf-16-le", "utf-16-be"])
def test_supported_encodings(encoding):
    text = SAMPLE.decode().replace(
        'encoding="UTF-8"',
        f'encoding="{encoding.upper().replace("-LE", "LE").replace("-BE", "BE")}"',
    )
    assert check(text.encode(encoding)).outcome == Outcome.VALID


def test_unsupported_and_mismatched_encodings():
    assert check(b'<?xml version="1.0" encoding="ISO-8859-1"?><x/>').outcome == Outcome.INCOMPLETE
    assert check(b'<?xml version="1.0" encoding="UTF-16"?><x/>').outcome == Outcome.INVALID


@pytest.mark.parametrize(
    "content,limits",
    [
        (b"<a/>", Limits(max_bytes=3)),
        (b"<a><b/></a>", Limits(max_depth=1)),
        (b"<a><b/><c/></a>", Limits(max_elements=2)),
        (b'<a x="1" y="2"/>', Limits(max_attributes=1)),
        (b"<a>" + b"x" * 9000 + b"</a>", Limits(max_text=8000)),
    ],
)
def test_incremental_limits(content, limits):
    assert Code.INPUT_LIMIT in codes(check(content, limits))


def profile_for(root, dependencies=()):
    def asset(name, data):
        return SchemaAsset(name, data, sha256(data).hexdigest())

    return ProfileSnapshot(
        "test", "1", "root.xsd", (asset("root.xsd", root),) + tuple(asset(*a) for a in dependencies)
    )


def test_allowlisted_schema_include():
    root = (
        b'<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">'
        b'<xs:include schemaLocation="types.xsd"/><xs:element name="x" type="T"/></xs:schema>'
    )
    dep = (
        b'<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">'
        b'<xs:simpleType name="T"><xs:restriction base="xs:string"/></xs:simpleType></xs:schema>'
    )
    p = profile_for(root, (("types.xsd", dep),))
    assert check(b"<x>yes</x>", profile=p).outcome == Outcome.VALID


@pytest.mark.parametrize(
    "location",
    [
        "file:///etc/passwd",
        "https://invalid.example/x.xsd",
        "../root.xsd",
        "missing.xsd",
        "bundle:///root.xsd",
        "%2e%2e/root.xsd",
    ],
)
def test_schema_resolver_never_falls_back(location):
    root = (
        '<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">'
        f'<xs:include schemaLocation="{location}"/></xs:schema>'
    ).encode()
    assert Code.SCHEMA_CONFIGURATION in codes(check(b"<x/>", profile=profile_for(root)))


def test_snapshot_integrity_and_scope():
    with pytest.raises(ValueError):
        SchemaAsset("root.xsd", b"bad", "wrong")
    with pytest.raises(ValueError):
        SchemaAsset("../root.xsd", b"bad", sha256(b"bad").hexdigest())
    with pytest.raises(ValueError):
        replace(demo_profile(), scope="FedNow-conformant")
    a = demo_profile()
    b = replace(a, version="new")
    assert a.digest != b.digest
    assert check(profile=a).outcome == Outcome.VALID


def test_error_values_never_leak():
    sentinel = "PRIVATE_ACCOUNT_SENTINEL"
    result = check(SAMPLE.replace(b"150000.00", sentinel.encode()))
    assert result.outcome == Outcome.INVALID
    assert sentinel not in result.to_json()


def test_application_ports_are_replaceable():
    class Parser:
        def parse(self, content, limits):
            return "private handle"

    class Schemas:
        def validate(self, document, profile, limits):
            assert document == "private handle"
            raise ValidationFailure(Code.INVALID_STRUCTURE)

    p = demo_profile()
    result = ValidationService(Parser(), Schemas(), Limits()).validate(b"test", p, context(p))
    assert result.outcome == Outcome.INVALID

    class Broken:
        def parse(self, content, limits):
            raise RuntimeError("PRIVATE_SECRET")

    result = ValidationService(Broken(), Schemas(), Limits()).validate(b"test", p, context(p))
    assert result.outcome == Outcome.ERROR
    assert "PRIVATE_SECRET" not in result.to_json()


def test_dependency_direction():
    root = ROOT / "packages/sdk/src/fednow_iso20022"
    for path in [
        *(root / "domain").glob("*.py"),
        *(root / "application").glob("*.py"),
        root / "ports.py",
    ]:
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.Import):
                names = [n.name for n in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            else:
                continue
            assert not any(
                part
                in {
                    "lxml",
                    "fastapi",
                    "sqlalchemy",
                    "multiprocessing",
                    "parsing",
                    "validation",
                    "runtime",
                    "api",
                }
                for name in names
                for part in name.split(".")
            ), path


def _hang(buffer, size, *args):
    import time

    time.sleep(60)


def _crash(buffer, size, *args):
    import os

    os._exit(7)


def test_worker_timeout_crash_cleanup_and_recovery():
    import multiprocessing
    import time

    memory = 512 * 1024 * 1024 if sys.platform == "linux" else None
    p = demo_profile()
    before = {c.pid for c in multiprocessing.active_children()}
    start = time.monotonic()
    result = _execute(_hang, SAMPLE, p, context(p), Limits(), ExecutionBudget(0.15, memory))
    assert Code.WORKER_TIMEOUT in codes(result)
    assert time.monotonic() - start < 3
    result = _execute(_crash, SAMPLE, p, context(p), Limits(), ExecutionBudget(3, memory))
    assert Code.WORKER_FAILED in codes(result)
    assert (
        validate_isolated(SAMPLE, p, context(p), budget=ExecutionBudget(5, memory)).outcome
        == Outcome.VALID
    )
    assert {c.pid for c in multiprocessing.active_children()} == before


def test_runner_rejects_unsupported_hard_memory_cap():
    if sys.platform == "linux":
        pytest.skip("Unsupported-platform check only")
    p = demo_profile()
    result = validate_isolated(
        SAMPLE, p, context(p), budget=ExecutionBudget(memory_bytes=512 * 1024 * 1024)
    )
    assert Code.ISOLATION_UNSUPPORTED in codes(result)


def test_cli_json_parity_including_isolated():
    expected = json.loads(check().to_json())
    for flags in (("--json",), ("--json", "--isolated")):
        run = subprocess.run(
            [
                sys.executable,
                str(ROOT / "main.py"),
                str(ROOT / "data/samples/valid_payment.xml"),
                *flags,
            ],
            capture_output=True,
            text=True,
            timeout=10,
        )
        assert run.returncode == 0, run.stderr
        assert json.loads(run.stdout) == expected


def test_private_tree_is_not_in_public_result():
    result = check()
    assert "original" not in result.to_json()
    assert not hasattr(result, "tree")
    original = bytes(SAMPLE)
    SafeXmlParser().parse(original, Limits())
    assert original == SAMPLE


@pytest.mark.parametrize("content", [b"<broken", SAMPLE, b"<x/>" * 100])
def test_embedded_isolated_parity_for_failures(content):
    p = demo_profile()
    limits = Limits(max_bytes=800)
    ctx = context(p, limits)
    assert validate(content, p, ctx, limits=limits) == validate_isolated(
        content, p, ctx, limits=limits
    )
    wrong = replace(ctx, profile_digest="wrong")
    assert validate(content, p, wrong, limits=limits) == validate_isolated(
        content, p, wrong, limits=limits
    )


def test_non_bytes_inputs_return_controlled_results():
    p = demo_profile()
    for value in (None, "<x/>", bytearray(b"<x/>")):
        assert validate(value, p, context(p)).outcome == Outcome.INVALID
        assert validate_isolated(value, p, context(p)).outcome == Outcome.INVALID


def test_excluded_claims_cannot_disappear():
    p = replace(demo_profile(), excluded_checks=())
    assert "signature verification" in check(profile=p).excluded_checks
    assert "FedNow conformance" in check(profile=p).excluded_checks


def test_evidence_is_labeled_and_roundtrips_in_worker():
    p = demo_profile()
    t = datetime(2026, 1, 1, tzinfo=timezone.utc)
    ctx = context(p, evidence=(Evidence("caller-record", t, t + timedelta(days=1)),))
    result = validate_isolated(SAMPLE, p, ctx)
    assert result == validate(SAMPLE, p, ctx)
    assert "not independently verified" in result.to_json()


def _oversize_result(buffer, size, *args):
    size.value = len(buffer) + 1


def test_worker_rejects_invalid_result_size():
    p = demo_profile()
    result = _execute(_oversize_result, SAMPLE, p, context(p), Limits(), ExecutionBudget())
    assert Code.WORKER_FAILED in codes(result)


def _memory_exhaustion(buffer, size, content, profile, ctx, limits, budget):
    from fednow_iso20022.runtime.isolated import _worker

    allocation = bytearray(1024 * 1024 * 1024)
    assert allocation is not None
    _worker(buffer, size, content, profile, ctx, limits, budget)


@pytest.mark.skipif(sys.platform != "linux", reason="Linux address-space cap only")
def test_linux_memory_cap_kills_excess_allocation_and_recovers():
    p = demo_profile()
    budget = ExecutionBudget(memory_bytes=512 * 1024 * 1024)
    result = _execute(_memory_exhaustion, SAMPLE, p, context(p), Limits(), budget)
    assert Code.WORKER_FAILED in codes(result)
    assert validate_isolated(SAMPLE, p, context(p), budget=budget).outcome == Outcome.VALID


def test_schema_dtd_and_input_hints_do_not_trigger_external_loads():
    bad = b'<!DOCTYPE x SYSTEM "file:///etc/passwd"><x/>'
    assert Code.SCHEMA_CONFIGURATION in codes(check(b"<x/>", profile=profile_for(bad)))
    hinted = SAMPLE.replace(
        b"<Document ",
        b'<Document xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
        b'xsi:schemaLocation="urn:ignore https://invalid.example/x.xsd" ',
    )
    assert check(hinted).outcome == Outcome.VALID


def test_check_status_and_profile_configuration_are_typed():
    with pytest.raises(ValueError):
        Check("schema", "invented-status")
    with pytest.raises(ValueError):
        replace(demo_profile(), requires_evaluation_time="yes")


def test_small_message_budget_does_not_limit_schema_bytes():
    schema = (
        b'<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">'
        b'<xs:element name="x" type="xs:string"/></xs:schema>'
    )
    result = check(b"<x/>", limits=Limits(max_bytes=10), profile=profile_for(schema))
    assert result.outcome == Outcome.VALID
