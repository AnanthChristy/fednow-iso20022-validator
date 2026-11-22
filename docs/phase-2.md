# Phase 2: Generic profiles, builders and immutable snapshots

The SDK supports unsigned generic document structure for pacs.008.001.08 and
pacs.002.001.10. All official XSD assets live in the separate versioned schema
package; none are copied into the SDK wheel. See ADR-008 for upgrade and lifecycle
rules, and the artifact inventory for provenance and redistribution evidence.

```sh
uv sync --locked
uv run fednow-validate --capabilities
uv run fednow-validate tests/fixtures/generic/transfer.xml --profile pacs.008.001.08 --isolated
uv build --all-packages --no-build-isolation
```

Install both built wheels together outside the workspace. This project has not
been published to a package index. Pip source installs use requirements.txt, which
includes the local schema project. Generic CLI output is always structured JSON;
exit codes are 0 valid for scope, 1 invalid/error/incomplete, 2 usage error.

```python
from pathlib import Path
from fednow_iso20022.profiles.generic import generic_profile
from fednow_iso20022.profiles.store import SnapshotStore
from fednow_iso20022.validation.schema import BundledSchemaValidator

store = SnapshotStore(Path("local-profiles"), BundledSchemaValidator())
profile = generic_profile("pacs.008.001.08")
store.activate(store.stage(profile))
pinned = store.current()  # Keep this object for the request/session lifetime.
```

`GenericMessageBuilder(BundledSchemaValidator()).build(dto, pinned)` serializes
`CreditTransfer` or `TransactionStatus` from domain.messages. Inputs require explicit
IDs and timezone-aware creation times. Transfer amounts must be positive finite
Decimal values with at most 18 digits and 5 fractional digits; floats are rejected.
This is a deliberately smaller builder subset than the full XSD. Transfer builder
supports one transaction, names and BIC agents, explicit currency, charge bearer
and settlement method. Accounts, remittance, headers and signatures are not built.
Status builder copies explicit original references, one transaction status and an
optional proprietary reason. It never translates validation results to payment status.

Output is XSD-checked before return. Unsupported profile versions fail explicitly.
External status and currency membership are not checked by these XSDs; lexical
validity alone cannot establish an active currency, accepted payment or settlement.
`ZZZZ` can be structurally valid as a transaction status. The fixture uses `RJCT`
only as an explicit synthetic value, not a simulator outcome mapping.

Local store operations are POSIX administrator tools, not public upload APIs. They
use atomic file replacement and bounded verified reads, retain historical files,
and provide no automatic disk quota or cache eviction. Loaded bytes stay immutable
after activation changes or disk tampering. Embedded validation still has no hard
CPU/memory ceiling; the one-shot runner provides the existing watchdog boundary.

Phase 3/service guarantees, semantic status mappings and FedNow integration remain
separate implementation gates. Linux-specific resource-cap evidence requires Linux CI.

## Adversarial review corrections

[Phase 2 review](reviews/phase-2-adversarial-review.md) records six corrected issues
and regression evidence. Builder release/rule/policy compatibility is explicit;
XML text round-trips without carriage-return loss. The store captures its root
independently of later working-directory changes, requires a local POSIX filesystem
with hard-link support for publish-once snapshots, and recompiles before activation.

If the generic CLI cannot load a verified profile, it emits a minimal JSON object
with outcome `error`, code `SCHEMA_CONFIGURATION` and scope `document-structure`,
and returns 1. This configuration error has no profile digest or validation checks;
it is not a full ValidationResult. Both validation and capability discovery use it.
