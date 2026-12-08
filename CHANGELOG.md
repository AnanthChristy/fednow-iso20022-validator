# Changelog

## Unreleased — Phase 4 candidate (2026-11-28)

- Add separate SDK/simulator installation paths, runnable SDK quickstart, bank engineering
  onboarding, API reference, security reporting policy and a gated release checklist.
- Generate capability documentation from the manifest and check runtime agreement,
  exclusions, local documentation links and installed quickstart execution in CI.
- Record successful Phase 3 Ubuntu CI at 855dee4, while retaining final Phase 4 Linux
  and intended-container evidence as pending. This is not a package release.

## Unreleased — Phase 0–3 baseline (855dee4)

- Replace misleading integration claims with scoped generic ISO validation outcomes.
- Add modular contracts, bounded parsing, private schema resolution and isolated workers.
- Add separate unchanged ISO schema distribution 1.0.0, provenance/licensing evidence,
  generic profiles, deterministic builders and immutable administrator-owned snapshots.
- Add separate local simulator candidate 0.1.0 with authenticated HTTP/SSE, lightweight
  CQRS, bounded workers, virtual clocks, idempotency, replay and independent clients.
- Fix adversarial-review findings through Phase 3; record platform evidence and limits.

Compatibility notes: legacy src/validator.py and src/compliance.py imports were retired.
The documented main.py demo invocation remains; it validates only the illustrative
schema. New integrations should use the package APIs and explicit generic profiles.
The SDK candidate is 0.1.0; these version numbers do not imply publication or stable
production compatibility. No signing, screening, standalone validation HTTP service,
FedNow connectivity, persistence or settlement capability has been released.
