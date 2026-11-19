# Profile artifact inventory

Phase 0 inventory only. Do not implement or advertise generic ISO/FedNow profiles
until the corresponding artifacts and use/distribution evidence are verified.

| Artifact | Status | Source to verify | Gate / owner |
| --- | --- | --- | --- |
| Legacy illustrative XSD/sample | Included as demo only; not ISO/FedNow | Existing repository baseline b4fe6b0 | Demo tests / implementing agent |
| pacs.008.001.08 | Not obtained or verified | Official ISO catalogue/archive | PR 4 / implementing agent |
| pacs.002.001.10 | Not obtained or verified | Official ISO catalogue/archive | PR 4 / implementing agent |
| Generic status mappings and golden fixtures | Not verified | Selected message definitions | PR 7 / implementing agent |
| FedNow BAH/envelope/rules/timers | Not obtained or verified | Authorized current FedNow specifications | Partner phase / maintainer and partner |
| Signature policy/vectors | Not selected or verified | Authorized policy and independent verifier | Optional verification track |

For each imported artifact record exact source URL/version, retrieval date,
checksum, applicable permissions/notices, verifier, permitted distribution,
fixture provenance, and rule-to-source-to-test evidence. Public access alone
is not distribution approval. Restricted assets stay outside wheels and logs.
Generic targets do not imply those versions are current FedNow versions.
