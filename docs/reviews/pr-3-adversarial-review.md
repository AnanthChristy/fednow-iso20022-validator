# PR #3 adversarial review — 2026-12-07

Reviewed base: c60ed42. Scope: container build inputs, runtime restrictions, evidence
integrity, watchdog/cap interaction, CI failure propagation and documented guarantees.

## Findings fixed

- **P2: container output could overwrite host evidence.** The whole evidence directory
  was writable in the container, including host-recorded identity/runtime files and
  the active host log. Mount only a dedicated UID-10001 output subdirectory; keep
  host records/logs outside it. Revalidate the JUnit acceptance gate on the host.
  This separates evidence origins; it does not make self-reported tests an attestation
  against malicious repository code.
- **P2: configured restrictions were incompletely verified.** Existing checks covered
  UID, cgroups and process security but not mounts, GID or network interfaces. Check
  read-only root, non-executable temporary storage, executable bounded runtime mount,
  GID and loopback-only interface set. Replace optimization-removable assertions
  with explicit errors. Negative tests reject weakened settings and invalid JUnit
  reports under `python -O`; required test identity includes module and name.
- **P2: watchdog and memory-cap evidence was separate.** Linux watchdog tests previously
  disabled memory caps. Enable the 512 MiB cap during SDK timeout/crash/recovery and
  simulator timeout/hostile-XML/recovery tests. Native development retains its explicit
  weaker memory semantics. Existing allocation-failure tests remain mandatory.
- **P2: local build context could include untracked sensitive files.** `.dockerignore`
  was a short denylist while the Dockerfile copied the entire context. Build from
  `git archive HEAD`, excluding untracked files and `.git`. Disable checkout credential
  persistence. Tracked files still require ordinary review; this is not secret scanning.

## Validation and limits

Added 15 negative acceptance-gate tests, including skipped/missing/duplicate/wrong-module
and failed required tests. Targeted local verification passed. Full host and restricted
container matrices run on the final review commit; exact results are attached to PR #3.
The prior successful container evidence remains commit-scoped and is not overwritten.

No SDK or simulator production behavior was changed. Build-time network and root are
confined to preparing the disposable verification image; runtime restrictions remain.
The evidence output mount is writable by the tested process, while host-generated
records are separate. Default seccomp mode is verified, not an immutable seccomp-policy
hash. CPU quota and memory limits do not establish an SLA or whole-container OOM recovery.

Remaining release gates: owner-confirmed private security-report channel, support/release
ownership, evidence retention and approval of exact release artifacts. Other deployment
configurations remain unverified. These are publication/deployment gates, not claims of
FedNow certification or reasons to silently weaken this reference runtime.
