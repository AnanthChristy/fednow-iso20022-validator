# ADR-002 — Validation context and results

### 4.1 Input contract

`validate(message_bytes, profile_snapshot, context) -> ValidationResult`.

Immutable context contains: explicit UTC evaluation time for time-dependent checks, message direction and participant role when required, profile digest, policy/version digest, and optional caller-supplied evidence with source ID, observation time, and validity interval. No hidden current-time calls, network lookups, or mutable registry resolution during validation. The CLI may capture time once and include it in the returned context; the library requires callers to supply time when a selected check needs it.

Caller-supplied evidence is labeled as such, not independently verified. Reproducibility depends on pinned SDK/rule release, bytes, profile, policy, and context. SDK does not own historical duplicate detection, balances, participant reachability, screening, or settlement; the result lists these as excluded unless an explicit supported evidence check is selected.

Scope is explicit: `document-structure`, `generic-profile`, or a separately verified named integration profile. Callers choose a scope but cannot remove its mandatory checks. Selecting a weaker scope always changes the reported scope; it cannot inherit stronger claims.

### 4.2 Check and overall statuses

Each check returns ID, requirement level, status, safe error code/path, source/rule version, and missing prerequisite where relevant. Statuses: `pass`, `fail`, `unavailable`, `error`, `not_applicable`. Optional advisory failures are warnings; they are not hidden.

Overall precedence, evaluated from top to bottom:

| Condition | Overall result | Meaning |
| --- | --- | --- |
| Any required check conclusively fails | `invalid` | A known violation exists, even if other checks could not run |
| No required failure, but a required execution/configuration error occurred | `error` | Evaluation could not complete reliably |
| No above condition, but required context/capability/check is unavailable | `incomplete` | Required evidence or capability is missing |
| All applicable required checks pass | `valid_for_scope` | Valid only for the named scope and pinned policy |

`not_applicable` requires a profile-defined applicability rule; callers cannot use it to skip checks. Downstream checks blocked by a parsing failure are unavailable, while the parse failure makes the overall result invalid. Malformed XML is invalid; an unsupported encoding is incomplete unless forbidden by the selected policy; known byte/structure-limit violations are invalid under local input policy; worker exhaustion is an execution error. Unknown profile/configuration is error. A required missing signature fails; an unsupported required signature algorithm is unavailable; a conclusively invalid signature fails. Retain all check outcomes even when overall precedence selects one status.

Transport authentication/envelope failures may occur before any SDK result; document them separately. A successful HTTP validation call returns its result even when the document is invalid. No bare `valid: true` boolean.

Result includes SDK/rule version, profile and policy digests, selected scope, normalized context, excluded checks, warnings, and safe correlation ID. Raw XML and native parser error strings are never included in errors. No customer-value-derived XPath predicates.

### 4.3 Acceptance

Table-driven tests cover all status combinations, missing context, advisory failures, unsupported signatures, and applicability. SDK/CLI/HTTP have semantic parity. Same input/context/version yields identical semantic output; operational request IDs and durations are excluded from equality.


Status: adopted design; not an implemented capability.
