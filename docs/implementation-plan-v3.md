# FedNow SDK and simulator — implementation plan v3

Date: November 17, 2026. Status: execution design; implementation and release evidence remain to be produced.

This document supersedes v2 (prior planning artifact) for future work. V2 remains unchanged for comparison. Addresses all findings in adversarial review round 2 (prior planning artifact). Decisions below are project design choices, not newly verified Federal Reserve requirements.

## 1. Objective and non-goals

Deliver an independently installable stateless Python SDK, a standalone asynchronous development simulator, an optional validation HTTP service, and bank integration guidance. Users can adopt the SDK or simulator without adopting payment orchestration.

Exclude production ledger ownership, balances, durable settlement processing, a payment hub, database/outbox infrastructure, hosted multi-tenancy, real connectivity, and certification claims from the first release. Screening remains a clearly labeled example integration, not a compliance engine.

Baseline inspected previously: `b4fe6b02fe0ce913043c7b23afb6166772672d74`. Recheck the current repository and its instructions before editing. No implementation is authorized merely by writing this plan.

## 2. Decisions adopted for implementation

These decisions do not require another product-preference round. The implementing agent may execute them within the authorized task, recording justified changes in an architecture decision record (ADR).

| Record | Decision | Review findings |
| --- | --- | --- |
| ADR-001: release scope | Independent SDK, generic simulator, and verified FedNow release tracks; no optional signature dependency in baseline gates | R2-01, R2-05 |
| ADR-002: validation contract | Explicit immutable context, deterministic results, scoped aggregation, no implicit stateful checks | R2-02 |
| ADR-003: simulator contract | Sender and receiver roles; one state owner; separate transport/protocol identity; generation-scoped replay | R2-01, R2-03, R2-04 |
| ADR-004: security boundary | Local-only authenticated first release; bounded process-isolated server work; immutable profile snapshots | R2-06, R2-07, R2-09 |
| ADR-005: test evidence | Independent fixtures and scenario transcripts, mutation tests, separate signature evidence | R2-08 |
| ADR-006: signing | Baseline signing disabled; verification separately releasable; future provider interface owns keys | R2-10 |

Sections 3–8 are the initial contents of those records. Copy them into repository ADRs during Phase 0 rather than redesigning them silently.

## 3. ADR-001 — Release scope and capability matrix

### 3.1 Release tracks

| Track | Required behavior | Explicit exclusions | Release prerequisites |
| --- | --- | --- | --- |
| A: SDK baseline | Safe parsing, explicit profiles, validation results, CLI, builders/serialization for the chosen generic family | FedNow conformance, real signing, historical deduplication, live participant lookup | Verified redistributable schemas/fixtures, parser and contract tests |
| B: generic development simulator | Sender and receiver roles, asynchronous events, duplicate/loss/reconnect/reset scenarios, virtual-time exercises | FedLine wire compatibility, official network timers/status semantics, production persistence | Track A, complete generic scenario family, simulator/security tests |
| C: optional signature verification | Profile-bound verification and content binding | Production signing/key custody unless separately gated | Verified algorithm/trust policy, negative vectors, independent verifier evidence |
| D: verified FedNow integration | Exact authorized framing, rules, message family, timing, trust, and needed partner connector | Unsupported participant modes or unverified versions | Current authorized specifications and partner test evidence |
| E: optional HTTP validation | Synchronous local validation through the same SDK | Payment submission/settlement, private-key/signing endpoints | Track A and server security/resource gates |

Tracks A and B do not depend on C, D, or E. Track D depends on the specific verification capability its profile requires, not on an unsupported-signature fallback. No calendar estimates imply verified capability.

### 3.2 Exact initial target, subject to artifact verification

Generic profile ID: `generic-credit-transfer-v1`.

- Target Document schemas: `pacs.008.001.08` and `pacs.002.001.10`.
- These are selected compatibility targets, not assertions that they are current FedNow versions or already verified/distributable in this workspace.
- Generic simulator framing: the project's HTTP request plus a single ISO Document payload. No claimed FedNow envelope or BAH conformance in this track.
- Initial signatures: unsupported; strict profiles requiring verification cannot pass. Generic results disclose that authenticity was not established.
- `admi.002`, `pacs.028`, `admi.004`, returns, and liquidity/reporting messages are excluded from baseline network emulation. Add only as separately verified profile extensions. Generic schema errors use project events; generic outcome lookup uses the simulator API, not invented `pacs.028` semantics.
- BAH/envelope parsing interfaces are retained in the architecture. A specific BAH/envelope capability is enabled only with an explicit verified profile; baseline Document validation never claims to have checked an absent header.

