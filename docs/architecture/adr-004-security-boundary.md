# ADR-004 — Security, resource limits, and profiles

### 6.1 Deployment boundary

First release is local-only, single-user development. Bind loopback; reject non-loopback exposure in the supported launcher. No supported shared-network mode yet. All non-health routes require an opaque bearer token in the Authorization header, including SSE, history, reset, advance, outcome, and evidence. Tokens are provisioned through a private local credential mechanism, never query parameters or logs. The example streaming client supports authorization headers.

Sessions belong to a principal; every route authorizes ownership before disclosing session/cursor information. Tests may provision two principals to verify isolation without claiming hosted multi-tenancy. Reject browser Origin requests by default; no permissive CORS. Validate Host against configured local values; ignore untrusted proxy headers. Liveness exposes no session/configuration details. TLS/remote access/identity-provider support requires a separate reviewed deployment track.

Threat model is a Phase 0 artifact, before server code. Cover malicious local clients, hostile XML/profiles, accidental real data, replay, denial of service, and secret leakage. Tokens do not protect against an already compromised host; do not claim they do.

### 6.2 Parsing and execution boundaries

Bytes bounded before parsing; explicit encoding policy supports UTF-8/UTF-16 with declaration/BOM consistency checks. DTD rejection is encoding-aware. Disable entity resolution, DTD loading, network access, XInclude invocation, and `huge_tree`; reject malformed XML. Enforce depth/node/text counters during incremental parsing, not only after a full tree exists. Native parser buffers can still allocate before callbacks: embedded SDK calls do not promise hard memory or CPU ceilings.

Preserve original immutable bytes and private parse trees. No pretty printing, default-attribute mutation, or model round-trip before signature verification. Sign only final structures through a future verified module. Use controlled error templates; never expose native error logs, offending values, secrets, or raw tracebacks.

Server isolation covers schema compilation, parsing, rule evaluation, and optional verification. A parent watchdog terminates/reaps/replaces a hung child; an async timeout alone is insufficient. Bound queued bytes, job count, compiled-schema cache, and session memory. No unrestricted retries after worker failure. Embedded SDK documentation supplies a process-isolation recipe and states its weaker resource guarantees.

Hard memory/CPU-isolation acceptance is measured in the supported Linux container runtime. Native macOS/Windows use is allowed for development only with documented weaker memory isolation until equivalence is tested. Do not advertise unsupported OS guarantees.

### 6.3 Initial configurable development limits

These are project defaults to test and tune, not FedNow limits. Changes require recorded benchmark evidence and configuration validation.

| Resource | Initial default |
| --- | --- |
| XML body / total HTTP body | 1 MiB / 2 MiB; compression disabled initially |
| XML structure | depth 64; 50,000 elements; 256 KiB per text node; 128 attributes per element |
| Validation worker pool | 2 children; 1 job per child |
| Worker budget | 5 seconds wall time per job, 30 seconds for profile compilation; 512 MiB memory ceiling per isolated worker |
| Queued XML work | 8 MiB globally, 4 MiB per session; reject before admission |
| Sessions | 4 per principal, 16 globally; 15-minute idle expiry; 60-minute absolute lifetime |
| Commands / keys | 16 pending commands per session; 256 accepted idempotency keys per session |
| Participant replay | at most 256 events and 4 MiB per session, evict oldest first |
| Total retained session content | 8 MiB per session, 64 MiB globally; admission includes headroom for reserved outcomes |
| Streams / shutdown | 2 streams per session; 5-second graceful shutdown deadline |
| Profile compilation cache | 4 immutable snapshots per worker, with bounded memory and eviction between jobs |

Resource failures become safe project errors, not fabricated rail rejections. Quota accounting includes referenced XML, response payloads, queued data, and evidence; avoid uncounted copies. Keep bounded status-only command outcomes even if payload replay expires. Allocation reservations may reject work conservatively rather than overcommit.

### 6.4 Immutable profile lifecycle

Administrator installation only; no profile-upload HTTP API. Verify provenance and permitted use/distribution; hashes are integrity checks, not trust authorization. Reject executable rule content from bundles; Python predicates ship as reviewed code. No user-provided XPath/XSLT.

Build a manifest digest over schemas, code lists, rule implementation release, policy and source metadata. Stage and verify bundles, then atomically activate a content-addressed read-only snapshot. Resolver serves only manifest-allowed in-memory bytes or verified snapshot entries; reject external schemes, unlisted imports/includes, traversal, symlink escapes, and access outside the bundle.

Pin loaded snapshot/policy digests on every request and session. Activation changes only new requests/sessions. Loaded immutable bytes do not change with disk edits; future load of tampered/missing content fails rather than reloads under the old digest. Cache by digest, never just a human version. Retain active session snapshots until release; use reference-counted cleanup. Restricted materials live outside wheels, distributable examples, logs, and evidence exports.

### 6.5 Privacy and tests

No raw XML retained by the validation service after a request. Simulator payloads are retained only in bounded in-memory sessions/event replay for the documented lifetime; synthetic data is required by examples, but do not assume user-supplied XML is synthetic. Evidence defaults to metadata and outcomes, with payload export disabled in baseline. Logs redact Authorization and omit XML, key material, and customer values; memory deletion is not a secure-erasure promise.

Required tests: malicious encodings/DTD/entities/depth; resolver SSRF/traversal; unauthorized session reads/mutations; malicious Origin/Host; secret/PII sentinel checks; worker termination and replacement; cache limits; and profile change/tamper during active sessions.


Status: adopted design; not an implemented capability.
