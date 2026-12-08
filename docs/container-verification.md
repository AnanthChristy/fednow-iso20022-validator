# Docker/Linux amd64 reference verification

The selected reference is Docker with the runc runtime, Linux amd64, cgroup v2,
and Python 3.12/3.13 on Debian bookworm slim. This is a test environment for the SDK
and local simulator, not a production container image or a FedNow connector.

## Reproduce and retain evidence

The `container` job in [.github/workflows/ci.yml](../.github/workflows/ci.yml) runs
on pushes and pull requests. Its exact Docker commands also work on a Linux amd64
Docker host with cgroup v2. Set `RUNNER_TEMP` to a writable temporary directory and
substitute the selected Python version for the Actions matrix expression.

The build resolves the Python tag to a repository digest and passes that digest to
[the verification Dockerfile](../containers/verification/Dockerfile). Each run records
that digest; tags are deliberately refreshed for new runs, so retain the recorded
digest when reproducing an old result. The locally built image ID is also recorded.
The build context is `git archive HEAD`, so untracked credentials, local virtual
environments and checkout authentication metadata cannot enter through `COPY . .`.
Build-time downloads are allowed; execution has no external network. Runtime wheel
installation uses previously downloaded dependencies with offline/no-index flags.

The runtime uses UID/GID 10001, a read-only root filesystem, no Linux capabilities,
no-new-privileges and Docker's default seccomp filter. It has a 2 GiB aggregate memory
limit, no swap, a two-CPU quota, 128 PID limit, and a 1 GiB writable, non-executable `/tmp` tmpfs. A separate 512 MiB `/runtime`
tmpfs permits loading native libraries for the fresh installed Python environments.
Both tmpfs mounts consume the aggregate 2 GiB memory budget.
Only the dedicated container-output subdirectory is mounted writable; host-generated
SHA/image/runtime records and the captured log remain outside the mount. The host
revalidates the required JUnit test identities after exit. No host Docker socket,
credentials or user directories are mounted. Loopback remains available inside the
network namespace for the independent HTTP/SSE client exercises. The test harness
checks the effective cgroup, process-security, mount and network-interface settings
before running tests. Gates use explicit errors, so Python optimization cannot disable
them. Required test identities include module and name; missing, duplicate, skipped
or failed required tests are rejected. Watchdog tests enable the 512 MiB cap on Linux
and verify recovery while that cap is active.

The full suite covers bounded validation, hostile XML, quotas, authorization,
generation cancellation and recovery. JUnit results must show actual passes for
both memory-cap tests, both SDK/simulator watchdog tests, worker death recovery and
child-slot retention until reaping. A skip cannot close these gates. Separate fresh
SDK-only and simulator environments exercise real installed wheels and launcher.
The host checks successful exit and absence of a container OOM kill.

Download the `linux-container-3.12` and `linux-container-3.13` artifacts from the run.
They retain checkout SHA, base digest, built image ID, Docker/runtime/kernel details,
effective limits, dependencies, distribution hashes, JUnit results and execution logs.
Actions artifacts expire after 30 days: archive them before expiry for a release
record. The image itself is not published; rebuilding may change artifact bytes.

## Scope and remaining owner decisions

Per-child RLIMIT_AS remains 512 MiB in the dedicated cap tests and installed simulator.
The container's aggregate cgroup limit is a separate bound. Watchdogs terminate bounded
jobs; the two-CPU cgroup quota is not a per-payment CPU deadline or a service SLA.
This test does not deliberately OOM-kill the whole container or benchmark sustained
bank traffic. It is not a hostile-code sandbox claim or production operational approval.

Other architectures, Kubernetes/security policies, rootless Docker, different kernels,
images, resource limits or deployment configurations require their own evidence.
No additional runtime choice is required for this selected reference. Before a public
release, the owner must verify a private security-report channel, assign support and
release ownership, retain the evidence, and approve the exact release artifacts.
See [the release checklist](release-checklist.md) and [verification](verification.md).
