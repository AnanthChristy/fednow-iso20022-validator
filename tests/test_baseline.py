import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest
from fednow_iso20022.demo import validate_demo

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "data/samples/valid_payment.xml"
spec = importlib.util.spec_from_file_location("mock_screening", ROOT / "examples/mock_screening.py")
mock = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mock)


def test_sample_matches_demo_only():
    assert validate_demo(SAMPLE)
    assert mock.screen_demo(str(SAMPLE)) == "clear"


@pytest.mark.parametrize("content", ["<broken", "<Document/>", "<!DOCTYPE x><x/>"])
def test_invalid_demo_inputs(tmp_path, content):
    source = tmp_path / "input.xml"
    source.write_text(content)
    assert not validate_demo(source)


def test_absent_file(tmp_path):
    missing = tmp_path / "missing.xml"
    assert not validate_demo(missing)
    assert mock.screen_demo(str(missing)) == "unavailable"


@pytest.mark.parametrize("replacement", ["", "<Dbtr><Nm> </Nm></Dbtr>"])
def test_missing_or_blank_participant_is_incomplete(tmp_path, replacement):
    text = SAMPLE.read_text()
    start, end = text.index("<Dbtr>"), text.index("</Dbtr>") + len("</Dbtr>")
    source = tmp_path / "missing-party.xml"
    source.write_text(text[:start] + replacement + text[end:])
    assert mock.screen_demo(str(source)) == "incomplete"


def test_wrong_namespace_cannot_pass_screening(tmp_path):
    source = tmp_path / "wrong.xml"
    source.write_text(SAMPLE.read_text().replace("urn:iso:", "urn:wrong:"))
    assert mock.screen_demo(str(source)) == "incomplete"


def test_synthetic_match(tmp_path):
    source = tmp_path / "match.xml"
    source.write_text(SAMPLE.read_text().replace("Acme Corporation US", "known_hacker_group"))
    assert mock.screen_demo(str(source)) == "potential_match"


def test_cli_is_truthful_and_compatible():
    result = subprocess.run(
        [sys.executable, str(ROOT / "main.py"), str(SAMPLE)], capture_output=True, text=True
    )
    assert result.returncode == 0
    assert "DEMO ONLY" in result.stdout
    assert "No payment was sent or settled" in result.stdout
    for phrase in ("Sent to FedNow Core", "Cleared for Settlement", "OFAC Screening Passed"):
        assert phrase not in result.stdout


def test_cli_error_does_not_disclose_values(tmp_path):
    sentinel = "PRIVATE_ACCOUNT_SENTINEL_132456789"
    source = tmp_path / "bad.xml"
    source.write_text(SAMPLE.read_text().replace("150000.00", sentinel))
    result = subprocess.run(
        [sys.executable, str(ROOT / "main.py"), str(source)], capture_output=True, text=True
    )
    assert result.returncode == 1
    assert sentinel not in result.stdout + result.stderr
    assert "Traceback" not in result.stderr


def test_capability_manifest_does_not_enable_planned_work():
    manifest = json.loads((ROOT / "capabilities.json").read_text())
    assert manifest["generic_targets"]["artifacts_verified"]
    assert manifest["generic_targets"]["distribution_verified"]
    for capability in manifest["capabilities"]:
        if capability["status"] == "planned":
            assert capability["enabled"] is False


def test_packaged_schema_matches_legacy_demo():
    from importlib.resources import files

    packaged = files("fednow_iso20022").joinpath("data/demo_payment.xsd").read_bytes()
    assert packaged == (ROOT / "data/schemas/simple_pacs008.xsd").read_bytes()


@pytest.mark.parametrize("role", ["Dbtr", "Cdtr"])
@pytest.mark.parametrize(
    "name",
    [
        "<Nm>Clean <Alias>KNOWN_HACKER_GROUP</Alias></Nm>",
        "<Nm>KNOWN_<!-- split -->HACKER_GROUP</Nm>",
        "<Nm>Clean</Nm><Nm>KNOWN_HACKER_GROUP</Nm>",
    ],
)
def test_ambiguous_participant_content_cannot_pass(tmp_path, role, name):
    text = SAMPLE.read_text()
    start, end = text.index(f"<{role}>"), text.index(f"</{role}>") + len(f"</{role}>")
    source = tmp_path / "ambiguous.xml"
    source.write_text(text[:start] + f"<{role}>{name}</{role}>" + text[end:])
    assert mock.screen_demo(str(source)) == "incomplete"


def test_duplicate_party_cannot_pass(tmp_path):
    text = SAMPLE.read_text().replace("</Dbtr>", "</Dbtr><Dbtr/>")
    source = tmp_path / "duplicate.xml"
    source.write_text(text)
    assert mock.screen_demo(str(source)) == "incomplete"


def test_incomplete_second_transaction_cannot_pass(tmp_path):
    text = SAMPLE.read_text().replace(
        "</CstmrCdtTrfInitn>",
        "<CdtTrfTxInf><Dbtr><Nm>Clean</Nm></Dbtr></CdtTrfTxInf></CstmrCdtTrfInitn>",
    )
    source = tmp_path / "multiple.xml"
    source.write_text(text)
    assert mock.screen_demo(str(source)) == "incomplete"


def test_file_uris_are_not_local_path_inputs():
    assert not validate_demo(SAMPLE.as_uri())
    assert mock.screen_demo(SAMPLE.as_uri()) == "unavailable"


def test_directory_input_is_unavailable(tmp_path):
    assert not validate_demo(tmp_path)
    assert mock.screen_demo(str(tmp_path)) == "unavailable"


def test_wrapped_transaction_not_treated_as_demo(tmp_path):
    text = SAMPLE.read_text()
    text = text[text.index("<Document") :]
    source = tmp_path / "wrapped.xml"
    source.write_text("<Other>" + text + "</Other>")
    assert mock.screen_demo(str(source)) == "incomplete"
