# Phase 4 adversarial review

2026-11-28. Scope: documentation against current implementation, bank onboarding
boundaries, release gates, capability generation, fresh installed quickstarts and
packaging notices. Runtime SDK, schema assets and simulator protocol are unchanged.
The base for this work is 855dee4. This is a documentation/release-readiness review,
not FedNow certification or approval to publish packages.

## Findings and fixes

### P2 — Installation paths could obscure SDK isolation

The developer workspace installs the simulator for tests, while a broad wheel glob
also installs it. Neither is evidence of an SDK-only consumer environment. The guide
now builds once and installs explicit SDK/schema wheels into one fresh environment,
with a separate simulator environment. A runnable SDK example is executed in the
SDK-only wheel environment and CI, while existing independent clients test Track B.
No package-index release is assumed. No simulator/signature dependency is added to SDK.

### P2 — Capability and Linux status could become misleading

The static manifest still called the parser/contracts demo-only and described all
Linux checks as pending. The Phase 3 branch now has verified Ubuntu CI, but that does
not validate a later commit or the intended container runtime. Updated scope text,
a generated capability table, runtime agreement tests and a commit-scoped evidence
record resolve this. CI rejects stale generated output. Planned capabilities cannot
be enabled in the generator. Final Phase 4 Linux and intended-container gates stay open.

### P2 — Simulator wheel lacked the original-code license file

Artifact inspection found the simulator wheel had an MIT metadata label but no
license text. The original MIT LICENSE is now included in its package source, and
its installed-wheel check verifies the notice. The SDK already included that notice;
the schema wheel contains its full SWIFT PDF under its original filename. Official
schema bytes, provenance manifest and schema package release are unchanged.

### P2 — Reporting and release language needed explicit ownership boundaries

There was no security policy, and claiming an available private reporting channel
would have been unsupported. SECURITY.md now provides a conditional private-report
path with a metadata-only contact-request fallback, no invented mailbox/SLA, and a
release-owner gate to verify a working private channel. The release checklist separates
Track A/B artifacts, candidate evidence, platform claims, notices and explicit publication
approval. Native passes, checklist completion and Git commits do not authorize deployment.

### P2 — Onboarding could confuse local validation with bank readiness

The guide now keeps institution-owned state, authorization, business rules, durable
workflow/outbox design, ledger decisions and reconciliation separate from scoped XML
results and ephemeral simulator receipts. It links current official starting resources
without claiming to reproduce their specifications or enroll/certify a bank. It makes
unknown outcomes, receipt lifetime, query/control separation, synthetic-only examples
and non-authoritative timers explicit. Current FedNow version requirements are not inferred.

## Verification plan and scope

Checks include local-link/anchor resolution, generated-document freshness and rejection
of enabled planned features, capability agreement with actual profile/role/scenario/policy
values, and execution of the guarded SDK quickstart. Full lint/format/test/build and fresh
SDK-only/simulator installed checks are run. Official onboarding source links were checked
on 2026-11-28; the guides defer authoritative rail requirements to the official sources.

The Phase 3 Ubuntu log at Actions run 46184149095 records 289 passed / 1 intentional
unsupported-platform skip in each job on Python 3.12.16 and 3.13.18. Both cap tests apply
and passed there. This is baseline evidence, not a claim that Phase 4 ran remotely.
Final local results are recorded below. The exact Linux follow-ups and
commands remain in docs/verification.md and the unchecked release checklist.

## Final local results — 2026-11-28

- Full suite: **293 passed, 2 skipped** on macOS arm64 / CPython 3.12.3.
  The two skips are the SDK and simulator Linux memory-cap tests named in
  [verification](../verification.md); no native hard memory guarantee is claimed.
- Ruff lint and formatting, generated-capability freshness and repository diff
  whitespace checks passed.
- All three wheels and source distributions built successfully. Artifact inspection
  confirmed the simulator MIT license, both schema XSDs and full SWIFT PDF, and no
  credential files or Python bytecode in the wheels.
- Fresh SDK-only environment outside the checkout passed installed CLI, isolated
  validation, schema resource/license, builder, pinned snapshot and dependency
  isolation checks. The standalone quickstart returned `valid_for_scope`.
- A separate fresh simulator environment passed license verification, private
  credential handling, actual launcher, independent sender/receiver clients, SSE
  and graceful shutdown checks.

All five findings above are addressed. No additional blocking issue was identified
in this review. Final Phase 4 Linux CI, intended-container evidence and release-owner
private reporting-channel verification remain open gates, not inferred passes.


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
