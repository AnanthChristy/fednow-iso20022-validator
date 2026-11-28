# Security policy

This is an early local-development SDK and simulator, not a supported production
payment service. No production support lifetime or response SLA is promised.
The SDK's embedded calls have weaker resource isolation than the child runner.
The simulator supports only authenticated loopback use with synthetic exercises.
See [the threat model](docs/security/threat-model.md) and
[verification gates](docs/verification.md) for tested and unverified boundaries.

## Report a vulnerability

Use the repository's Security tab and **Report a vulnerability** if private reporting
is available to you. Availability has not been verified; this policy does not claim
that feature is enabled or invent a private security mailbox.

If no private channel is available, open only a minimal issue requesting a private
security contact. Include affected package/version and a broad category; do not post
exploit instructions, payloads, tokens, customer XML, private keys or restricted
specifications. Wait for the maintainer to establish a private channel before sending
sensitive details. The release checklist requires that channel to be verified before
public package release. Do not test against live banks or services without authorization.

A useful private report includes the affected commit/package/platform, synthetic
reproduction, expected/actual behavior, scope and a proposed mitigation if known.
Use placeholders for identifiers and remove native logs containing sensitive values.
This project cannot investigate or remediate an institution's live payment incidents;
use the institution's established incident-response channels for those.
