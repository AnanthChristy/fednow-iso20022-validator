# ADR-003 — Simulator protocol and state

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


Status: implemented for generic local exercises in Phase 3. ADR-009 records concrete
limits and supported transport; Linux cap evidence requires Linux CI.
