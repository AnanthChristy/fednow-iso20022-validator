# Initial threat model — Phase 0

Status: design baseline, not a completed security audit. The shipped CLI is a
local illustrative demo for synthetic inputs; it is not a hardened service.

## Assets and boundaries

Assets: payment/participant data, profile integrity, private keys in future
providers, session state, and host CPU/memory/files/network. Boundaries: untrusted
XML into SDK, administrator-approved profile into resolver, future authenticated
client into simulator, worker process into state owner, and signer into key provider.

## Threats and controls

| Threat | Phase 0 state | Required gate |
| --- | --- | --- |
| False conformance or settlement claims | Corrected README/CLI; demo-only capability | Capability claims tested against manifest at each release |
| Empty screening passes | Separate example requires each transaction's parties | Tests for missing/blank/wrong-namespace participants |
| Parser error disclosure | Fixed safe CLI messages; no native errors | Sentinel tests across SDK/server logs and responses |
| Hostile XML/entity expansion | Basic parser flags and DTD rejection only | Phase 1 bounded bytes/structure, encoding tests and isolated runner |
| Schema SSRF/traversal/tampering | Only fixed bundled demo schema | Trusted resolver and immutable content-addressed profiles |
| CPU/memory denial of service | No hard limits claimed for embedded demo | Isolated worker budgets, quotas, termination/recovery tests |
| Cross-session access, Origin/Host abuse | No server exists | Local auth, owner checks, Origin/Host denial before server release |
| Replay/races and lost outcomes | No simulator exists | Idempotency, generation barriers, transcript/race tests |
| Key extraction/wrapping | No signing or verification exists | Provider boundary and independent signature evidence |
| Dependency/artifact compromise | Lockfile and read-only CI permissions | Review dependency updates, notices and source/hash inventory |

No real account data should be used in demo fixtures. Future simulator payloads
have distinct bounded retention from sanitized logs. A compromised local host
is outside the bearer-token protection boundary. Consult ADR-004 for numeric
development defaults and platform-specific guarantees to be measured.

## Phase 1 update

The structural SDK now has streaming preflight limits, immutable snapshot values,
bundle-only schema resolution, structured errors, and a one-shot isolated runner.
See [Phase 1 evidence and boundaries](../phase-1.md). These do not convert the
demo profile into an official schema or provide server/session isolation. Linux
memory-cap evidence remains pending execution on Linux; native watchdog tests
are not a substitute.
