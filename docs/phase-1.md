# Phase 1 — structural validation foundation

Implemented November 17, 2026 against ADR-007. Only the illustrative demo profile
is bundled. This is not an authoritative ISO/FedNow implementation.

## Public entry points

- `fednow_iso20022.api.validate(content, profile, context, limits=...)`: synchronous
  embedded validation; no hard CPU/memory ceiling.
- `fednow_iso20022.runtime.isolated.validate_isolated(...)`: one-shot spawned child
  with watchdog and bounded shared result buffer; optional Linux address-space cap.
- `ValidationContext`, `Evidence`, `Limits`, `ProfileSnapshot`, and `SchemaAsset`
  in `domain.models`: frozen values with typed statuses and explicit scope.
- `ValidationService` in `application.validation`: accepts `MessageParser` and
  `SchemaValidator` ports. Concrete adapters are wired only in `api.py`.
- `demo_profile()`: returns the explicitly illustrative trusted bundled snapshot.
- `fednow-demo FILE --json [--isolated]`: thin presentation/file-input adapter.

Configuration constructors raise controlled ValueError messages for invalid
trusted configuration. XML processing produces structured Check values. No native
exception strings are copied into results. Caller-supplied context remains visible
in the result and is not independently verified; do not put secrets in identifiers.

## Implemented behavior

Frozen context binds profile and input-policy digests. Evaluation timestamps are
normalized to UTC. Missing required time is incomplete, known required failures
are invalid, execution/configuration failures are errors, and all required passes
are valid only for the named scope. Every result lists unsupported claims.
The optional evaluation-time requirement checks availability only, not a sourced
FedNow temporal rule. Stateful evidence and signatures are not evaluated.

Encoding-aware streaming preflight rejects DTDs and caps input bytes, depth,
element count, per-element accumulated text, and attribute count before building
an lxml tree. Text accumulation is conservative across text chunks and child
boundaries; it is a local policy, not an ISO rule. UTF-8 and UTF-16 are supported.
The original bytes remain unchanged and the private tree is never returned.

The schema adapter validates a bounded snapshot of up to 16 assets / 4 MiB total.
Each asset is hash-checked at construction. Only exact logical asset names resolve;
absolute paths, URI imports, traversal, unknown dependencies, and DTD-bearing
schemas fail. The resolver never falls back to filesystem/network access. A hash
is not trust approval: only administrators should construct/install profiles.
No schema cache or runtime code/plugin loader is implemented.

The isolated runner includes compilation, parsing, and validation inside its
watchdog. It prechecks admission, uses a fixed 64 KiB result buffer rather than an
unbounded stream, terminates/kills and reaps failures, and starts clean on the next
call. It does not implement the future server pool, global quotas, or a sandbox
against malicious trusted Python code. Native parser callbacks do not constitute
hard in-process resource ceilings. Job startup/cleanup overhead is not an SLA.

## Verification and remaining gates

The suite covers result precedence, immutable contexts, dependency directions,
replaceable adapters, XML limits/encodings/DTDs, schema include allowlists and
external-resolution denial, safe error output, SDK/CLI/isolated parity, worker
crash/timeout/cleanup, bad worker output, and recovery. A Linux-only address-space
limit test exists; native macOS runs skip it. GitHub CI must run before Linux and
Python 3.13 behavior can be claimed verified.

No HTTP parity is claimed because the HTTP service does not exist. The simulator's
CQRS handlers, snapshot readers, command queue, idempotency and authorization are
design-only. No signature verifier, production rule engine, full profile lifecycle
registry, atomic on-disk profile activation, or official generic schema inventory
is implemented. Those remain separate later gates under v3.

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
