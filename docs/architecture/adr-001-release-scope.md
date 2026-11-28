# ADR-001 — Release scope and capability matrix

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


Status: adopted design; not an implemented capability.
