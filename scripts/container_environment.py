"""Fail closed on weakened reference settings or incomplete isolation-test evidence."""

import json
import os
import platform
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

EXPECTED_LIMITS = {
    "memory.max": "2147483648",
    "memory.swap.max": "0",
    "pids.max": "128",
    "cpu.max": "200000 100000",
}
REQUIRED_TESTS = {
    ("tests.test_phase1", "test_linux_memory_cap_kills_excess_allocation_and_recovers"),
    ("tests.test_phase3", "test_simulator_linux_memory_cap_and_recovery"),
    ("tests.test_phase1", "test_worker_timeout_crash_cleanup_and_recovery"),
    ("tests.test_phase3", "test_process_timeout_recovery_and_hostile_xml"),
    ("tests.test_phase3", "test_worker_death_recovers"),
    ("tests.test_phase3", "test_cancelled_await_keeps_child_slot_reserved_until_reaped"),
}


def require(condition, message):
    # Do not use assert: these acceptance gates must survive python -O.
    if not condition:
        raise ValueError(message)


def verify_tests(path):
    cases = ET.parse(path).getroot().findall(".//testcase")
    require(bool(cases), "Empty test report")
    require(
        not any(c.find("failure") is not None or c.find("error") is not None for c in cases),
        "Test report contains failures/errors",
    )
    for module, name in REQUIRED_TESTS:
        found = [c for c in cases if (c.get("classname"), c.get("name")) == (module, name)]
        require(len(found) == 1 and not list(found[0]), f"Required test did not pass: {name}")


def verify_environment(record):
    require(record["system"] == "linux" and record["architecture"] == "x86_64", "Platform")
    require(record["uid"] == record["gid"] == 10001, "Non-root identity")
    require(record["cgroup_v2"] == EXPECTED_LIMITS, "Cgroup limits")
    require(
        record["security"] == {"CapEff": "0000000000000000", "NoNewPrivs": "1", "Seccomp": "2"},
        "Process security",
    )
    require(record["interfaces"] == ["lo"], "External network interface present")
    for mount, flags in {
        "/": {"ro"},
        "/tmp": {"rw", "nosuid", "nodev", "noexec"},
        "/runtime": {"rw", "nosuid", "nodev"},
        "/evidence": {"rw"},
    }.items():
        require(flags <= set(record["mounts"].get(mount, [])), f"Mount restrictions: {mount}")
    require("noexec" not in record["mounts"]["/runtime"], "Runtime libraries cannot execute")


def collect_environment():
    status = Path("/proc/self/status").read_text().splitlines()
    mounts = {}
    for line in Path("/proc/self/mountinfo").read_text().splitlines():
        fields = line.split()
        if fields[4] in {"/", "/tmp", "/runtime", "/evidence"}:
            mounts[fields[4]] = sorted(fields[5].split(","))
    return {
        "system": sys.platform,
        "kernel": platform.release(),
        "architecture": platform.machine(),
        "python": sys.version,
        "uid": os.getuid(),
        "gid": os.getgid(),
        "cgroup_v2": {
            name: (Path("/sys/fs/cgroup") / name).read_text().strip() for name in EXPECTED_LIMITS
        },
        "security": {
            line.split(":")[0]: line.split(":")[1].strip()
            for line in status
            if line.startswith(("CapEff:", "NoNewPrivs:", "Seccomp:"))
        },
        "interfaces": sorted(p.name for p in Path("/sys/class/net").iterdir()),
        "mounts": mounts,
    }


def main():
    if len(sys.argv) == 2:
        verify_tests(sys.argv[1])
        print("Required memory, watchdog, recovery and child-reaping tests passed without skips.")
    else:
        require(len(sys.argv) == 1, "Usage: container_environment.py [junit.xml]")
        record = collect_environment()
        verify_environment(record)
        Path("/evidence/environment.json").write_text(json.dumps(record, indent=2) + "\n")
        print(json.dumps(record, indent=2))


if __name__ == "__main__":
    main()
