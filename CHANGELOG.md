# Changelog

## First release candidate — RC1 (2026-12-10, unpublished)

Candidate bundle: `fednow-iso20022` **0.1.0**, `fednow-iso20022-schemas` **1.0.0**,
and `fednow-simulator` **0.1.0**. RC1 labels this review bundle; package versions do
not contain a prerelease suffix. Nothing has been published or tagged. Publication
requires separate approval of the exact files and destination.

### SDK 0.1.0

- Add immutable validation contracts and scoped `valid_for_scope` results with explicit
  exclusions, bounded XML parsing, private schema resolution and controlled errors.
- Add a one-shot process runner with watchdog, cleanup/recovery and Linux address-space
  limits. Embedded validation retains weaker resource guarantees.
- Add generic pacs.008.001.08/pacs.002.001.10 profiles, deterministic builders,
  immutable snapshots and administrator-controlled atomic activation.
- Provide JSON CLI commands, SDK-only installation guidance and a runnable quickstart.

### Schemas 1.0.0

- Package unchanged official generic pacs.008.001.08 and pacs.002.001.10 XSDs in a
  separately versioned distribution, with exact hashes, provenance and the full
  SWIFTStandards license. The SDK pins this exact schema package version.
- Include original reader-code MIT terms separately from the third-party schema terms.
  Message versions, package version and profile digest are distinct identifiers.

### Simulator 0.1.0

- Add an authenticated, loopback-only local simulator with lightweight CQRS, immutable
  query snapshots, bounded workers, virtual clocks, replay, idempotency and generation
  cancellation barriers.
- Exercise sender and receiver flows through independent HTTP/SSE clients, including
  real synthetic receiver responses, expiry, quotas, shutdown and recovery.
- Include the original-code MIT license and package-specific usage/limitation guidance.

### Verification and guidance

- Complete bank-engineering onboarding guidance, API reference, generated capability
  documentation, security policy, adversarial reviews and a release checklist.
- Verify Ubuntu Python 3.12/3.13 and the selected Docker/Linux amd64 reference with
  effective memory/CPU/PID limits, non-root identity, read-only root, loopback-only
  networking, dropped capabilities, seccomp and no-new-privileges.
- Separate container output from host evidence, reject missing/skipped required
  isolation checks and test watchdog recovery with the Linux memory cap enabled.
- Final candidate results, exact source commit and artifact hashes are recorded in
  the RC1 bundle; earlier CI evidence applies only to its recorded commit.

### Compatibility and known limits

Legacy `src/validator.py` and `src/compliance.py` imports are retired. `main.py` remains
an illustrative demo, not an official-schema integration API. New consumers should
use package APIs with explicit profiles; retain pinned snapshots during upgrades.
The simulator is single-owner, in-memory and synthetic-only; restart loses sessions,
events and receipts. No stable production support lifetime or response SLA is promised.

This release does not provide FedNow connectivity/certification, payment settlement,
signature verification, screening, production persistence, external-code-list or FedNow
usage-rule conformance. Generic XSD success is not bank onboarding approval or a ledger
posting decision. Windows, other container configurations, sustained-load SLAs and
whole-container OOM recovery are unverified. No claims extend beyond the recorded
reference environments and scoped checks.
