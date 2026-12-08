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
- Run the supported workload and memory/watchdog tests in the **intended Linux container
  runtime** and record its image digest, architecture, kernel, Python and limits.
  GitHub's Ubuntu VM runner is not container-specific evidence. No such container
  verification has been obtained; the local Docker daemon was unavailable.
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
