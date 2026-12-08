# Capability reference

Generated from capabilities.json. Regenerate with `python scripts/generate_capabilities.py`; CI rejects stale output.

Implemented means code is present, not certification or release approval. See [verification evidence](verification.md) and the [release checklist](release-checklist.md).

| Capability | Status | Enabled | Scope / boundary |
| --- | --- | --- | --- |
| legacy-demo-validation | implemented | true | illustrative-schema-only |
| mock-screening-example | implemented | true | synthetic-substring-example |
| validation-context-contract | implemented | true | generic/demo structure; embedded limits are not hard isolation |
| bounded-parser | implemented | true | generic/demo structure; embedded limits are not hard isolation |
| generic-credit-transfer-v1 | implemented | true | unsigned generic XSD structure; no external code membership or FedNow conformance |
| asynchronous-simulator | implemented | true | Phase 4 Ubuntu CI verified at a86362e; Docker/Linux amd64 reference passed at e8bfc3e; see docs/verification.md |
| signature-verification | planned | false | Not implemented |
| signing | planned | false | Not implemented |
| validation-http | planned | false | Not implemented |
| fednow-connector | planned | false | Not implemented |
| one-shot-isolated-runner | implemented | true | wall watchdog; Phase 4 Ubuntu memory-cap tests passed at a86362e; Docker/Linux amd64 reference passed at e8bfc3e |

Generic message versions: `pacs.008.001.08`, `pacs.002.001.10`.

Schema distribution: `fednow-iso20022-schemas==1.0.0`.

No capability authorizes payment submission, settlement or FedNow conformance. The local simulator is a separate package; its HTTP routes are not a FedNow API.