Before building this family, the agent must obtain the exact official schema artifacts, record hashes/notices and applicable use/distribution evidence, and verify fixtures. If unavailable, mark this target blocked and proceed with scaffold/parser/demo-only work. Do not release a demo as Track A or silently select other versions. An alternative family requires a documented ADR-001 amendment.

Each capability-manifest entry includes: track, profile digest, message versions, roles, supported scenarios, excluded checks, source/version, distribution status, signing status, evidence paths, and readiness (`planned`, `implemented`, `verified`, `unsupported`). A simulator scenario cannot be advertised until every message it consumes/emits is covered.

### 3.3 Generic scenarios

- Sender accepted/rejected by synthetic peer, sender duplicate protocol ID, response delay/loss, reconnect, and generic deadline exercise.
- Receiver injected transfer, external receiver acceptance/rejection, missing/late response, wrong correlation, and duplicate response.
- Shared infrastructure: malformed input, queue full, lost HTTP receipt/retry, reset during validation, profile activation, session expiry, event replay gap, and server restart.

Expected `pacs.002` statuses and required fields must be verified against the selected generic message definition before coding fixtures. Project scenario state is distinct from ISO status; no generic status is automatically asserted to represent FedNow finality. Generic timers are test configuration only. Track D adds authoritative rail mappings and timers later.

## 4. ADR-002 — Validation context and results

### 4.1 Input contract

`validate(message_bytes, profile_snapshot, context) -> ValidationResult`.

Immutable context contains: explicit UTC evaluation time for time-dependent checks, message direction and participant role when required, profile digest, policy/version digest, and optional caller-supplied evidence with source ID, observation time, and validity interval. No hidden current-time calls, network lookups, or mutable registry resolution during validation. The CLI may capture time once and include it in the returned context; the library requires callers to supply time when a selected check needs it.

Caller-supplied evidence is labeled as such, not independently verified. Reproducibility depends on pinned SDK/rule release, bytes, profile, policy, and context. SDK does not own historical duplicate detection, balances, participant reachability, screening, or settlement; the result lists these as excluded unless an explicit supported evidence check is selected.

Scope is explicit: `document-structure`, `generic-profile`, or a separately verified named integration profile. Callers choose a scope but cannot remove its mandatory checks. Selecting a weaker scope always changes the reported scope; it cannot inherit stronger claims.

### 4.2 Check and overall statuses

Each check returns ID, requirement level, status, safe error code/path, source/rule version, and missing prerequisite where relevant. Statuses: `pass`, `fail`, `unavailable`, `error`, `not_applicable`. Optional advisory failures are warnings; they are not hidden.

Overall precedence, evaluated from top to bottom:

| Condition | Overall result | Meaning |
| --- | --- | --- |
| Any required check conclusively fails | `invalid` | A known violation exists, even if other checks could not run |
| No required failure, but a required execution/configuration error occurred | `error` | Evaluation could not complete reliably |
| No above condition, but required context/capability/check is unavailable | `incomplete` | Required evidence or capability is missing |
| All applicable required checks pass | `valid_for_scope` | Valid only for the named scope and pinned policy |

`not_applicable` requires a profile-defined applicability rule; callers cannot use it to skip checks. Downstream checks blocked by a parsing failure are unavailable, while the parse failure makes the overall result invalid. Malformed XML is invalid; an unsupported encoding is incomplete unless forbidden by the selected policy; known byte/structure-limit violations are invalid under local input policy; worker exhaustion is an execution error. Unknown profile/configuration is error. A required missing signature fails; an unsupported required signature algorithm is unavailable; a conclusively invalid signature fails. Retain all check outcomes even when overall precedence selects one status.

Transport authentication/envelope failures may occur before any SDK result; document them separately. A successful HTTP validation call returns its result even when the document is invalid. No bare `valid: true` boolean.

