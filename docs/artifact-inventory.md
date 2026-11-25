# Profile artifact inventory — verified 2026-11-18

| Artifact | Status | Source / evidence |
| --- | --- | --- |
| Legacy illustrative XSD/sample | Demo only | Original repository baseline b4fe6b0 |
| pacs.008.001.08 | Official bytes verified, schema package 1.0.0 | [Official XSD](https://www.iso20022.org/sites/default/files/documents/messages/pacs/schemas/pacs.008.001.08.xsd) |
| pacs.002.001.10 | Official bytes verified, schema package 1.0.0 | [Official XSD](https://www.iso20022.org/sites/default/files/documents/messages/pacs/schemas/pacs.002.001.10.xsd) |
| Redistribution basis | Recorded for unchanged royalty-free distribution | [Third-party notices](../THIRD_PARTY_NOTICES.md), bundled full SWIFT terms |
| Generic golden fixtures | Independently hand-authored synthetic examples | [Fixture evidence](../tests/fixtures/generic/README.md) |
| Simulator ACCP/RJCT subset | Verified for generic exercises on 2026-11-21 | ISO August 2026 code-set archive; exact hashes in simulator data/status-source.json; no full code-list distribution |
| FedNow BAH/envelope/rules/timers | Not obtained or verified | Authorized current FedNow specifications required |
| Signature policy/vectors | Not selected | Independent verifier required |

SHA-256 of official bytes:

- pacs.008.001.08: `cf048155f70cacd03f1f1dfadf66cba8752be93c249c267351782fd6adb023f7`
- pacs.002.001.10: `d14da6304db5178b1afc7d8ed6cc6073e6e1a143fc79d9ba66d3246d4a654e90`

The schema package manifest also records retrieval date, source URLs, archive,
release and license hash. Verification by the implementing agent comprised primary
source review, byte hashing, XSD compilation and namespace checks. Public access
alone was not used as permission. These versions are generic targets, not a claim
about current FedNow versions. No official certification fixtures were obtained.
