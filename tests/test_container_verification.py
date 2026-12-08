"""Adversarial checks for the acceptance gates, independent of Docker availability."""

import copy
import runpy
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/container_environment.py"
GATES = runpy.run_path(str(SCRIPT))


def environment():
    return {
        "system": "linux",
        "architecture": "x86_64",
        "uid": 10001,
        "gid": 10001,
        "cgroup_v2": dict(GATES["EXPECTED_LIMITS"]),
        "security": {"CapEff": "0000000000000000", "NoNewPrivs": "1", "Seccomp": "2"},
        "interfaces": ["lo"],
        "mounts": {
            "/": ["ro"],
            "/tmp": ["rw", "nosuid", "nodev", "noexec"],
            "/runtime": ["rw", "nosuid", "nodev"],
            "/evidence": ["rw"],
        },
    }


@pytest.mark.parametrize(
    "change",
    [
        {"uid": 0},
        {"gid": 0},
        {"interfaces": ["lo", "eth0"]},
        {"cgroup_v2": {}},
        {"security": {}},
        {"mounts": {}},
        {"architecture": "aarch64"},
    ],
)
def test_weakened_container_is_rejected(change):
    valid = environment()
    GATES["verify_environment"](valid)
    invalid = copy.deepcopy(valid)
    invalid.update(change)
    with pytest.raises(ValueError):
        GATES["verify_environment"](invalid)


@pytest.mark.parametrize(
    "mount,flags",
    [
        ("/", ["rw"]),
        ("/tmp", ["rw", "nosuid", "nodev"]),
        ("/runtime", ["rw", "nosuid", "nodev", "noexec"]),
    ],
)
def test_weakened_mount_is_rejected(mount, flags):
    record = environment()
    record["mounts"][mount] = flags
    with pytest.raises(ValueError):
        GATES["verify_environment"](record)


@pytest.mark.parametrize("mutation", ["skip", "failure", "missing", "duplicate", "wrong-module"])
def test_incomplete_evidence_fails_even_with_optimized_python(tmp_path, mutation):
    root = ET.Element("testsuites")
    suite = ET.SubElement(root, "testsuite")
    for module, name in sorted(GATES["REQUIRED_TESTS"]):
        ET.SubElement(suite, "testcase", classname=module, name=name)
    path = tmp_path / "tests.xml"
    ET.ElementTree(root).write(path)
    GATES["verify_tests"](path)
    first = suite[0]
    if mutation in {"skip", "failure"}:
        ET.SubElement(first, "skipped" if mutation == "skip" else "failure")
    elif mutation == "missing":
        suite.remove(first)
    elif mutation == "duplicate":
        suite.append(copy.deepcopy(first))
    else:
        first.set("classname", "unrelated.module")
    ET.ElementTree(root).write(path)
    result = subprocess.run([sys.executable, "-O", str(SCRIPT), str(path)], capture_output=True)
    assert result.returncode != 0
    assert b"Required test did not pass" in result.stderr or b"failures/errors" in result.stderr