Result includes SDK/rule version, profile and policy digests, selected scope, normalized context, excluded checks, warnings, and safe correlation ID. Raw XML and native parser error strings are never included in errors. No customer-value-derived XPath predicates.

### 4.3 Acceptance

Table-driven tests cover all status combinations, missing context, advisory failures, unsupported signatures, and applicability. SDK/CLI/HTTP have semantic parity. Same input/context/version yields identical semantic output; operational request IDs and durations are excluded from equality.

## 5. ADR-003 — Simulator protocol and state

### 5.1 Roles and scenario transitions

Every session registers one application-under-test identity and one synthetic peer, selects `sender_under_test` or `receiver_under_test`, pins a profile/policy, and has one active scenario run at a time.

Sender: external transfer submission -> validation -> synthetic peer decision -> response event (or intentional loss/delay) -> project terminal/unknown observation.

Receiver: explicit scenario start -> injected transfer event -> wait for the external application's correlated response -> validation -> project accepted/rejected outcome event. Missing response advances to the configured generic deadline outcome; wrong correlation does not mutate the active transfer; duplicate response does not apply a transition twice. Late response behavior is explicit in the scenario transcript. Exact rail response behavior is a later profile extension.

Session state, simulator network truth, and client-observed outcome are separate. Control/history inspection must not leak an intentionally lost result into the participant event stream. Lost notifications do not imply rejection. A control-plane outcome query may resolve generic exercises; it is labeled simulator-only and does not teach an invented network protocol.

### 5.2 Endpoints and identities

- `POST /v1/sessions`: role, synthetic identities, exact profile/policy, seed, and initial virtual time.
- `POST /v1/sessions/{id}/runs`: explicit scenario selection/start, including receiver injection.
- `POST /v1/sessions/{id}/messages`: external XML submission plus run ID and expected session generation.
- `GET /v1/sessions/{id}/events`: authenticated SSE with cursor; separate polling route `/event-history` uses the same participant-event log.
- `POST /v1/sessions/{id}/clock/advance`, `POST /v1/sessions/{id}/reset`, and `DELETE /v1/sessions/{id}`.
- Separate owner-only `/runs/{run_id}/outcome` and `/evidence` control routes; excluded from participant event delivery.

Identifiers: server boot ID, session ID, session generation, scenario run ID, transport idempotency key, protocol message ID, command sequence, and event sequence. Every message/scenario mutation uses expected generation and an idempotency key. Reset targets an expected old generation and retains its receipt at session scope so a lost reset response can be safely retried. Event IDs encode boot/session/generation/sequence without secrets. Profile and policy digests appear in receipts/events/evidence.

### 5.3 Admission, retries, and replay

Authenticate/authorize, check generation and request limits, compute a fingerprint over exact XML bytes plus normalized transport metadata, and check idempotency. Same principal/session/key and fingerprint returns the original receipt; changed content returns 409. A new key with a repeated protocol ID reaches the scenario's protocol-duplicate logic.

Under the state-owner lock, reserve queue/state/outcome capacity, store the bounded command and idempotency receipt atomically in memory, then return 202. No receipt before admission. A receipt guarantees admission within this process/session lifetime, not survival of restart. Over quota returns 429 with retry guidance and no admission. Cancellation after admission or validation failure yields an explicit command outcome; never silently discard accepted work except the documented loss of the entire session on process failure.

Keep accepted-key receipts for the session lifetime, across resets, up to the session key quota. Do not evict them and later execute the same key again: once full, reject new mutations and require a new session. Exact retries remain answerable. Session expiration invalidates all receipts.

Replay buffer may evict oldest events independently of idempotency records. Polling or reconnect before the retained cursor returns 410 `replay_gap`; wrong-session cursor returns 400 after ownership check; obsolete generation returns 409; unknown session after restart returns 404. A connected stream that falls behind gets a gap notice and closes. No promise of exactly-once event delivery; clients deduplicate by event ID.

### 5.4 Process and clock model

One web-server process owns all simulator state. Supported launcher fixes worker count to one and rejects configured multi-worker mode; distributed/multi-process ASGI deployment is unsupported. Validation uses bounded child processes that never own sessions.

