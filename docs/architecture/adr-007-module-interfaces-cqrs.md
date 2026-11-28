
# ADR-007 — SDK interfaces and lightweight simulator CQRS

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
