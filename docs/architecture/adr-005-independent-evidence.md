# ADR-005 — Independent evidence

Do not rely solely on validating simulator output with the same SDK that produced it.

- Obtain permitted independent golden XML fixtures with source/version provenance. Hand-authored expected values are reviewed directly against definitions, not generated from builders.
- Author scenario transcripts before engine code: input, role, ordering, expected correlation, project state, XML constraints, client visibility, and terminal/unknown outcome.
- Negative fixtures and property tests cover namespaces, field multiplicity, amount/scale, IDs, wrong-role/correlation, duplicates, and time boundaries.
- Mutation tests deliberately introduce builder/status-mapping errors and require tests to fail even when shared validator behavior would accept the output.
- Separate structural validation evidence from scenario behavior evidence. Generic scenarios use documented project expectations; FedNow claims require authoritative vectors/mappings later.
- Independent signature verifier evidence is mandatory before signature interoperability claims. No requirement for proprietary vectors to release the unsigned generic tracks.

Each evidence item records profile digest, implementation version, fixture provenance, expected outcome, command to reproduce, and pass/fail result. Replays normalize operational IDs only, not meaningful protocol differences.


Status: adopted design; not an implemented capability.