One FIFO command queue per session serializes normal mutations; command order is assigned on admission, not thread completion. At most one validation is active per session. A normal command waits for earlier work. Reset/delete are explicit cancellation barriers: cancel queued/running old-generation work, increment generation on reset, preserve cancellation outcomes in control evidence, and ignore stale child results. Generation checks apply to every completion.

Clock advancement returns 409 while validation or prior mutating work is pending; never races it. Virtual time cannot move backwards. Process due events ordered by `(virtual_time, event_priority, insertion_sequence)`, with deadlines before responses at equal time for generic exercises. This is a project convention, not FedNow behavior. Source-pinned integration profiles may define a different boundary explicitly.

Real monotonic time controls job watchdogs, session expiry, shutdown, and quotas. Virtual UTC controls protocol exercises. Simulator-generated IDs derive from seed/counter within the run; boot/session IDs remain operational. Graceful shutdown stops admissions, waits a bounded interval, cancels outstanding work, and closes streams. Restart always creates a new boot ID and loses sessions.

### 5.5 Acceptance

External sender and receiver clients must drive their own workflows. Tests cover lost receipt/retry, protocol duplicate versus transport retry, response-correlation failures, multiple clients racing reset/advance, late child completion, queue full, slow consumer, cursor gaps, and worker death. No response from an old generation may mutate the new one. Compare deterministic transcripts, not only final success flags.

## 6. ADR-004 — Security, resource limits, and profiles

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

## 7. ADR-005 — Independent evidence

Do not rely solely on validating simulator output with the same SDK that produced it.

- Obtain permitted independent golden XML fixtures with source/version provenance. Hand-authored expected values are reviewed directly against definitions, not generated from builders.
- Author scenario transcripts before engine code: input, role, ordering, expected correlation, project state, XML constraints, client visibility, and terminal/unknown outcome.
- Negative fixtures and property tests cover namespaces, field multiplicity, amount/scale, IDs, wrong-role/correlation, duplicates, and time boundaries.
- Mutation tests deliberately introduce builder/status-mapping errors and require tests to fail even when shared validator behavior would accept the output.
- Separate structural validation evidence from scenario behavior evidence. Generic scenarios use documented project expectations; FedNow claims require authoritative vectors/mappings later.
- Independent signature verifier evidence is mandatory before signature interoperability claims. No requirement for proprietary vectors to release the unsigned generic tracks.

Each evidence item records profile digest, implementation version, fixture provenance, expected outcome, command to reproduce, and pass/fail result. Replays normalize operational IDs only, not meaningful protocol differences.

## 8. ADR-006 — Verification and signing boundary

Baseline exposes no enabled sign operation. Optional verification has its own gate: vetted library, algorithm/transform allowlist, configured trusted keys, expected signed nodes, duplicate-ID/wrapping rejection, no external signature references, and consumption of exactly the verified content. Unsupported verification is never reported as successful authentication.

Future signing provider contract: select an opaque key reference from administrator-approved configuration; the provider retains private key material and performs the selected signature operation. The SDK does not serialize/export/store private keys or accept key bodies through an HTTP endpoint. No untrusted URI/key-reference resolution. Separate content canonicalization policy from provider operation; no bespoke cryptography.

Use a fake signer to test the boundary. Synthetic test keys are conspicuously labeled and never distributed as production credentials. Provider failure paths expose safe codes only. Production key-provider integration and exact signing algorithms require partner specifications and separate security evidence. HTTP validation has no signing endpoint and rejects unknown key-bearing request fields.

## 9. Execution phases and concrete acceptance

### Phase 0 — Baseline and decisions

Recheck current repo/instructions, isolate work, add packaging/CI, preserve compatibility CLI where feasible, remove tracked bytecode, and correct unsupported claims. Split SDK/server dependencies and move mock screening to examples. Commit ADRs and threat model. Complete artifact inventory for the target generic family before profile implementation.

Acceptance: clean SDK install without server/database dependencies; demo clearly labeled; invalid inputs non-success; decisions and capability manifest present. Any artifact blocker is recorded without blocking unrelated parser work.

### Phase 1 — SDK parsing and contracts

Implement immutable context/results and truth table, controlled errors, bounded parsing, trusted resolver, and isolated runner. Use reviewed demo fixtures while public profile artifacts are being verified.

