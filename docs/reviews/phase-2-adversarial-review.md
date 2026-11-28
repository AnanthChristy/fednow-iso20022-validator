# Phase 2 adversarial review and fixes

Date: 2026-11-21. Baseline: c007dd8. Scope: schema release/version boundaries,
builder correctness, immutable snapshots, CLI failure behavior, module boundaries,
regression evidence and installed packaging. This is an implementation review,
not certification or an independent production security audit. Phase 3 is not started.

## Findings — all fixed

### P2 — Builder silently changed caller text during XML parsing

ElementTree emitted literal carriage returns in element text. XML newline
normalization changed `A\rB` to `A\nB` and collapsed CRLF. A structurally valid
message could therefore contain a different name, identifier or reason than the
caller supplied. Serialization now represents carriage returns as character
references before schema validation. Round-trip tests cover CR, CRLF, LF, tab and
XML metacharacters against an independent XML parser.

### P2 — Unsupported builder profile contracts were accepted

The builder checked profile ID, root filename and scope, but ignored release,
rule and policy versions. A profile marked `99.0.0` or carrying unknown rules
still built successfully. A pure domain contract now declares the reviewed schema
release, rule version and policy version. Both profile composition and builders
reject unsupported versions. Regression tests also tie this contract to the
schema distribution metadata and exact SDK dependency pin.

This contract is a compatibility check, not authentication of caller-supplied
snapshots or injected validators. Those remain administrator-trusted inputs.
The original schema package, manifest, license and XSD bytes are unchanged;
there is no silent mutation of schema release 1.0.0 or its profile identity.

### P2 — Snapshot activation trusted hashes without rechecking compilation

An invalid XSD in a manually installed, internally consistent content-addressed
manifest could bypass stage() and be activated. Every subsequent validation then
failed with schema configuration errors. Activation now repeats the schema budget
and compilation gate before publishing its pointer. A regression places an invalid
but correctly hashed schema on disk and verifies that activation fails while the
previous active profile remains usable. Hashes alone do not establish validity.

### P2 — Staging could replace an existing content-addressed entry

Path.exists() followed by replace() was not atomic. In particular, a dangling
symlink was treated as absent and silently overwritten, contradicting the store's
no-repair guarantee. Concurrent staging could also replace an already published
snapshot inode. Snapshots now publish using an atomic hard link from a flushed,
read-only staging file; an existing name is verified instead of replaced.
The active pointer still uses atomic replacement, with last-writer-wins semantics.

Tests cover dangling symlinks, simultaneous staging, stable published inode,
staging-file cleanup and failed pointer publication preserving the prior profile.
This requires a local POSIX filesystem supporting hard links; filesystem failures
propagate without silently replacing a snapshot.

### P2 — Relative snapshot roots followed changes in working directory

A store constructed with Path("profiles") could read/write another directory after
os.chdir(), or fail to find its active pointer. The store now captures an absolute
root at construction. A regression stages/activates a profile, changes the process
working directory, and confirms that the same profile remains selected.
Administrator control of the root and ancestor directories remains required;
this is not protection against a hostile administrator swapping directories.

### P2 — Corrupt schema installations escaped the structured CLI error boundary

Missing resources, manifest/hash failures and unsupported installed releases could
escape profile construction as exceptions, printing tracebacks instead of the
CLI's promised structured response. Both validation and capability discovery now
return exit status 1 and a minimal SCHEMA_CONFIGURATION JSON error. They do not
invent a profile digest or claim to have a complete ValidationResult when no
verified profile could be loaded. Tests verify that exception details do not leak.

## Verification evidence

Before fixes, 10 regression cases failed and 3 text controls passed, reproducing
all six findings. The final dedicated review suite has 17 passing cases, including
concurrent publication, failure recovery and concrete-adapter import boundaries.

Final local checks on macOS / Python 3.12:

- 255 tests passed; one Linux-only address-space-cap test skipped.
- Ruff lint and formatting checks passed; git diff whitespace checks passed.
- SDK and schema source distributions and wheels built successfully.
- A fresh wheel-only environment outside the checkout passed demo and generic CLI,
  isolated official-schema validation, resource/license loading, runtime dependency
  isolation, both builders, and pinned snapshot activation.
- Existing regressions retained exact official XSD hashes, independent golden
  fixtures, negative/semantic mutations, manifest/asset tampering, digest coverage,
  concurrent activation and pinned in-memory byte survival after disk edits.

The installed-wheel check now exercises both builders and the snapshot store in CI,
in addition to the original CLI and resource checks. Schema source/provenance files
were reviewed locally; this review does not claim a new legal opinion or updated
FedNow specifications.

## Remaining boundaries before Phase 3

No unresolved defect from this review blocks development of Phase 3. This does not
expand the supported scope: unsigned generic XSD structure excludes code-list
membership, business rules, signatures, screening, payment acceptance and settlement.
The builder intentionally supports only its documented single-message subset.

The local store is administrator-only, retains old files, and implements neither
automatic garbage collection nor a compilation cache. Atomic visibility is not a
power-loss durability guarantee. Untrusted profile uploads remain unsupported.
A service must add its own authorization, bounded concurrency and lifecycle policy
before exposing operations. Linux resource guarantees still need the Linux CI run;
Python 3.13 and hosted CI were not executed in this local review. No push, package
publication, deployment or Phase 3 implementation was performed.
