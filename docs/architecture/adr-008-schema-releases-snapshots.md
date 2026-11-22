# ADR-008: Independent schema releases and immutable local snapshots

Status: adopted and implemented in Phase 2 (2026-11-18).

## Decision

Use a separate dependency-free Python distribution, `fednow-iso20022-schemas`,
starting at 1.0.0, built from `packages/iso-schemas`. The SDK pins the exact release.
Keep original XSD bytes, complete third-party license, and a source/hash manifest
inside this distribution. The manifest hash is anchored in package code; hashes
check integrity, not authenticity of a compromised installation. Trust comes from
reviewing the official sources and controlling installed packages.

ISO message versions, schema package releases and SDK versions are independent.
Never modify an already released schema version. Add new message versions in a
new release and explicitly review the SDK dependency update. Compatible additions
increase the minor package version, changed/removed loader contracts the major,
and corrections to packaging/notices the patch. Even metadata changes alter the
profile source digest and require a new release. Keep older wheels for reproducibility.

The SDK profile adapter imports the schema package. Domain values never import it;
builders accept DTOs, a pinned ProfileSnapshot and a SchemaValidator port. Builders
never read the clock, load a default profile, or infer payment/settlement outcomes.
This adds no simulator state and does not alter ADR-007's future CQRS boundary.

The local POSIX SnapshotStore stages a bounded self-contained manifest containing
immutable asset bytes, verifies schema compilation, and activates by atomic pointer
replacement. Its content address covers assets, source manifest digest, rule version,
policy version and exclusions; request input-limit policy has its own context digest.
No external code lists are currently included. They must be versioned and included
in the digest before any membership validation is enabled.

The store root and all ancestor directories must be administrator controlled.
Symlink files are rejected on read; arbitrary profile uploads are not supported.
Concurrent activations are last-writer-wins and readers observe complete snapshots.
This is atomic visibility, not a power-loss durability promise or hostile filesystem
sandbox. A missing/corrupt active pointer fails closed. A loaded snapshot never
reloads itself; future disk reads verify both asset and manifest digests.

## Deliberate lifecycle simplification

No compilation cache and no automatic disk garbage collection are implemented.
Python references pin loaded bytes until the caller releases them; older snapshot
files remain available. This replaces v3's proposed reference-counted eviction for
the initial local implementation, avoiding deletion races. A future bounded worker
cache may add explicit leases and retention only with lifecycle tests. Administrators
must manage disk capacity; do not treat this as an untrusted writable service.

## Verification

Independent XSD fixtures, exact official byte hashes, serialization field checks,
concurrent activation, tamper/symlink rejection, pinned snapshot survival and
installed-wheel resource tests cover this decision. Generic structural validation
excludes external code membership, business rules, signatures and FedNow conformance.

## Review hardening — 2026-11-21

The Phase 2 review adds explicit supported release/rule/policy constants in the
SDK's domain contract. Builders and profile composition fail closed on unsupported
versions; the schema package itself remains unchanged at 1.0.0. The contract and
SDK dependency pin must be updated together in a reviewed schema upgrade.

Snapshot roots are fixed as absolute paths at construction. Content-addressed files
publish once using local POSIX hard-link semantics; existing entries are verified,
never overwritten or silently repaired. Activation rechecks schema compilation
before atomically replacing the active pointer. See the Phase 2 review for tests
and remaining administrator/filesystem assumptions.
