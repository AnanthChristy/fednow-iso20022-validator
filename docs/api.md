# API and integration contracts

## SDK contracts

| Entry point | Contract |
| --- | --- |
| `api.validate(content, profile, context, limits=...)` | Immutable bytes to ValidationResult; embedded limits only |
| `runtime.isolated.validate_isolated(...)` | Same semantics with a one-shot child watchdog; call under a main guard in scripts |
| `profiles.generic.generic_profile(message_id)` | Explicit pacs.008.001.08 or pacs.002.001.10 snapshot; no fallback |
| `builders.generic.GenericMessageBuilder(validator).build(dto, profile)` | Typed CreditTransfer or TransactionStatus, matching reviewed profile contract, XSD-checked bytes |
| `profiles.store.SnapshotStore` | POSIX administrator-only stage/load/activate/current; no network upload |

Imports are under `fednow_iso20022`. A complete SDK-only example is
[examples/sdk_quickstart.py](../examples/sdk_quickstart.py). Decimal input avoids
float conversion; timestamps and IDs are caller-supplied. Profiles retain immutable
schema bytes and provenance/rule/policy identities. Reconfiguration affects future
loads; retain the existing object for in-flight work. Hashes check integrity, not
the authenticity of a malicious administrator or compromised installed code.

Result outcomes, in precedence order: required failure -> `invalid`; required
execution error -> `error`; required unavailable check -> `incomplete`; applicable
required checks passing -> `valid_for_scope`. No required checks produces `error`;
only not-applicable required checks produces `incomplete`. A Check carries a status,
code and requirement level. Results include scope, digests, context, checks,
exclusions, warnings and SDK/rule versions. Raw XML and native errors are omitted.
The generic profile excludes signatures, business usage rules, full code-list
membership, screening, history/reachability and settlement.

`fednow-validate` emits JSON; exits 0 for valid-for-scope, 1 otherwise, 2 for usage
errors. A profile-loading failure is a smaller configuration-error object with
code SCHEMA_CONFIGURATION and no invented profile digest. `fednow-demo` uses only
the illustrative legacy schema and explicitly labels its output.

## Simulator HTTP contracts

The implemented route/body table is maintained in [Phase 3 API documentation](phase-3.md#json-api).
This is a local development API, not a standalone validation HTTP API or a FedNow API.

Use HTTP/1.1 to 127.0.0.1, exact Host including port, bearer Authorization for every
non-health route, uncompressed JSON and Content-Length for POST/DELETE. Origin,
chunking, duplicate headers/JSON keys and query tokens are rejected. No TLS, remote
bind, CORS, persistent HTTP connections or ASGI multi-worker mode is supported.

A 202 receipt confirms bounded in-memory admission, not command completion, durable
acceptance or payment execution. Poll evidence for the command's outcome; status
exposes admitted and completed/cancelled sequence separately. Errors use a controlled
`error` string: 400 malformed requests/cursors, 401 missing/invalid authorization,
403 local-boundary violations, 404 absent or unauthorized sessions, 409 generation,
idempotency or pending-work conflicts, 410 replay gaps, 413 request-size failures,
429 quota rejections with Retry-After, and 503 stopping. Framing errors can occur
before authorization; no session data is disclosed by them.

Retries must preserve the key, generation and exact XML bytes/normalized metadata.
Same-key changed content is 409. Reset increments the generation but retains the
old receipt: retry using the original old generation, not a newly edited command.
Read status to learn the new generation. New keys with a repeated protocol ID reach
the run's duplicate logic. Session expiry invalidates all receipts; restart loses all
state. Delete retains a bounded receipt tombstone until expiry and still counts
against session quota. No exactly-once delivery or durable retry is promised.

Use Authorization and Last-Event-ID for SSE; polling uses the same participant log.
A cursor carries boot/session/generation/sequence. Ownership is checked before cursor
details. Clients must deduplicate event IDs and check generation. Reset/expiry/gaps
close streams, but an already captured in-flight batch cannot be revoked. Control
outcome/evidence routes are simulator-only and must not be treated as participant
network messages. See [ADR-009](architecture/adr-009-local-simulator.md) for limits.
