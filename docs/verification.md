# Verification evidence and pending checks

Updated 2026-12-07 (America/Los_Angeles). Passing code checks is not FedNow certification or permission to
publish. Evidence applies to a specific commit/platform; do not transfer it silently
to a later candidate or a different runtime.

## Recorded baseline

| Evidence | Exact scope | Result |
| --- | --- | --- |
| Phase 3 native | 855dee41da676257568b6c1f2bb3ec050ecc4e74; macOS arm64, CPython 3.12.3 | 288 passed, 2 Linux-only skips; SDK/simulator wheel checks passed |
| Phase 3 Ubuntu CI | Same commit; Ubuntu 26.04 runner image 20261122.9.1, x64; CPython 3.12.16 and 3.13.18 | Each job: 289 passed, 1 intentional unsupported-platform-check skip; builds and both wheel environments passed |
| Phase 4 candidate | `a86362edd36e08427146968a01ad2408180dcb51`; macOS 26.6.2 build 25G83, arm64; CPython 3.12.3 | 293 passed, 2 Linux-only skips; lint, format, builds, fresh SDK/simulator wheel checks and SDK quickstart passed; Linux evidence below |
| Phase 4 Ubuntu CI | `a86362edd36e08427146968a01ad2408180dcb51`; Ubuntu 26.04 image 20261129.15.1, x64; CPython 3.12.16 and 3.13.18 | Each job: 294 passed, 1 intentional unsupported-platform-check skip; lint, documentation gates, builds, SDK quickstart and both installed environments passed |

The [reviewed GitHub Actions run](https://github.com/AnanthChristy/fednow-iso20022-validator/actions/runs/46184149095)
contains the Ubuntu matrix and installed launcher logs. The sole Linux skip is the
test of rejecting memory-cap requests on unsupported platforms; both Linux memory
allocation/recovery tests apply on this runner and passed. The simulator's installed
launcher check uses its 512 MiB Linux cap by default. These results supersede the
Phase 3 report's then-pending Ubuntu checks **for that Phase 3 commit only**.

Local tool/dependency versions: uv 0.12.19, lxml 6.1.3, pytest 9.2.0, Ruff 0.17.5,
Hatchling 1.33.0, build 1.6.1. Package candidates: SDK 0.1.0, schemas 1.0.0,
simulator 0.1.0. `uv.lock` records full resolution. Runtime library bounds in package
metadata are broader than this tested lock; arbitrary later resolutions are not
covered by this evidence. Python >=3.12 metadata is not proof of every later Python.

## Phase 4 Linux evidence

The [push run](https://github.com/AnanthChristy/fednow-iso20022-validator/actions/runs/48009014120)
verified a86362e directly; the [PR run](https://github.com/AnanthChristy/fednow-iso20022-validator/actions/runs/48009049057)
also passed against main's merge preview. Both SDK and simulator Linux memory-cap
allocation/recovery tests ran and passed. The only skip is the negative unsupported-
platform check, which intentionally does not apply on Linux. There were no CI failures.
Logs use 2026-12-08 UTC, corresponding to 2026-12-07 in America/Los_Angeles.

This evidence update is a later documentation commit. Its exact final-head CI results
are recorded in [PR #2](https://github.com/AnanthChristy/fednow-iso20022-validator/pull/2)
and GitHub checks; a86362e evidence alone does not validate later changes.

## Remaining Linux verification gates

- Require successful Ubuntu Python 3.12/3.13 checks at the final PR head before merge
  or release; record the exact head and run URLs in the PR. Repeat after any new commit.
- The selected Docker/Linux amd64 reference passed the container workload and
  memory/watchdog checks described below. Require the same container jobs at the
  release SHA. Other runtimes/configurations remain unverified; VM-only checks
  must not substitute for the container jobs.
- Repeat these gates for a release candidate if any runtime code, dependency, profile,
  packaging or execution configuration changes. Native macOS tests still skip the two
  Linux-only cap tests and provide no equivalent hard memory ceiling.

Exact cap tests:

```sh
uv run --locked pytest -q -rs \
  tests/test_phase1.py::test_linux_memory_cap_kills_excess_allocation_and_recovers \
  tests/test_phase3.py::test_simulator_linux_memory_cap_and_recovery
```

Both must run and pass on Linux. A skipped test or an explicit development opt-out
cannot close the Linux cap gate. RLIMIT_AS bounds child address space; it is not a
container aggregate-memory limit or a hostile-code sandbox. The worker wall watchdog
covers bounded work after parent preparation, not an end-to-end service SLA.

## Reproduce a candidate record

From a reviewed checkout:

```sh
git rev-parse HEAD
uv --version
uv sync --locked --python 3.12
uv run --locked python scripts/generate_capabilities.py --check
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked pytest -q -rs
uv build --all-packages --no-build-isolation
```

Follow [installation](installation.md) to run SDK-only and simulator wheel checks in
separate fresh environments outside the checkout. Record the exact commit, platform,
resolved versions, command logs, skips, artifact SHA-256 hashes and relevant CI URLs.
Do not describe a wheel install on a previously provisioned host as a brand-new OS
installation. Do not export real XML, credentials or restricted specifications into
logs or evidence. The [release checklist](release-checklist.md) records approval gates.


## Completed Docker/Linux amd64 reference — 2026-12-07

The user selected Docker/Linux amd64 as the intended reference. At
`e8bfc3e18db278431a4cde2ff8cd7693c2f3ac25`, both the
[push run](https://github.com/AnanthChristy/fednow-iso20022-validator/actions/runs/48010810425)
and [PR run](https://github.com/AnanthChristy/fednow-iso20022-validator/actions/runs/48010820152)
passed all Ubuntu and container jobs. Each container recorded **294 passed, 1 skipped**;
the skip is only the negative unsupported-platform check. All six mandatory memory,
watchdog, recovery and child-reaping tests actually passed, followed by independent
installed SDK/simulator checks. Both containers exited zero without an OOM kill.

Environment: Docker 29.4.2 / runc 1.5.3, Linux kernel 7.0.0-1020-azure, x86_64,
Debian bookworm slim, CPython 3.12.16 and 3.13.18. Enforced limits: cgroup v2 2 GiB,
zero swap, two CPUs, 128 PIDs; UID 10001, zero effective capabilities, seccomp and
no-new-privileges. Root filesystem read-only, external network disabled. Exact base
image digests, built image IDs, artifact hashes and per-environment records are in
[the evidence manifest](evidence/linux-container-2026-12-07.json).

The initial run found a harness error: native lxml libraries could not load from
Docker's non-executable `/tmp` mount. Fixed by keeping `/tmp` non-executable and
using a separate bounded `/runtime` mount for installed environments. No application
isolation limit was relaxed. See [the reproduction guide](container-verification.md).

This evidence-only follow-up is a later commit; [PR #3](https://github.com/AnanthChristy/fednow-iso20022-validator/pull/3)
records checks at its final head. PR #2 was already merged, so its discussion links
to this follow-up rather than claiming its merged source contains the new jobs.

No runtime choice remains open for the selected reference. Before release, the owner
still needs to confirm a working private security-report channel, support/release
ownership and approval of exact artifacts. Retain Actions evidence before its 30-day
expiry. Different deployment targets, sustained load/SLA claims and whole-container
OOM recovery are outside this verification's scope.
