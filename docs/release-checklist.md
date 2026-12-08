# Baseline release checklist

Status: **unreleased local candidates; publication not authorized**. Complete a record
per track and final commit. This checklist documents gates; checking boxes is not a
command to tag, merge, publish packages, change repository settings or deploy a service.

| Track | Artifacts | Independent of |
| --- | --- | --- |
| A: SDK | fednow-iso20022 plus exact pinned fednow-iso20022-schemas | Simulator, signatures, standalone HTTP wrapper, FedNow connector |
| B: local simulator | Track A plus fednow-simulator | Signature verification, standalone validation HTTP service, FedNow connector |

## Candidate record

- [ ] Record track, audience, exact commit SHA, package versions and release owner.
- [ ] Record supported platforms and claims. Native development and Linux hard-isolation
      claims have different evidence requirements; do not imply unsupported equivalence.
- [ ] Verify clean working tree and review the full diff, including generated capability
      documentation and all exclusions. Review open findings and security reports.
- [ ] Run generated-document checks, lint, formatting and full tests at the candidate SHA.
      Record all skips by name/reason; do not use passing counts to conceal missing gates.
- [ ] Run final-candidate Ubuntu Python 3.12/3.13 CI. Phase 4 CI passed
      at a86362e; require matching successful checks at the final PR/release head and
      record its SHA and run URLs. See PR #2 for the final evidence update checks.
- [ ] Before any intended-container hard-isolation claim, obtain and record the Linux
      container-runtime evidence in [verification](verification.md). The selected Docker/Linux
      amd64 reference passed at e8bfc3e; retain evidence and rerun at the release SHA.
      Other deployment configurations require separate verification.

## Track A evidence

- [ ] Build SDK and schema wheels/sdists from the same reviewed source checkout.
- [ ] Install only these two wheels with the recorded runtime dependency resolution in a
      fresh environment outside the source tree. Confirm simulator/server/database imports
      are absent. Run generic CLI, isolated validation, SDK quickstart and installed checks.
- [ ] Verify golden/negative/builder tests, immutable snapshot activation/tampering and
      scoped errors. Record exact profile/schema/input-policy identities.
- [ ] For Linux-cap claims, both the appropriate Linux cap test and its recovery behavior
      must pass on the supported runtime. For a deliberately native-only development scope,
      keep the missing cap guarantee explicit; do not wait for optional simulator features.

## Additional Track B evidence

- [ ] Install simulator wheels in a separate fresh environment. Run the actual launcher
      and independent sender/receiver clients over HTTP and SSE for both receiver outcomes.
- [ ] Verify authentication/ownership, Host/Origin, restricted framing, quotas, replay gaps,
      real/virtual clock separation, retries, generation cancellation, expiry and shutdown.
- [ ] Confirm one owner process, two bounded child slots, no public bind/profile upload,
      no persistence or automatic real-network connector. Record native opt-outs explicitly.
- [ ] Keep simulator-only truth/evidence out of participant-event semantics. Verify that
      actual external receiver responses drive outcomes and failures are project errors.

## Packaging, notices and reporting

- [ ] Generate SHA-256 hashes for each candidate wheel and sdist; store a release manifest
      beside the verification logs. Resolve dependencies in a clean environment and record
      the exact versions; wheel metadata bounds alone do not reproduce an installation.
- [ ] Keep schema package versions separate from SDK/simulator versions. Never replace
      bytes behind an already published version. Review source, hashes, permissions,
      contract compatibility and migration tests before changing a schema pin.
- [ ] Inspect distributions for original-code MIT license and required third-party terms,
      unchanged XSDs, provenance manifest and full SWIFT license. Confirm no credentials,
      real customer data, restricted specifications or unintended build outputs are included.
- [ ] Confirm the notices apply to the intended distribution model. Recorded engineering
      licensing evidence is not a blanket approval of every downstream use.
- [ ] Verify a working private security-report channel and responsible maintainer before
      public release. No mailbox, response SLA or enabled GitHub private-report feature
      is assumed by [SECURITY.md](../SECURITY.md); channel verification remains an owner gate.
- [ ] Finalize [CHANGELOG.md](../CHANGELOG.md), support scope, migration notes and known limits.
- [ ] Obtain explicit maintainer approval for the exact artifacts and publication action.
      Package publication, deployment, Git tags and merging are separate decisions.

## Upgrade and rollback

Pin the prior SDK/schema/simulator wheels, configuration, hashes and tests. Trial an
upgrade with synthetic fixtures before changing application dependencies. Existing
loaded snapshots remain pinned; new loads require the reviewed new digests. A bank's
own durable state needs its own migration/rollback plan; this repository supplies none.
A simulator restart loses sessions, events and receipts, so rolling back its package
cannot restore an old exercise. Retain prior artifacts instead of overwriting a release.
