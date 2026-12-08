# Generic ISO validation SDK and local simulator

This repository provides a modular SDK for unsigned generic ISO 20022 document
structure and a separate local simulator for application exercises. It does not
enroll banks in FedNow, certify conformance, screen parties, send payments or settle
funds. Package candidates are unpublished; Phase 4 prepares documentation and release
evidence, not a production release.

| Start here | Purpose |
| --- | --- |
| [Installation and quickstarts](docs/installation.md) | Build local artifacts; install SDK-only or simulator environments |
| [Bank engineering onboarding](docs/onboarding.md) | Integrate validation into your own state management and plan authorized rail work |
| [API contracts](docs/api.md) | SDK results, builders, snapshots and local HTTP/SSE behavior |
| [Generated capabilities](docs/capabilities.md) | Implemented versus planned features and exclusions |
| [Verification evidence](docs/verification.md) | Exact tested versions, successful Phase 3 CI and remaining Linux gates |
| [Release checklist](docs/release-checklist.md) | Independent Track A/B gates; no automatic publication |

The SDK supports generic `pacs.008.001.08` and `pacs.002.001.10`. Official unchanged
XSDs live in the independently versioned [schema package](packages/iso-schemas/README.md),
pinned by the SDK. The original illustrative schema remains available as `fednow-demo`;
its sample is not an official ISO message. Full code-list membership, ISO/FedNow business
rules, signatures, screening, historical checks, reachability and settlement are excluded.

The simulator supports sender and receiver exercises using actual external client
responses, virtual time, retry/replay and bounded child validation. It is loopback-only,
single-owner, in-memory and generic. Project accepted/rejected/unknown outcomes are not
network or settlement evidence. See [Phase 3 details](docs/phase-3.md) for its restricted
HTTP contract and approximations. Standalone validation HTTP, signing and a FedNow
connector remain unimplemented.

## Develop and verify

Requires Python 3.12+; follow the documented tested-platform scope. From the checkout:

```sh
uv sync --locked
uv run --locked python scripts/generate_capabilities.py --check
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked pytest -q -rs
uv build --all-packages --no-build-isolation
```

`uv.lock` pins development resolution. The SDK runtime depends only on lxml and the
schema package; development tests additionally install the separate simulator.
Fresh wheel environments verify that boundary. [The SDK example](examples/sdk_quickstart.py)
uses explicit Decimal, IDs/time and profile/policy digests, with a main guard for spawn.

The generic CLI emits JSON and exits 0 only for `valid_for_scope`; 1 indicates a
non-success result and 2 a usage error. Embedded validation has no hard CPU/memory
ceiling. Linux memory caps and native-development opt-outs are distinct. Phase 4
Ubuntu Python 3.12/3.13 CI passed at a86362e. The selected Docker/Linux amd64 container reference also passed;
[container verification](docs/container-verification.md) defines the tested limits; [verification](docs/verification.md) records precise commit/platform scope.

## Design, compatibility and notices

- [Implementation plan v3](docs/implementation-plan-v3.md), [architecture decisions](docs/architecture/README.md)
- [Artifact inventory](docs/artifact-inventory.md), [machine-readable capabilities](capabilities.json)
- [Security policy](SECURITY.md), [threat model](docs/security/threat-model.md), [changelog](CHANGELOG.md)
- [Third-party notices](THIRD_PARTY_NOTICES.md), [original-code MIT license](LICENSE)

Original project code is MIT licensed; bundled schemas retain their own third-party
terms and are not relicensed under MIT. Schema resources are never downloaded at
runtime. No arbitrary profile/rule upload endpoint exists.

`python main.py data/samples/valid_payment.xml` remains a demo-only compatibility
invocation after installation. The old src/validator.py and src/compliance.py imports
are retired. The separate mock-screening example is synthetic substring matching,
not a sanctions service. Passing repository checks does not authorize publication,
merging, deployment or a bank's production activation.
