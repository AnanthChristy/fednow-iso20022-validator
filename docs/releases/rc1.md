# First release candidate: RC1

Prepared 2026-12-10. **Unpublished review bundle, not a package prerelease or release.**
The user chose to retain the planned versions:

| Distribution | Version | Files |
| --- | --- | --- |
| fednow-iso20022 | 0.1.0 | wheel and sdist |
| fednow-iso20022-schemas | 1.0.0 | wheel and sdist |
| fednow-simulator | 0.1.0 | wheel and sdist |

These are normal package version strings. Do not upload them expecting a registry to
mark them as prereleases. RC1 is the bundle label only. Approved files should never be
overwritten behind a published version; a changed candidate needs new hashes/review.

## Contents and provenance

The candidate includes all three modules, finalized [release notes](../../CHANGELOG.md),
installation guidance and existing limitations. The schema distribution now includes
its original reader-code MIT notice and declares both MIT and the SWIFT license in
metadata. Official XSD bytes, manifest, license PDF, schema release identity and pinned
profile behavior are unchanged. The simulator now includes a package description.
These packaging changes do not add runtime capabilities.

`uv build --all-packages --no-build-isolation` builds each wheel from its source
distribution. `scripts/check_release_artifacts.py` checks the six-file set, package
names/versions/dependencies, license expressions/notices, long descriptions, archive
paths and exact schema/provenance/license hashes. Registry metadata is additionally
checked with `twine==7.0.0 check --strict`; Twine 6.2.0 cannot read the generated
Core Metadata 2.5 and must not be used for this candidate.

CI tests Ubuntu and restricted Docker/Linux amd64 on Python 3.12/3.13, including
fresh SDK-only and simulator environments, the standalone quickstart, capped
watchdog/recovery checks and independent HTTP/SSE clients. Container artifacts retain
the exact tested distributions under `container/dist`. The Python 3.12 push-run
container is selected as the canonical six-file RC1 bundle; use its hashes rather
than mixing files from different builds. The Python 3.13 job is separate supporting
evidence, not a second source of candidate files.

The delivered bundle's `manifest.json`, `SHA256SUMS`, verification logs and retained
CI evidence identify its exact source SHA, run, image digests, kernel, platform,
resolved dependencies and file hashes. A bundle archive digest is stored beside the
archive. Do not imply byte-for-byte reproducibility from source alone. Artifacts have
been retained locally because Actions evidence expires after 30 days. Test/metadata
passes establish scoped engineering evidence, not registry ownership or legal approval.

## Decisions needed before publication

1. Confirm destination: GitHub release assets, PyPI, or both; decide whether to stage
   a TestPyPI upload first. Confirm registry project ownership/name availability and
   publishing identity or trusted-publisher configuration. No registry access is assumed.
2. Name the release owner and security/support maintainer. Verify a functioning private
   vulnerability-reporting channel and update SECURITY.md with the confirmed route.
   No response SLA or production support is currently promised.
3. Approve the intended distribution model and applicable third-party notices. Original
   code is MIT; the ISO schema assets keep their SWIFT terms. The repository contains
   engineering provenance, not blanket downstream legal approval.
4. Approve the exact six artifacts, their manifest, release/tag name and final release
   notes. The preparation branch must be reviewed/merged (or its exact commit explicitly
   selected) before publishing. If source or artifacts change, rerun the candidate gates.

Technical preparation does not authorize uploads, release/tag creation or deployment.
The first release is generic ISO tooling and a synthetic local simulator, not a FedNow
connector, certification product or production payment service. Other platforms,
container policies, sustained bank-load SLAs and whole-container OOM recovery remain
outside the verified reference scope.
