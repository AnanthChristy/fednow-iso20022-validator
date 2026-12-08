"""Record the reference container and fail if required isolation tests were skipped."""

import json
import os
import platform
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

if len(sys.argv) == 2:
    cases = ET.parse(sys.argv[1]).getroot().findall(".//testcase")
    required = {
        "test_linux_memory_cap_kills_excess_allocation_and_recovers",
        "test_simulator_linux_memory_cap_and_recovery",
        "test_worker_timeout_crash_cleanup_and_recovery",
        "test_process_timeout_recovery_and_hostile_xml",
        "test_worker_death_recovers",
        "test_cancelled_await_keeps_child_slot_reserved_until_reaped",
    }
    for name in required:
        found = [c for c in cases if c.get("name") == name]
        assert len(found) == 1 and not list(found[0]), f"Required test did not pass: {name}"
    print("Required memory, watchdog, recovery and child-reaping tests passed without skips.")
else:
    expected = {
        "memory.max": "2147483648",
        "memory.swap.max": "0",
        "pids.max": "128",
        "cpu.max": "200000 100000",
    }
    actual = {name: (Path("/sys/fs/cgroup") / name).read_text().strip() for name in expected}
    assert sys.platform == "linux" and platform.machine() == "x86_64"
    assert os.getuid() == 10001
    assert actual == expected, actual
    status = Path("/proc/self/status").read_text().splitlines()
    security = {
        line.split(":")[0]: line.split(":")[1].strip()
        for line in status
        if line.startswith(("CapEff:", "NoNewPrivs:", "Seccomp:"))
    }
    assert security == {"CapEff": "0000000000000000", "NoNewPrivs": "1", "Seccomp": "2"}
    record = {
        "kernel": platform.release(),
        "architecture": platform.machine(),
        "python": sys.version,
        "uid": os.getuid(),
        "cgroup_v2": actual,
        "security": security,
    }
    Path("/evidence/environment.json").write_text(json.dumps(record, indent=2) + "\n")
    print(json.dumps(record, indent=2))
