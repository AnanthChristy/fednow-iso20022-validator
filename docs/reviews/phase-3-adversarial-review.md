# Phase 3 adversarial review and verification

Completed review: 2026-11-24. Base commit: 18daa44. Scope: the new local simulator,
CQRS interfaces, process supervision, schema/profile pinning, scenario transitions,
HTTP/SSE authentication, quotas, expiry, retry/replay behavior and distribution isolation.
This is an implementation review, not independent certification or a production audit.

## Findings and fixes

### P2 — Failed receiver injection stranded an active run (fixed)

A worker failure during receiver scenario start left the run in `starting`, preventing
another run from starting. A failing regression reproduced this. Start failures now
transition to project `error`, record the command outcome and emit a safe error event.
They do not fabricate an ISO rejection. A subsequent scenario can start normally.

### P2 — Byte pressure prevented cancellation barriers (fixed)

Reset/delete were charged as queued XML work before cancellation, so a full reservation
could reject the operation intended to release that work. A failing test held a worker
under the per-session byte ceiling. Barriers now bypass work-byte and pending-command
admission checks, while retaining generation, authorization, idempotency and key limits.
Queued jobs receive explicit cancellation outcomes; running jobs keep their reservation
until the child finishes/reaps. Late results cannot mutate the new generation.

### P2 — Profile activation broke an earlier creation retry (fixed)

Creation compared the request against current profile configuration before looking up
its receipt. Installing a newer profile made an exact old creation retry fail. A failing
regression reproduced this. Exact creation retries now resolve first, while new session
configuration is checked atomically under the owner lock. Existing sessions retain their
immutable profile tuple. Installation compiles/builds both message types in children
before publication and is not exposed over HTTP.

### P2 — Expiry left receipts usable while a child was finishing (fixed)

Expiry cancelled a running session but retained its state until child cleanup. Receipt
lookup could still return an old receipt during that interval. A failing regression
reproduced this. Expired state now has a distinct flag: mutation retries immediately
return 404, and creation cannot reuse its old receipt. Delete tombstones intentionally
remain retryable until expiry; expiry invalidates them too.

### Additional review hardening

- Queries initially could access a mutable owner transaction. They now accept only a
  SnapshotReader interface returning frozen domain snapshots. Serialization occurs
  outside the owner lock. Revisions, admitted sequence and completed/cancelled sequence
  are distinct; tests verify snapshot immutability and that reads do not extend expiry.
- Empty SSE streams now pin boot/session/generation even before the first event, so
  reset closes them instead of silently attaching them to the next generation. Tests
  cover stream quotas, replay gaps, reconnect and a deliberately paused consumer.
- Child responses include an exact workload digest covering XML, profiles and metadata.
  The supervisor rejects mismatched replies; a forged-result regression verifies this.
  Cancellation retains a process slot until reaping, preventing overcommit by cancelled
  awaits. Crash, timeout, malformed XML and subsequent recovery are tested.
- Accounting includes pinned schemas and serialized-work copy headroom, plus bounded
  metadata and output reservations. Session creation checks global retained capacity.
  Existing v3 quotas are ceilings, not promises to admit every sub-limit request.
- The restricted HTTP adapter rejects ambiguous framing, duplicate headers/JSON keys,
  compression, Origin, invalid Host and query-token attempts. Eight connections and
  read/write timeouts bound transport work. Errors omit credentials, XML and exceptions.
- CI installs SDK-only wheels separately from the simulator. The SDK has no simulator
  runtime dependency; the original schema package and SDK source are unchanged.
- The remaining Ruff E501 issue in the installed simulator check was corrected.

## Scenario and source evidence

Independent transcripts were written before the engine. They cover sender acceptance,
rejection, delay/loss and equal-time deadline handling; receiver outcomes are driven by
actual correlated external responses. Tests also cover wrong correlation, duplicate
protocol IDs versus transport retries, missing/late responses, reset during work,
concurrent exact retries, quotas, expiry, restart loss and payload-free control evidence.

Standalone sender and receiver programs construct their own XML and use HTTP/SSE;
they import neither the SDK nor simulator. Installed-wheel verification launches the
actual console command and drives both receiver outcomes through those programs.

The two supported status values were checked against the official ISO August 2026
external-code-set archive on 2026-11-21. Exact URL, archive/member hashes and the narrow
project mapping are packaged in simulator data/status-source.json. The complete code
list is not redistributed. ACCP/RJCT exercise outcomes do not assert FedNow finality,
settlement, complete ISO business-rule validation or screening.

## Local verification

Target: native macOS, CPython 3.12.3. Final acceptance commands are:

```sh
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked pytest -q -rs
uv build --all-packages --no-build-isolation
```

Final local evidence: 288 passing tests, two explicitly Linux-only skips;
lint and formatting pass; all three source distributions and wheels build; separate
fresh SDK-only and simulator wheel environments pass their installed checks outside
the checkout. The simulator check includes private credentials, real launcher,
external sender/receiver, SSE and graceful shutdown. No hosted CI run is claimed.
An initial sandbox-denied loopback attempt was rerun successfully with
local networking permitted; tests are not weakened or skipped to hide that restriction.

## Checks still pending on Linux — release gate

These have **not** been verified by the macOS run:

1. `tests/test_phase1.py::test_linux_memory_cap_kills_excess_allocation_and_recovers`
   — SDK child allocation failure under RLIMIT_AS and successful subsequent validation.
2. `tests/test_phase3.py::test_simulator_linux_memory_cap_and_recovery`
   — simulator child allocation failure under the 512 MiB cap and worker recovery.
3. The complete Ubuntu Python 3.12/3.13 CI matrix, including the installed simulator
   launcher without `--development-no-memory-cap`. Native Python 3.13 was not run.
4. Evidence in the intended supported Linux container runtime before claiming the
   plan's hard-isolation acceptance in that runtime. An Ubuntu runner alone must not
   be described as container-specific evidence.

The workflow runs both cap tests on Linux (their platform skips no longer apply),
then builds and checks SDK-only and simulator wheels in separate environments. The
installed simulator check enables the Linux cap by default. The targeted cap command is:

```sh
uv run --locked pytest -q \
  tests/test_phase1.py::test_linux_memory_cap_kills_excess_allocation_and_recovers \
  tests/test_phase3.py::test_simulator_linux_memory_cap_and_recovery
```

A Docker CLI was present locally, but its daemon socket was absent and no usable
Docker application could be launched. No container evidence was obtained. Keep the
Linux gate pending until successful Linux logs and exact runtime versions are recorded.

## Remaining supported boundaries

No known unresolved defect from this review blocks local development. This does not
close the Linux release gates above. The simulator remains local, single-owner,
in-memory and synthetic-only. Its HTTP subset is not a general internet server.
There is no persistent event store, compiled-schema cache, signing, network connector,
profile-upload route, hosted tenancy or official FedNow timer/settlement behavior.
Administrator-controlled profile sources, the host and installed code remain trusted.
Phase 4 publication/deployment is not started or authorized by passing these checks.
