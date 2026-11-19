# Phase 1 adversarial review and fixes

November 18, 2026. Reviewed local Phase 1 code, module boundaries, contracts,
parsers/resolver, process isolation, tests, CLI and packaging. This is an implementation
review, not certification or a production security audit. Phase 2 was not started.

## Findings

### P1 — Startup could block outside effective watchdog enforcement (fixed)

The multiprocessing spawn bootstrap synchronously transferred XML and schema
arguments through a pipe. If the child was slow to import its main module, a large
input blocked `child.start()` before the parent could enforce the remaining budget.
A standalone reproduction used an 800,000-byte body and a delayed child import:
a 0.1-second budget returned after approximately 2.17 seconds.

Workload bytes now reside in a bounded shared-memory input buffer; only small
bootstrap references are passed to spawn. A regression deliberately delays child
initialization for three seconds and verifies timely WORKER_TIMEOUT and cleanup.
The worker budget begins after bounded parent preparation. It covers child startup,
compilation and validation; it is not an end-to-end scheduling SLA.

### P2 — Concrete parser/schema adapters were coupled through a private class (fixed)

The schema validator imported `_Document` from the concrete parser and required
that exact implementation. The existing fake-parser/fake-schema test did not show
that replacing only one adapter worked.

The port now uses frozen `ParsedMessage` bytes from the domain module. Both adapters
can use shared private XML-security primitives without importing each other. The
schema adapter rechecks bytes and builds its own private tree. New tests replace
only the parser while retaining the real schema adapter, reject DTD-bearing DTOs,
and prohibit direct adapter-to-adapter imports. This costs another bounded parse;
no performance improvement is claimed.

### P2 — Error results misidentified the effective policy (fixed)

A context with `policy_digest="invented-policy"` correctly failed, but the result's
policy digest repeated the invented value rather than the configured Limits digest.
That made provenance ambiguous.

Result construction now requires the effective policy digest explicitly. The
submitted value remains in `result.context`, while `result.policy_digest` identifies
the actual configured policy. Tests cover embedded and isolated paths with a
nondefault policy.

### P2 — Worker output was not bound to the submitted request (fixed)

A typed, aggregation-consistent worker response could carry the wrong profile,
context or scope and still be accepted. Reproduced with an injected faulty worker.

Parent validation now reconstructs expected result metadata from the submitted
request and requires equality, including policy, profile, scope, version, exclusions,
context and warnings. Mismatched worker output returns WORKER_FAILED. This guards
against bugs; the worker is trusted application code, not a malicious-code sandbox.

### P2 — Parent execution preparation lacked its own transfer/error boundary (fixed)

Configurable message limits could permit a workload larger than the fixed intended
execution-transfer envelope. Parent allocation failures could also escape as native
errors. This was distinct from the child's input and memory limits.

Added an 8 MiB transfer envelope with a pre-serialization size check and metadata
headroom. Over-budget transfers return EXECUTION_LIMIT. Parent resource failures
return a safe WORKER_FAILED result. Regression tests prove oversized input is not
serialized and injected allocation exceptions do not disclose host details.

The internal workload codec only decodes bytes produced by this process from
trusted configuration and immutable message values. It is not an upload format,
network API, or permission to deserialize externally supplied pickle data.

## Verification

- 199 tests passed on macOS / Python 3.12.3; eight review regression tests added.
- One Linux address-space-cap test skipped because this host is macOS.
- Ruff lint/format, source/wheel builds, and Git whitespace checks passed.
- Fresh wheel installation with locked runtime dependencies passed installed CLI,
  structured isolated CLI, bundled resource, package-location and dependency checks.
- Startup delay, child crash, timeout cleanup, subsequent-call recovery, output
  bounds, schema resolution restrictions and module dependency tests are covered.

GitHub-hosted CI, Python 3.13 and Linux address-space enforcement have not been
verified in this local run. The Linux test remains a release evidence gate.

## Remaining limits

No unresolved blocker was identified for this limited structural-demo foundation.
That is not a claim of exhaustive security. The embedded API has no hard CPU/memory
ceiling. The runner has no global concurrency quota and is not an OS sandbox; callers
must bound concurrency. Its Linux cap starts after interpreter bootstrap and before
workload decoding. Kernel/process scheduling and bounded parent preparation are not
covered by a hard end-to-end SLA.

Official generic/FedNow profiles, signatures, simulator CQRS handlers, HTTP service,
atomic profile registry activation and production connectivity remain unimplemented
or unverified. The sole bundled profile is still explicitly illustrative.

Code and documentation are staged locally on `codex/phase-0-foundation`; nothing
was committed, pushed, published or deployed.
