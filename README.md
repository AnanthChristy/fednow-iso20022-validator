# FedNow integration toolkit — Phase 1 structural foundation

This repository contains an early modular XML-validation SDK and a planned local
asynchronous simulator. **Today it only validates XML against an illustrative
legacy schema.** It does not establish ISO 20022 or FedNow conformance, perform
OFAC/AML screening, send payments, record audit events, or settle funds.

The bundled schema is not an official ISO or FedNow schema. Even the legacy file
named `valid_payment.xml` is only valid against this demo schema. Use synthetic
local files only; embedded calls have input/structure limits but no hard CPU/memory guarantee.

## Run the demo

Requires Python 3.12 or later. From the repository:

```sh
python -m pip install -r requirements.txt
python main.py data/samples/valid_payment.xml
# Equivalent installed command:
fednow-demo data/samples/valid_payment.xml
```

Successful output:

```text
DEMO ONLY: illustrative schema; no FedNow or ISO conformance claim.
Demo schema validation passed. No payment was sent or settled.
```

Exit status is 0 for a demo pass, 1 for unavailable/invalid input, and 2 for CLI
usage errors. The CLI never prints input values or native parser errors.

## Mock screening example

```sh
python examples/mock_screening.py data/samples/valid_payment.xml
```

This separate synthetic substring example returns clear, potential_match,
incomplete, or unavailable. A missing participant cannot pass. These outcomes
are not sanctions decisions; no live lists or banking systems are contacted.
The former `src/validator.py` and `src/compliance.py` imports are retired; only
the documented `main.py` invocation is retained for compatibility.

## Development

```sh
uv sync --locked
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked pytest
uv build --no-build-isolation
```

`uv.lock` pins development/runtime resolution. The SDK scaffold depends only on
lxml; server and database frameworks are not runtime dependencies. CI tests
Python 3.12 and 3.13, lint, source tests, wheel installation outside the checkout,
and absence of server/database dependencies. These are development checks, not
FedNow certification.

## Design and capability status

- [Implementation plan v3](docs/implementation-plan-v3.md)
- [Architecture decisions](docs/architecture/README.md)
- [Initial threat model](docs/security/threat-model.md)
- [Machine-readable capabilities](capabilities.json)
- [Artifact verification inventory](docs/artifact-inventory.md)

Phase 1 implements the structural validation-result contract, bounded parser
preflight, bundle-only schema resolver and one-shot isolated runner. Generic ISO
profiles, signatures, simulator, HTTP service, and connector remain unimplemented.
Generic schema artifacts and redistribution evidence must be verified before
profile implementation. Exact FedNow behavior requires authorized current
specifications and a partner environment.

Original project code remains MIT licensed. Third-party schemas are not included
or relicensed by this scaffold. Package publication and network deployment are
not part of Phase 0.

## Phase 1 usage and module boundaries

```sh
fednow-demo data/samples/valid_payment.xml --json
fednow-demo data/samples/valid_payment.xml --json --isolated
python examples/structured_validation.py data/samples/valid_payment.xml
```

The JSON result names its scope, profile/policy digests, normalized caller context,
check statuses, exclusions and overall outcome. Missing context cannot silently
pass. CLI exit codes remain compatible (0 success, 1 non-success, 2 usage error);
JSON distinguishes invalid, error and incomplete results.

[ADR-007](docs/architecture/adr-007-module-interfaces-cqrs.md) defines SDK ports and
future lightweight simulator CQRS. Domain and application modules do not import
XML libraries, HTTP frameworks, databases or concrete execution adapters. Parser
and schema adapters can be replaced through tested interfaces. No simulator CQRS
handlers are implemented yet.

The parser rejects DTDs and enforces byte, depth, element, text and attribute limits
before tree validation. Schema resolution uses only verified bytes supplied in an
administrator-trusted snapshot. No profile auto-download, arbitrary runtime code,
or external schema resolution occurs. The only bundled profile remains the
illustrative legacy demo; schema hashes do not establish trust or conformance.

The isolated runner starts one spawned child per call, bounds output, and terminates
and reaps timed-out workers. It is not a global concurrency limiter or server pool.
Call it under a main guard in scripts. An optional Linux address-space cap fails
explicitly on unsupported hosts; its Linux-specific regression test must pass on
Linux before claiming that platform guarantee. Native macOS validation verifies
watchdog/recovery behavior only. The embedded SDK provides no hard resource ceiling.
See [Phase 1 notes](docs/phase-1.md) for interfaces and outstanding gates.
