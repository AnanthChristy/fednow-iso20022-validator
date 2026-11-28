# Bank engineering onboarding

This toolkit helps an engineering team evaluate generic ISO XML and exercise its
application locally. It does not enroll a bank in FedNow, connect to FedLine,
certify interoperability, operate a ledger, screen customers or settle payments.
Use synthetic data during these steps. Actual onboarding follows the Federal
Reserve's current materials and the institution's authorized integration arrangements.

## Choose an evaluation path

| Path | Use it for | Completion evidence |
| --- | --- | --- |
| Track A: SDK | Integrate scoped validation and a small message-builder subset | SDK-only installed example, negative fixtures, pinned profile/policy digests |
| Track B: simulator | Exercise sender or receiver application behavior | External client transcripts, correlation/retry/loss/reset tests |
| Future FedNow integration | Authorized connectivity and current rail-specific implementation | Institution/provider and Federal Reserve testing; not supplied by this project |

Track A does not depend on Track B or signatures. Track B does not depend on a
standalone validation HTTP wrapper, signing or a FedNow connector. Begin with the
[installation guide](installation.md), then use the [API guide](api.md) and
[capability reference](capabilities.md) to avoid assuming unfinished features exist.

## Integrate the SDK into bank-owned state management

1. Select an exact message profile and pin its digest for the request's lifetime.
   Keep the schema-package release and SDK version in your application's dependency
   review. A schema update is an explicit migration, not an automatic download.
2. Pass the original immutable XML bytes and a ValidationContext containing the
   matching profile/input-policy digests. Use the isolated runner for untrusted
   input and bound host-level concurrency; embedded validation has no hard CPU or
   memory ceiling. The builder example is an in-process trusted synthetic example.
3. Persist your application's validation decision with scope, exclusions, versions
   and digests. `valid_for_scope` means only the named checks passed. Keep invalid,
   incomplete and execution-error outcomes distinct; none proves settlement.
4. Keep business commands and queries behind your own application interfaces. Your
   application remains responsible for durable commands, authorization, business
   rules, balances, accounting, duplicate handling, reconciliation, retention and
   operational monitoring. The SDK does not own or mutate your database.
5. If integrating an outbox or workflow engine, design and test your own atomic
   business-state/outbox transition. Treat validation as evidence used by that
   workflow. Do not post ledger entries merely because XML passes validation.

Example boundary: a bank's command handler captures XML and a pinned profile,
requests validation, then decides what its own authorized workflow may do. Its
query handlers read its own durable state. A future network adapter would be a
separate reviewed integration. The simulator's ephemeral receipts are not a
replacement for that durable workflow or an invented FedNow API contract.

The builder supports one transfer with names and BIC agents, explicit Decimal,
IDs and timezone-aware time, or one transaction status report. It does not build
accounts, remittance, BAH/envelopes or signatures. Do not infer coverage of all
mandatory fields in a bank's selected rail profile from the generic XSD subset.

## Exercise application behavior with Track B

Register one application-under-test label and synthetic peer, select sender or
receiver, and record the returned boot/session/generation and pinned digests.
Labels are exercise identities, not routing numbers or participant registration.

For sender testing, submit your independently generated pacs.008. For receiver
testing, consume the injected transfer and send your application's own correlated
pacs.002. A receiver exercise must depend on the actual response, not an automatic
success triggered by validation. The supported response subset is ACCP/RJCT;
these are synthetic exercise outcomes, never FedNow finality or settlement.

Test acceptance, rejection, wrong correlation, malformed XML, transport retries,
protocol duplicates, delayed/lost responses, replay gaps, reset and restart. Keep
participant events separate from the simulator-only outcome/evidence routes.
A lost notification is unknown to the participant, not proof of rejection.
Virtual time must be advanced explicitly after pending work finishes; neither the
30-second exercise deadline nor the five-second delay is an official network timer.

Record client-side transitions and compare them with independently specified
expectations. Evidence exports omit raw XML; your own payload capture must follow
your institution's policies. Querying history does not acknowledge delivery or
extend expiry. Never transplant simulator idempotency or cursor semantics into a
real network integration without an authoritative protocol contract.

## Move from evaluation to authorized rail work

Maintain an institution-owned decision record for participation, connectivity,
service-provider responsibilities, settlement arrangements and operational ownership.
The Federal Reserve's [readiness guide](https://explore.fednow.org/resources/customer-readiness-guide.pdf)
and [onboarding overview](https://explore.fednow.org/resources/onboarding-process.pdf)
are official starting points; the [resource directory](https://www.frbservices.org/resources/financial-services/fednow-service-resources/)
links to implementation resources. Links checked on 2026-11-28; obtain the currently
applicable specifications through authorized channels before implementation.

Do not copy restricted specifications into this public repo. Obtain and separately
review current message rules, envelopes/security, connectivity, timers, testing
requirements and operational procedures. This repository's two generic message
versions are not a statement of current FedNow version requirements. Production
readiness requires institution/provider approvals and authoritative interoperability
evidence, not a passing local exercise or a checked release checklist here.
