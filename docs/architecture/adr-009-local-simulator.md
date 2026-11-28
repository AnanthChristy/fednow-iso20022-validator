# ADR-009: Local simulator execution and transport

Adopted 2026-11-21 for Phase 3. This implements ADR-003 and ADR-007 with the following
concrete choices. None authorizes hosted deployment or FedNow connectivity.

## Package and CQRS boundaries

`fednow-simulator` is a separate workspace distribution depending on the SDK. The
SDK has no simulator, HTTP or database runtime dependency. The simulator uses
standard-library asyncio and a deliberately restricted HTTP/1.1 adapter, rather
than adding a general ASGI deployment surface. One supported launcher owns state.

Domain modules hold frozen commands, worker results, read snapshots, internal state
values and pure scenario conventions. Application commands operate under one
StateOwner transaction. Queries use a separate SnapshotReader port returning only
frozen domain snapshots, never mutable state or a command handler. The owner copies
state under its lock; query JSON serialization happens after the lock is released.
Views expose revision, admitted command sequence and completed/cancelled command
sequence separately. Pending work is explicitly visible, never disguised as completed.

Adapters implement memory ownership, process supervision and HTTP/SSE. Only the
composition root connects concrete adapters and SDK profiles. Boundary tests prohibit
concrete transport/XML/process imports in domain/application/ports and prohibit query
access to owner transactions. Standalone clients use their own XML and HTTP code.

## Children, retention and admission

Two process slots run disposable spawned children, one job each. A five-second
watchdog includes child startup/import, schema compilation, parsing, extraction and
synthetic serialization after bounded parent preparation. Children never own sessions.
There is no compiled-schema cache, no persistent child state and no external resolver.
This deliberately uses a stricter combined five-second budget instead of a separate
30-second compilation window from the initial defaults. There is no automatic retry.

Linux workers request a 512 MiB RLIMIT_AS ceiling before decoding work. Other hosts
require an explicit development opt-out; no equivalent memory guarantee is claimed.
Cancellation signals the watchdog; a cancelled coroutine does not release its slot
until the underlying child has been reaped. Reset/delete cancel queued work, mark
outcomes, and discard stale completions by generation. Shutdown closes admissions and
streams, signals work cancellation and waits at most five seconds under the supported
process adapter. Interpreter bootstrap before the cap remains outside hostile XML
processing; this is not a hostile-code sandbox.

Default v3 session/key/event/queue limits remain. Logical retention accounting includes
pinned schemas (conservatively counted per session), replay, response bytes, receipt/run
metadata, and four-copy headroom for queued XML plus serialized schemas and bounded
worker output. Reservations may reject a body smaller than the standalone 1 MiB XML
limit. This is bounded application accounting, not an exact Python RSS measurement.
Transport separately permits eight concurrent connections, at most two streams per
session, 16 KiB headers and 2 MiB JSON bodies. Read/write deadlines bound slow clients.

Receipts are never evicted before expiry. Deleted sessions keep bounded receipt
records until expiry (and continue counting toward session quotas); reads return 404.
Expired sessions reject retries immediately even while a cancelled child is finishing.
Metadata and cancellation results survive reset at session scope. No data survives
process restart; retained in-memory data is not securely erased.

## Transport and credential boundary

Supported bind address is exactly 127.0.0.1. Host must equal that address and the
listening port. Origin is rejected. Proxy headers are ignored. No CORS, TLS, remote
mode, profile upload or ASGI multi-worker launcher exists. WEB_CONCURRENCY and
--workers must be one. Credentials are opaque random bearer tokens provisioned in
an owner-only regular file; logs never contain tokens or XML. All routes except
minimal /health require Authorization, including SSE and control-plane queries.

The adapter accepts one HTTP/1.1 request per connection. POST/DELETE require an
uncompressed application/json body with Content-Length. It rejects duplicate headers
or JSON keys, Transfer-Encoding, Content-Encoding and Expect; no chunking, upgrade,
keep-alive or pipelining is supported. Excess connections get an immediate 429;
other admission quotas return 429 with Retry-After. This is a local development
protocol subset, not a general-purpose internet HTTP server.

## Generic scenario semantics

Independent transcripts were recorded before the engine. The generic subset uses
pacs.008.001.08 and pacs.002.001.10. ISO's August 2026 external-code-set archive was
checked for ACCP and RJCT; exact source hashes and selection are packaged separately
as simulator provenance, without changing schema package 1.0.0. Full code-list
membership is not implemented. ACCP denotes successful technical/customer-profile
checks; RJCT denotes rejection. The simulator treats them only as synthetic exercise
acceptance/rejection, never as FedNow acceptance, finality or settlement.

Receiver responses must be single-transaction reports with one original group,
original message ID/name and end-to-end ID, and a transaction-level status. Conflicting
group/transaction-original references and unsupported statuses fail explicitly.
A real external response drives the receiver result. Sender decisions are simulated.

Run deadlines are 30 virtual seconds, delayed responses are five seconds, and the
equal-time exercise places deadline before response. Participant loss hides the XML
response and truth from participant events; the separate owner-only outcome route
can inspect simulator truth. Protocol duplicate IDs are scoped to a run. A run is
single-transfer; a second distinct transfer cannot replace it. Start another run
only after the active run ends. Registration labels are identities for the exercise,
not routing numbers or live participant registrations.

An administrator-only composition hook validates replacement profiles in children
before atomic installation. Existing sessions retain their tuple, exact retries
remain answerable and capabilities describe only the configuration for new sessions.
There is no network installation route or arbitrary rule execution.