Acceptance: status-combination parity tests, hostile XML suite, safe errors, and process-isolation limits/recovery; document embedded limitations.

### Phase 2 — Generic profiles, builders, and snapshots

Install verified target family, profile provenance/permissions, source-to-rule tests, immutable activation/cache behavior, and supported builders. Verify exact generic status fields before simulator fixtures. Add CLI JSON/capabilities and package resource tests using installed wheels, not repository-relative files.

Acceptance: golden/negative/mutation fixtures pass; identical context results reproducible; profile activation cannot alter an existing session/request; unsigned scope disclosed.

### Phase 3 — Local async simulator

Implement single state owner, child validation pool, role registration and both scenario paths, idempotent admission, virtual clock, replay/history, and authenticated local routes. Build independent external sender and receiver examples.

Acceptance: all ADR-003 race/retry/loss cases, ADR-004 authorization/resource cases, and independently specified transcripts pass. A receiver's actual response drives the outcome.

### Phase 4 — Documentation and baseline releases

Document supported profiles/roles, exclusions, simulator approximations, installation, API contracts, onboarding paths, and how banks connect their own state management. Include exact tested platform/dependency versions, security reporting, notices, changelog and reproducible evidence. Publish nothing merely because tests pass; package publication remains a separately authorized action.

Acceptance: Track A can release without simulator/signatures; Track B can release without verification/FedNow/API service. Clean-machine install and independent client quickstart pass. Generated capability documentation contains no unsupported features.

### Optional Phase V — Validation HTTP wrapper

Implement synchronous validation API, capabilities and health using the same local-auth/resource boundaries. No signing or payment endpoints.

Acceptance: parity with SDK, unauthorized access rejected, no PII leakage, resource recovery verified. Not a dependency of Track B.

### Optional Phase S — Signature verification

Implement only after selecting and testing verified signature/trust policy and vetted dependency. Test tampering, wrapping, canonicalization, trust/key rotation, and independent verifier interoperability.

Acceptance: separate capability gate; do not hold A/B releases for missing S evidence. Signing/provider integration remains a further conditional extension.

### Conditional Phase F — Partner FedNow integration

Requires named partner, current authorized full specifications, permitted use of artifacts, exact envelope/BAH/message versions, timers/status mappings, credentials/trust setup, and test environment. Implement only required connector/messages and collect official/partner evidence for the exact configuration. Update capability matrix and source provenance.

Acceptance: authoritative interoperability evidence, not local simulator success. Production activation is separate. No unsupported claim that generic scenarios constitute FedNow certification.

## 10. PR sequence and dependency gates

| PR | Work | Required predecessors |
| --- | --- | --- |
| 1 | Scaffold, truthful baseline, ADRs/threat model, manifest | Current repo inspection |
| 2 | Validation context/status/error contract and safe parser | 1 |
| 3 | Isolation runner, resource/security fixtures | 2 |
| 4 | Verified generic artifacts, builders, profile snapshots and independent fixtures | 2 + artifact verification; 3 for isolated-service claims |
| 5 | SDK/CLI installed-package checks, Track A documentation | 4 |
| 6 | Simulator state owner, identities, admission and authorization | 3–4 |
| 7 | Sender/receiver scenarios, transcripts, clocks and replay | 6 |
| 8 | Simulator race/resource/security tests, examples, Track B docs | 5, 7 |
| V | Optional validation API | 3–5 |
| S | Optional verification | 3–4 + verified algorithm/trust evidence |
| F | Partner profile/connector | Required baseline pieces + partner inputs + required S capabilities |

Release A gate: PRs 1–5. Release B gate: PRs 1–8. V/S/F are not prerequisites for A/B. A blocked generic artifact verification prevents claims/releases relying on it; scaffold/parser/demo tests may continue. No blanket “all PRs must pass” gate.

## 11. Remaining pre-implementation evidence and owners

Architectural decisions are adopted above. The following are verification work items, not invitations to guess or requests to pause all work.

