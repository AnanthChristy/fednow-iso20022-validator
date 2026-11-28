"""Documentation checks tied to actual contracts and runnable examples."""

import asyncio
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote

from fednow_iso20022.profiles.generic import generic_profile
from fednow_simulator.composition import compose

ROOT = Path(__file__).resolve().parents[1]
DOCS = [
    "README.md",
    "SECURITY.md",
    "CHANGELOG.md",
    "docs/installation.md",
    "docs/onboarding.md",
    "docs/api.md",
    "docs/capabilities.md",
    "docs/verification.md",
    "docs/release-checklist.md",
]


def test_generated_capabilities_are_current_and_plans_disabled():
    subprocess.run(
        [sys.executable, str(ROOT / "scripts/generate_capabilities.py"), "--check"], check=True
    )
    manifest = json.loads((ROOT / "capabilities.json").read_text())
    assert all(
        not c.get("enabled", False) for c in manifest["capabilities"] if c["status"] == "planned"
    )


def test_manifest_matches_runtime_profiles_roles_scenarios_and_policies():
    async def run():
        _, queries = compose(development_no_memory_cap=True)
        runtime = json.loads((await queries.capabilities()).data)
        manifest = json.loads((ROOT / "capabilities.json").read_text())
        sim = next(c for c in manifest["capabilities"] if c["id"] == "asynchronous-simulator")
        for field in (
            "roles",
            "scenarios",
            "profile_digest",
            "policy_digest",
            "status_source_sha256",
        ):
            assert sim[field] == runtime[field]
        for message in manifest["generic_targets"]["messages"]:
            assert generic_profile(message).scope == "document-structure"
        assert runtime["fednow_conformance"] is False
        assert runtime["settlement"] is False

    asyncio.run(run())


def test_new_documentation_local_links_resolve():
    for name in DOCS:
        source = ROOT / name
        for raw in re.findall(r"\]\(([^)]+)\)", source.read_text()):
            if "://" in raw or raw.startswith("#"):
                continue
            target, _, anchor = unquote(raw).partition("#")
            path = (source.parent / target).resolve()
            assert path.is_relative_to(ROOT), (name, raw)
            assert path.exists(), (name, raw)
            if anchor:
                headings = re.findall(r"^#+ (.+)$", path.read_text(), re.MULTILINE)
                slugs = [re.sub(r"[^\w -]", "", h.lower()).replace(" ", "-") for h in headings]
                assert anchor in slugs, (name, raw)


def test_sdk_quickstart_emits_scoped_result_without_xml():
    completed = subprocess.run(
        [sys.executable, str(ROOT / "examples/sdk_quickstart.py")],
        capture_output=True,
        text=True,
        check=True,
        timeout=10,
    )
    result = json.loads(completed.stdout)
    assert result["outcome"] == "valid_for_scope"
    assert result["scope"] == "document-structure"
    assert "FedNow conformance" in result["excluded_checks"]
    assert "Synthetic Debtor" not in completed.stdout


def test_generator_rejects_enabling_planned_work():
    import pytest

    spec = importlib.util.spec_from_file_location(
        "capability_generator", ROOT / "scripts/generate_capabilities.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    manifest = json.loads((ROOT / "capabilities.json").read_text())
    next(c for c in manifest["capabilities"] if c["status"] == "planned")["enabled"] = True
    with pytest.raises(ValueError, match="Planned capabilities"):
        module.render(manifest)
