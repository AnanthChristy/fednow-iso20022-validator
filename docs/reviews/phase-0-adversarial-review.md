# Phase 0 adversarial review and fixes

Date: November 17, 2026. Reviewed the local staged Phase 0 implementation on
`codex/phase-0-foundation`, based on `b4fe6b0`. Scope: implementation, tests,
package resources, CLI, mock example, CI, and consistency with v3 Phase 0.

## Findings and resolution

### P2 — XML parser interpreted local-file arguments as URLs (fixed)

`validate_demo()` passed a string directly to `etree.parse`, which accepted a
`file://` URI. Reproduced with the existing sample: the URI returned True despite
the documented local-path interface. This is a contract failure; the reproduction
does not establish an HTTP/network exploit.

Both demo entry points now check for a regular local file and open a binary stream
themselves before parsing. Regression tests reject file URIs and directory inputs.
This is not a race-proof filesystem sandbox or the Phase 1 bounded parser.

### P2 — Nested or ambiguous participant content could pass mock screening (fixed)

Reproduced `Clean <Alias>KNOWN_HACKER_GROUP</Alias>` within a participant name
returning `clear`: the original XPath inspected only direct text nodes. Duplicate
party elements and arbitrary wrapper documents were also not rejected explicitly.

The example now requires the expected demo transaction path, exactly one debtor
and creditor per transaction, and exactly one nonblank, child-free name per party.
Nested elements, comments splitting names, duplicate names/parties, incomplete
later transactions, and unrelated wrappers return incomplete. No real screening
or legal/compliance capability is claimed.

### P2 — Installed-wheel test bypassed the advertised console launcher (fixed)

The check invoked the Python function directly, so a missing/broken console-script
entry point could pass CI. It now runs the actual environment's `fednow-demo`
launcher and verifies the imported package lives inside that environment rather
than an editable/source checkout. Package metadata and module version must agree.

### P2 — CI wheel installation ignored the runtime lock resolution (fixed)

CI installed the wheel with unconstrained dependency resolution within its declared
range. It could test a different lxml release from the source-test environment.
CI now exports locked runtime requirements and uses them during wheel installation.
The same procedure was exercised locally offline. Added a job timeout to bound CI
failures. The exported pins improve consistency; this does not claim a fully
hermetic or hash-enforced build for every installation route.

## Validation evidence

- Reproduced the URI and nested-name defects before fixes.
- 24 tests passed on Python 3.12.3, including 11 additional regression cases.
- Ruff lint and formatting passed.
- Source distribution and wheel rebuilt successfully.
- Fresh wheel environment installed offline using locked lxml 6.1.3.
- Actual console launcher, bundled schema, package location, and absence of
  server/database dependencies passed from outside the checkout.
- Git diff whitespace checks passed.

GitHub-hosted Linux/Python 3.13 CI has not run. No new remote access, push,
publication, or deployment occurred in this review.

## Remaining boundaries

No unresolved blocker was identified for the limited Phase 0 demo scope in this
review. This is not a production security assessment. Embedded resource limits,
encoding-aware bounded parsing, trusted profile resolution, structured validation
results and worker isolation remain Phase 1 work. The current local-file check is
not intended to defend against a hostile process changing filesystem paths.

Official generic/FedNow artifacts, use/distribution evidence and exact protocol
rules remain unverified. The simulator and signature features are not implemented.
Review source and dependency updates again before enabling any such claims.

Changes remain local and staged. Phase 1 was not started.