| Item | Owner | Required before | Safe independent work |
| --- | --- | --- | --- |
| Exact target XSDs, permitted distribution, hashes and fixture provenance | Implementing agent; maintainer if rights remain unclear | PR 4 / release A | PRs 1–3, explicitly demo fixtures |
| Exact generic field/status mappings and complete scenario family | Implementing agent | PR 7 | State-owner/transport infrastructure with project events |
| Chosen dependency/platform versions and measured resource defaults | Implementing agent | Release of affected package | Scaffold and tests; no unmeasured guarantees |
| Signature algorithms/trust policy, library choice and independent vectors | Implementing agent; partner for FedNow specifics | S and any signing/verified-authenticity claim | Unsigned A/B |
| Authorized current full FedNow specs and partner environment | Partner/maintainer, coordinated by agent | F | All generic work |

When verification changes an adopted design, record the rationale, impacted tests, and manifest change. Do not silently downgrade scope, invent permissions, or label unresolved facts as verified.

## 12. Review closure and mandatory tests

| Finding | Resolution in v3 | Required closure evidence |
| --- | --- | --- |
| R2-01 | Both external roles and injection/response path, §3/§5 | Receiver client controls outcome; missing/late/wrong/duplicate response tests |
| R2-02 | Immutable context and explicit precedence, §4 | Full truth table and parity/reproducibility tests |
| R2-03 | Single owner, generation barriers, clock ordering, §5 | Multi-worker guard; reset/worker/clock race tests |
| R2-04 | Distinct IDs, atomic in-memory admission, bounded receipt retention, §5 | Lost receipt retry; changed key content; protocol duplicate; overflow/gap tests |
| R2-05 | Independent release tracks and target family, §3/§10 | Generic release passes with optional modules disabled; unsupported claims fail |
| R2-06 | Embedded versus isolated guarantees and defaults, §6 | Native-job watchdog/termination, cache/resource limits and recovery |
| R2-07 | Local authenticated service, principal ownership and browser boundary, §6 | Cross-principal denial on every route; Origin/Host and token-redaction tests |
| R2-08 | Independent fixtures/transcripts/mutations, §7 | Intentional shared generator/validator mistake detected |
| R2-09 | Immutable content-addressed snapshots, §6 | Mid-session activation and disk tampering tests |
| R2-10 | Disabled baseline signing and provider contract, §8 | Fake provider, no key export/logging, HTTP key/sign rejection |

“Addressed in design” does not mean implemented or security-verified. Each closure test becomes a tracked task and must pass before the affected release claim.

## 13. Source and verification policy

Retain v2's source list as research entry points: official Federal Reserve resources, authorized FedNow specifications, ISO catalogue/IPR policy, and W3C XML Signature processing. Those sources have not been revalidated by this planning update. Current-version and exact-clause checks belong to the gates above. Public availability alone is not treated as redistribution permission; restricted specifications remain outside distributable artifacts.

Useful entry points:

- https://www.frbservices.org/resources/financial-services/fednow-service-resources/
- https://www.iso20022.org/catalogue-messages
- https://www.iso20022.org/intellectual-property-rights
- https://www.w3.org/TR/xmldsig-core1/

Preserve current MIT licensing for original project code and track third-party artifacts/notices separately. No certification, legal-compliance, production-performance, or network-access claim follows from this document.

## 14. ADR-007 — SDK interfaces and lightweight simulator CQRS

Adopted November 17, 2026. This addendum defines dependency boundaries for Phase 1
and the later simulator; it does not implement simulator behavior.

### SDK: stateless use cases, not CQRS infrastructure

| Module | Contract / responsibility | Allowed dependencies |
| --- | --- | --- |
| `domain` | Frozen context, evidence, profile snapshot, limits, checks/results; pure aggregation | Standard library only |
| `ports` | `MessageParser.parse(bytes, limits)`, `SchemaValidator.validate(document, snapshot, limits)` | Domain, standard-library typing |
| `application` | `ValidationService.validate(bytes, snapshot, context)`; explicit stage orchestration and controlled failures | Domain and ports only |
| `parsing` | Bounded encoding-aware preflight and private XML tree; parser errors mapped to stable codes | Domain, parser libraries |
| `profiles` | Snapshot construction/verification; bundled demo composition | Domain and package resources |
| `validation` | XSD compilation, bundle-only resolver, structural checking | Domain, ports, parsing internals, XML library |
| `runtime` | One-shot spawned process, watchdog, termination/reaping, optional supported OS memory cap | Application composition; never domain-owned process state |
| `api.py` | Composition root wiring concrete adapters to the application service | Above modules |
| CLI / future HTTP | Bounded input acquisition, context construction, formatting and exit/status mapping | Public API/domain; no duplicate XML or rule logic |

