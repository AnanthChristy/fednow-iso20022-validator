# Local ISO exercise simulator

`fednow-simulator` 0.1.0 is an early local-development tool for synthetic generic ISO
20022 exercises. It depends on `fednow-iso20022==0.1.0` and its separately pinned
schema distribution. It is not a FedNow connector or certified onboarding service.

Use `fednow-simulator init --credentials /private/path/credentials.json` to create
private local credentials. Run `fednow-simulator serve --credentials
/private/path/credentials.json` on a supported Linux environment. Use `--help` for
options. It binds to loopback only and requires authentication. Native macOS use
requires the explicit `--development-no-memory-cap` opt-out and has weaker isolation.

The simulator is single-owner and in-memory. Restart loses all sessions, events and
receipts. Use synthetic inputs only. An admission receipt is not payment settlement
or a durable business outcome. There is no signing, screening, real-network delivery,
ledger, production persistence, SLA or payment processing capability.

See the [installation guide](https://github.com/AnanthChristy/fednow-iso20022-validator/blob/main/docs/installation.md),
[API guide](https://github.com/AnanthChristy/fednow-iso20022-validator/blob/main/docs/phase-3.md),
and [security policy](https://github.com/AnanthChristy/fednow-iso20022-validator/blob/main/SECURITY.md).
Original simulator code is MIT licensed; separately distributed ISO schema assets
retain their own third-party terms.
