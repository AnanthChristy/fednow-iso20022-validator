# Phase 3: Local asynchronous generic simulator

The simulator supports sender and receiver exercises over authenticated local HTTP,
SSE and polling. It does not send payments or implement FedLine/FedNow protocols.
Only synthetic data should be used. Review ADR-009 for the supported deployment,
protocol subset, quotas, retention and process boundaries.

## Install and run

```sh
uv sync --locked
uv run fednow-simulator init --credentials /private/tmp/fednow-credentials.json
# Linux: memory ceiling is enabled by default.
uv run fednow-simulator serve --credentials /private/tmp/fednow-credentials.json
# Native macOS development requires this explicit weaker-isolation mode:
uv run fednow-simulator serve --credentials /private/tmp/fednow-credentials.json --development-no-memory-cap
```

Keep the generated file private. Tokens are never printed; clients read the file.
Only 127.0.0.1 is supported, default port 8765. `--port 0` selects an available port.
There is one owner process; `--workers 2` and WEB_CONCURRENCY other than 1 fail.
Neither these commands nor the examples contact banking systems.

Independent clients construct their own XML and drive actual network workflows:

```sh
python examples/simulator/sender.py --credentials /private/tmp/fednow-credentials.json --stream
python examples/simulator/receiver.py --credentials /private/tmp/fednow-credentials.json --decision ACCP
python examples/simulator/receiver.py --credentials /private/tmp/fednow-credentials.json --decision RJCT --stream
```

These clients import neither the SDK nor simulator. Each invocation creates a new
session; the default is four per principal. Sessions expire after 15 idle minutes
or 60 absolute minutes. Restarting the process loses all sessions and receipts.

## JSON API

All non-health requests require `Authorization: Bearer TOKEN`. Use uncompressed
JSON with Content-Length. Mutation keys are 1–64 ASCII letters/digits/underscore,
period or hyphen. Every mutation except creation includes integer `generation` and
`key`. Commands return 202 only after bounded in-memory admission; completion is
separate and appears in evidence. A receipt does not promise restart durability.

| Method/path | Body or result |
| --- | --- |
| GET /health | Minimal liveness; no authentication or configuration |
| GET /v1/capabilities | Exact family/policy digests, scenarios, roles and exclusions |
| POST /v1/sessions | key, role, application, peer, seed, initial_time, profile_digest, policy_digest |
| GET /v1/sessions/{id} | Generation, virtual time, active run, pending count and committed revision |
| POST /v1/sessions/{id}/runs | generation, key, scenario; receipt contains run ID |
| POST /v1/sessions/{id}/messages | generation, key, run, xml_base64 |
| POST /v1/sessions/{id}/clock/advance | generation, key, seconds (integer 0–86400) |
| POST /v1/sessions/{id}/reset | generation, key; increments generation, preserves prior receipts |
| DELETE /v1/sessions/{id} | generation, key; cancels work and leaves receipt tombstone until expiry |
| GET /v1/sessions/{id}/event-history?cursor=... | Participant replay; reads never acknowledge events |
| GET /v1/sessions/{id}/events | SSE; use Authorization and Last-Event-ID or cursor query |
| GET /v1/sessions/{id}/runs/{run}/outcome | Owner-only simulator truth, separate from participant observation |
| GET /v1/sessions/{id}/evidence | Bounded receipts and command outcomes; no raw XML export |

Create roles are sender_under_test or receiver_under_test. Application and peer are
distinct ASCII exercise labels up to 32 characters. Seed is an unsigned 32-bit integer.
Initial time must be explicit, timezone-aware UTC-compatible ISO datetime in 2000–2100.
Creation pins current capabilities; later administrator profile installation affects
only new sessions. Exact creation retries still return the original receipt.