Public results contain immutable values, never mutable XML trees. Adapter document
handles are private to one evaluation and are not part of the public SDK API.
Installed profiles are administrator-trusted immutable data, not runtime plugins.
Hashes establish identity, not authorization. No server framework/database imports
in the SDK. Future builders, signature providers and rule engines must use separate
ports/ADRs instead of adding branches to CLI or parser code.

Phase 1 implements only the demo structural scope plus infrastructure for explicit
snapshots. It does not advertise authoritative generic/FedNow profiles. Caller
supplied evidence remains labeled and excluded from authenticity/reachability claims.
Pure results are deterministic; runner metadata may distinguish process execution.

### Simulator: command/query separation with one in-memory owner

Commands: CreateSession, StartRun, SubmitMessage, AdvanceClock, ResetSession,
DeleteSession. Each has a frozen request DTO and a handler returning a receipt or
controlled rejection. Mutating commands pass through authorization, generation,
idempotency and admission checks before the session command queue. Creation and
reset use the special receipt scope described in ADR-003.

Queries: GetCapabilities, GetSessionStatus, ReadEvents, GetRunOutcome and
ExportEvidence. Query handlers return immutable snapshots or bounded event batches
and cannot advance the clock, trigger scenarios, reset sessions, refresh expiry,
consume events, or update the idempotency store. SSE reconnect resumes a cursor;
reading is not acknowledgment. Real-time expiry remains a state-owner command.
Stream connection bookkeeping is infrastructure, not a scenario-state mutation.

`simulator/domain` holds states/events and transition functions;
`simulator/application/commands` and `/queries` own use cases;
`simulator/ports` declares state-owner, snapshot-reader, clock and validation
interfaces; `simulator/adapters` implements in-memory state, process execution and
transport. HTTP/SSE adapters perform serialization/authentication then invoke the
matching application handler. They cannot mutate the state store directly.

Use one in-memory model with immutable read snapshots at a committed command
sequence. No separate read database, event sourcing, distributed broker, or eventual
consistency is introduced. Event history is a bounded delivery log, not a durable
source of truth. Query snapshots are captured under the owner lock and serialized
after releasing it. Command receipt and protocol outcomes remain separate.

### Boundary acceptance tests

- Application/domain/ports do not import XML, HTTP, database or concrete runtime
  adapters; dependency-direction tests enforce this at source level.
- A fake parser/schema adapter can replace concrete implementations without changing
  application or CLI behavior. Controlled adapter errors yield the same result shape.
- Future command tests assert state changes and idempotent retry; query tests assert
  unchanged state/generation/clock and no expiry extension after repeated reads.
- Future read snapshots represent one command sequence; concurrent writes cannot
  expose half-applied transitions or mutable store references.
- Contract/schema changes require versioning and migration tests. Module separation
  permits replacement behind compatible contracts, not arbitrary breaking changes.

### Phase 1 execution scope clarification

The first isolated runner is synchronous and one-shot: one child per call, bounded
job bytes/result size, a parent watchdog, and guaranteed cleanup. It is not a server
worker pool or global concurrency limiter; callers bound concurrency. Linux memory
caps are opt-in until measured there; unsupported hosts fail explicitly if a hard
cap is requested. Native-host tests must not be presented as Linux isolation evidence.
Later service adapters add the configured pool, queue/session quotas and lifecycle
from ADR-004. No caches in Phase 1 means no unbounded compiled-schema cache.

### Phase 1 review clarification — November 18, 2026

The parser/schema port uses `ParsedMessage`, a frozen byte DTO, rather than a
concrete parser's private tree. Concrete adapters may share private XML-security
primitives, but do not import one another. Schema validation rechecks the DTO
before constructing its own private tree. Result objects still contain no raw XML.

The isolated runner prepares a size-bounded trusted workload in shared memory;
large data is not written through spawn's synchronous bootstrap pipe. Its worker
deadline covers child startup/imports, compilation and validation after bounded
parent preparation. The 8 MiB execution-transfer cap is separate from configurable
message limits; oversized transfers fail before serialization. The shared workload
uses an internally produced trusted-object codec, never an external pickle input.
Memory limits are installed after interpreter bootstrap and before workload decode;
they are not OS sandbox guarantees for the interpreter's initial imports.

