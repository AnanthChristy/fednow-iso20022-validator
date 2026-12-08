# Initial threat model — Phase 0

Status: design baseline, not a completed security audit. The shipped CLI is a
local illustrative demo for synthetic inputs; it is not a hardened service.

## Assets and boundaries

Assets: payment/participant data, profile integrity, private keys in future
providers, session state, and host CPU/memory/files/network. Boundaries: untrusted
XML into SDK, administrator-approved profile into resolver, future authenticated
client into simulator, worker process into state owner, and signer into key provider.

## Threats and controls

| Threat | Phase 0 state | Required gate |
| --- | --- | --- |
| False conformance or settlement claims | Corrected README/CLI; demo-only capability | Capability claims tested against manifest at each release |
| Empty screening passes | Separate example requires each transaction's parties | Tests for missing/blank/wrong-namespace participants |
| Parser error disclosure | Fixed safe CLI messages; no native errors | Sentinel tests across SDK/server logs and responses |
| Hostile XML/entity expansion | Basic parser flags and DTD rejection only | Phase 1 bounded bytes/structure, encoding tests and isolated runner |
| Schema SSRF/traversal/tampering | Only fixed bundled demo schema | Trusted resolver and immutable content-addressed profiles |
| CPU/memory denial of service | No hard limits claimed for embedded demo | Isolated worker budgets, quotas, termination/recovery tests |
| Cross-session access, Origin/Host abuse | No server exists | Local auth, owner checks, Origin/Host denial before server release |
| Replay/races and lost outcomes | No simulator exists | Idempotency, generation barriers, transcript/race tests |
| Key extraction/wrapping | No signing or verification exists | Provider boundary and independent signature evidence |
| Dependency/artifact compromise | Lockfile and read-only CI permissions | Review dependency updates, notices and source/hash inventory |

No real account data should be used in demo fixtures. Future simulator payloads
have distinct bounded retention from sanitized logs. A compromised local host
is outside the bearer-token protection boundary. Consult ADR-004 for numeric
development defaults and platform-specific guarantees to be measured.

## Phase 1 update

The structural SDK now has streaming preflight limits, immutable snapshot values,
bundle-only schema resolution, structured errors, and a one-shot isolated runner.
See [Phase 1 evidence and boundaries](../phase-1.md). These do not convert the
demo profile into an official schema or provide server/session isolation. Linux
memory-cap evidence remains pending execution on Linux; native watchdog tests
are not a substitute.

## Phase 3 update — 2026-11-24

The separate simulator now implements local bearer authentication, session ownership,
Host/Origin rejection, bounded admission/replay, generation barriers, immutable query
snapshots and a two-slot disposable-child supervisor. XML/schema/builder execution
stays in children. Tests exercise ambiguous HTTP framing, credential/PII omission,
worker failure/recovery, retries, expiry and replay gaps. ADR-009 records the restricted
HTTP subset and resource accounting assumptions; the Phase 3 review records fixes.

Native macOS verification does not establish Linux memory isolation. Both SDK and
simulator RLIMIT_AS tests, the Ubuntu Python 3.12/3.13 matrix, and intended-container
runtime evidence remain explicit release gates. No hosted CI or container success is
claimed. The local Docker daemon was unavailable. No signing, remote deployment,
production persistence, live participant access or settlement behavior is implemented.

## Phase 4 evidence update — 2026-11-28

The Phase 3 Ubuntu matrix and both Linux cap tests have since passed for 855dee4.
This closes that commit's runner-based checks only. Final Phase 4 CI and intended
container-runtime evidence remain pending; see docs/verification.md. The new security
policy does not assume that private reporting is enabled or promise an unverified
mailbox/SLA. A working private reporting channel remains a release-owner gate.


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