Sender scenarios: accepted, rejected, delayed, lost, deadline. Receiver scenario:
receiver. Receiver start injects a synthetic transfer after child validation; the
external application must respond with correlated pacs.002 and ACCP or RJCT. Missing
responses time out only when virtual time is advanced. Wrong correlation does not
mutate the transfer; duplicates and late responses have explicit command outcomes.
The status is at transaction level, not a group-status substitute.

Same key and identical bytes/metadata returns the original receipt, including after
reset. Changed content is 409. New keys with repeated protocol IDs reach the run's
duplicate logic. Key quotas never evict receipts. Clock advance is 409 while work
is pending. Poll evidence until pending outcomes resolve before advancing time.

Cursors encode boot/session/generation/sequence. Wrong session is 400 after ownership
checking, old generation 409, evicted history 410 replay_gap. Cross-principal session
access returns 404. SSE emits a closed notice for a gap, reset or expired/deleted
session; slow writers are disconnected. Delivery is not exactly once. Reads cannot
extend expiry. In-flight snapshots may contain already-captured events; clients must
check event generation and deduplicate by ID.

## Validation and limitations

The simulator adds its documented message subset and correlation rules to generic
XSD checks. It does not implement all ISO business rules, currencies, signatures,
screening, balance accounting, official rail timers or current FedNow requirements.
Project accepted/rejected/unknown outcomes are not settlement evidence. A validation
or worker failure is a project error, never a fabricated rail rejection.

Each XML job runs in a fresh child with a five-second watchdog and at most two children
at once. Linux requests a 512 MiB memory cap; native development does not. Profiles
compile inside that same budget; no compiled cache exists. Reservations count copies
and may reject below the 1 MiB XML maximum. Defaults and transport bounds are in ADR-009.

Build all three wheels with `uv build --all-packages --no-build-isolation`. SDK-only
installation remains independent. CI checks SDK and simulator in separate clean
wheel environments, including the real launcher and independent external clients.
See the Phase 3 review for locally executed evidence and remaining Linux CI gates.

## Verification status — 2026-11-24

See [the completed Phase 3 review](reviews/phase-3-adversarial-review.md), especially
**Checks still pending on Linux**. Native development tests and installed wheels do
not establish the SDK/simulator 512 MiB Linux cap, Python 3.13 compatibility, or the
plan's intended-container hard-isolation acceptance. Those gates require Linux logs.
No push, publication or deployment is implied by the local implementation commit.

### Later evidence update — 2026-11-28

Ubuntu CI for Phase 3 commit 855dee4 has since passed on Python 3.12.16 and 3.13.18,
including both memory-cap tests and the installed simulator. The earlier pending
statement above is historical. Final Phase 4 checks and intended Linux-container
verification are still pending; [the current evidence record](verification.md)
separates these scopes rather than treating a runner VM as container evidence.


### Phase 4 Linux CI follow-up — 2026-12-07

The earlier pending Phase 4 Ubuntu status is now superseded for a86362e: Python
3.12.16 and 3.13.18 each passed 294 tests with one intentional unsupported-platform
skip. Both Linux memory-cap tests, builds, SDK quickstart and installed environments
passed. No CI failure required a code fix. See docs/verification.md (repository root)
for the exact run URLs and platform scope, and PR #2 for final-head checks after this
evidence update. Intended Linux-container verification remains pending; Ubuntu runner
VM evidence does not establish container-specific isolation. The private security
reporting-channel release-owner gate is also unchanged.


### Container verification follow-up — 2026-12-07

The earlier pending container status is superseded for the user-selected Docker/Linux
amd64 reference at e8bfc3e. Python 3.12/3.13 each passed 294 tests with one intentional
unsupported-platform skip, including mandatory memory/watchdog/recovery tests and
fresh installed-wheel exercises. The initial noexec temporary-mount harness issue
was fixed without relaxing application isolation limits. Exact evidence and scope
are recorded in docs/verification.md and docs/container-verification.md at repository
root. PR #3 contains the follow-up because PR #2 was already merged. Different runtime
configurations and release-owner private reporting/support decisions remain separate.