Parent-side policy metadata records the configured policy even when the caller
supplies a mismatched digest; the submitted digest remains in the context. Worker
results must match the request's context, scope, profile/policy, exclusions and
version metadata. Runtime allocation errors are controlled, without native details.


## Phase 2 implementation decisions — 2026-11-18

ADR-008 refines the Phase 2 implementation without changing generic-only scope:

- Official generic XSDs and their full license/provenance manifest reside in an
  independently versioned `fednow-iso20022-schemas` distribution. SDK pins 1.0.0;
  upgrades require explicit source/hash/permission review and test evidence.
- Profiles identify an exact message version; manifest, assets, policy/rule versions
  and exclusions contribute to immutable snapshot identity. Runtime input-limit
  policy remains separately pinned in validation context.
- Initial POSIX administrator store has atomic activation, pinned immutable objects,
  bounded reads and no cache or automatic garbage collection. Existing snapshots
  are retained. Reference-counted eviction is deferred until a bounded service cache
  exists; this local implementation makes no service quota or crash-durability claim.
- Builders cover one transfer or one transaction status report, with explicit IDs,
  time, Decimal and status fields. They use domain DTOs and a schema-validator port.
  They do not infer acceptance or settlement. External code-list membership and
  simulator status mappings remain disabled pending separate semantic sources.
- CI builds both distributions and tests installed wheels outside the checkout.
  Exact official bytes, independent fixtures, negative and semantic mutations,
  activation/tampering and package isolation form the Phase 2 regression evidence.

### Phase 2 review gate — 2026-11-21

The six findings in `docs/reviews/phase-2-adversarial-review.md` are fixed with
regressions: builder text preservation, supported release/rule/policy gating,
compilation before activation, publish-once snapshot files, stable store roots and
structured CLI configuration failures. Schema release 1.0.0 bytes and metadata
remain unchanged. Fresh installed-wheel checks now include builders and snapshots.
Phase 3 is not started; existing service isolation and Linux evidence gates remain.

## Phase 3 implementation decisions — 2026-11-21

ADR-009 records the concrete local implementation. A separate simulator distribution
uses command handlers and an immutable SnapshotReader port, one in-memory state owner,
and two disposable child slots. A restricted standard-library HTTP/1.1 adapter is
loopback-only; this creates no ASGI deployment or SDK server dependency. XML compilation,
parsing, field extraction and synthetic serialization all run inside the child budget.
The combined five-second budget is stricter than the initial separate compilation
window; there is no compiled cache. Eight bounded transport connections supplement
the v3 session/queue/replay limits. Copy-aware admission can reject below the XML cap.

The supported ACCP/RJCT exercise subset was checked against ISO's August 2026 external
code-set archive; provenance is packaged with the simulator without changing the
schema distribution. Receiver outcomes require actual correlated external responses.
Domain conventions, HTTP contracts, receipt retention/tombstones, administrator-only
profile installation, snapshot revisions and native-platform limitations are documented
in docs/phase-3.md and ADR-009. Linux resource-cap tests remain a release gate until
executed on Linux; local native testing must not be presented as that evidence.

## Phase 4 documentation and release preparation — 2026-11-28

The installation guide separates SDK-only and simulator wheel environments; bank
engineering onboarding describes application-owned durable state and the distinct
path to authorized FedNow work. API, generated capabilities, security reporting,
changelog and a track-specific release checklist record supported behavior and exclusions.
Capability generation is checked against the manifest, with runtime consistency tests.
The simulator wheel now carries its original-code MIT license; schema bytes/releases
are unchanged. Package candidates remain unpublished and publication requires approval.

Phase 3 Ubuntu CI at 855dee4 has now passed on Python 3.12.16 and 3.13.18, including
the cap tests and installed launcher. This supersedes that baseline's earlier pending
Ubuntu status, not the intended-container requirement. Final Phase 4 Linux checks
and container-specific evidence remain pending. See docs/verification.md for exact
commit/platform scope and docs/reviews/phase-4-adversarial-review.md for review results.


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
