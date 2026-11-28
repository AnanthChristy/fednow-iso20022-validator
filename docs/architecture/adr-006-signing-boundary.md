# ADR-006 — Verification and signing boundary

Baseline exposes no enabled sign operation. Optional verification has its own gate: vetted library, algorithm/transform allowlist, configured trusted keys, expected signed nodes, duplicate-ID/wrapping rejection, no external signature references, and consumption of exactly the verified content. Unsupported verification is never reported as successful authentication.

Future signing provider contract: select an opaque key reference from administrator-approved configuration; the provider retains private key material and performs the selected signature operation. The SDK does not serialize/export/store private keys or accept key bodies through an HTTP endpoint. No untrusted URI/key-reference resolution. Separate content canonicalization policy from provider operation; no bespoke cryptography.

Use a fake signer to test the boundary. Synthetic test keys are conspicuously labeled and never distributed as production credentials. Provider failure paths expose safe codes only. Production key-provider integration and exact signing algorithms require partner specifications and separate security evidence. HTTP validation has no signing endpoint and rejects unknown key-bearing request fields.


Status: adopted design; not an implemented capability.
