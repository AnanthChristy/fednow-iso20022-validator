"""Regressions from adversarial review, independent of the happy-path tests."""

import ast
import json
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

from fednow_iso20022.api import validate
from fednow_iso20022.application.validation import ValidationService
from fednow_iso20022.domain.models import Code, Limits, Outcome, ParsedMessage, ValidationContext
from fednow_iso20022.profiles.demo import demo_profile
from fednow_iso20022.runtime.isolated import ExecutionBudget, _execute, validate_isolated
from fednow_iso20022.validation.schema import BundledSchemaValidator

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = (ROOT / "data/samples/valid_payment.xml").read_bytes()


def test_spawn_bootstrap_obeys_deadline_with_large_input(tmp_path):
    # Spawn re-imports this main module. Previously a large startup pipe transfer
    # blocked child.start() until this sleep ended, before the watchdog could run.
    script = tmp_path / "slow_bootstrap.py"
    script.write_text("""import json, time
if __name__ != "__main__":
    time.sleep(3)
from fednow_iso20022.runtime.isolated import validate_isolated, ExecutionBudget
from fednow_iso20022.profiles.demo import demo_profile
from fednow_iso20022.domain.models import Limits, ValidationContext
if __name__ == "__main__":
    p = demo_profile()
    start = time.monotonic()
    result = validate_isolated(b"<x>" + b"a" * 800000 + b"</x>", p,
        ValidationContext(p.digest, Limits().digest), budget=ExecutionBudget(.1))
    print(json.dumps({"elapsed": time.monotonic()-start,
        "codes": [c.code.value for c in result.checks]}))
""")
    run = subprocess.run([sys.executable, str(script)], capture_output=True, text=True, timeout=10)
    assert run.returncode == 0, run.stderr
    result = json.loads(run.stdout)
    assert result["elapsed"] < 2
    assert "WORKER_TIMEOUT" in result["codes"]


def test_rejected_policy_digest_is_not_reported_as_effective_policy():
    p, limits = demo_profile(), Limits(max_bytes=1000)
    ctx = ValidationContext(p.digest, "invented-policy")
    for operation in (validate, validate_isolated):
        result = operation(SAMPLE, p, ctx, limits=limits)
        assert result.outcome == Outcome.ERROR
        assert result.policy_digest == limits.digest
        assert result.context.policy_digest == "invented-policy"


def test_real_schema_adapter_accepts_an_independent_parser():
    class IndependentParser:
        def parse(self, content, limits):
            return ParsedMessage(content)

    p, limits = demo_profile(), Limits()
    result = ValidationService(IndependentParser(), BundledSchemaValidator(), limits).validate(
        SAMPLE, p, ValidationContext(p.digest, limits.digest)
    )
    assert result.outcome == Outcome.VALID


def test_schema_rechecks_untrusted_dto_content():
    class IndependentParser:
        def parse(self, content, limits):
            return ParsedMessage(b'<!DOCTYPE x SYSTEM "file:///etc/passwd"><x/>')

    p, limits = demo_profile(), Limits()
    result = ValidationService(IndependentParser(), BundledSchemaValidator(), limits).validate(
        SAMPLE, p, ValidationContext(p.digest, limits.digest)
    )
    assert result.outcome == Outcome.INVALID
    assert Code.DTD_FORBIDDEN in {c.code for c in result.checks}


def test_concrete_adapters_do_not_import_each_other():
    root = ROOT / "packages/sdk/src/fednow_iso20022"
    for module, forbidden in (("validation", "parsing"), ("parsing", "validation")):
        for path in (root / module).glob("*.py"):
            for node in ast.walk(ast.parse(path.read_text())):
                if isinstance(node, ast.ImportFrom):
                    assert forbidden not in (node.module or "").split(".")
                if isinstance(node, ast.Import):
                    assert all(forbidden not in alias.name.split(".") for alias in node.names)


def _wrong_result(buffer, size, content, profile, context, limits, budget):
    result = replace(
        validate(content, profile, context, limits=limits), profile_digest="wrong-profile"
    )
    payload = result.to_json().encode()
    buffer[: len(payload)] = payload
    size.value = len(payload)


def test_worker_result_must_match_request_snapshot():
    p, limits = demo_profile(), Limits()
    result = _execute(
        _wrong_result,
        SAMPLE,
        p,
        ValidationContext(p.digest, limits.digest),
        limits,
        ExecutionBudget(),
    )
    assert Code.WORKER_FAILED in {c.code for c in result.checks}


def test_runner_rejects_oversize_workload_before_serialization(monkeypatch):
    import fednow_iso20022.runtime.isolated as runner

    p, limits = demo_profile(), Limits(max_bytes=9 * 1024 * 1024)

    def forbidden(*args, **kwargs):
        raise AssertionError("Oversize input must not be serialized")

    monkeypatch.setattr(runner.pickle, "dumps", forbidden)
    result = validate_isolated(
        b"x" * (8 * 1024 * 1024), p, ValidationContext(p.digest, limits.digest), limits=limits
    )
    assert Code.EXECUTION_LIMIT in {c.code for c in result.checks}


def test_parent_allocation_failure_is_controlled(monkeypatch):
    import fednow_iso20022.runtime.isolated as runner

    def broken(*args, **kwargs):
        raise OSError("SECRET_HOST_DETAIL")

    monkeypatch.setattr(runner.multiprocessing, "get_context", broken)
    p, limits = demo_profile(), Limits()
    result = validate_isolated(SAMPLE, p, ValidationContext(p.digest, limits.digest))
    assert Code.WORKER_FAILED in {c.code for c in result.checks}
    assert "SECRET_HOST_DETAIL" not in result.to_json()
