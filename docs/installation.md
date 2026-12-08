# Installation and reproducible quickstarts

These instructions build unpublished local distributions. There is no package-index
release to install by name. Use Python 3.12 and uv 0.12.19 for the documented path.
The lockfile fixes dependencies; record your checked-out commit with `git rev-parse HEAD`.
Linux and native macOS are the documented environments. Windows is not verified;
profile-store and credential-file operations use POSIX facilities.

## Build from the reviewed checkout

Run from the repository root. Install the pinned build tool in a dedicated environment:

```sh
python3.12 -m venv /tmp/fednow-build-tools
/tmp/fednow-build-tools/bin/python -m pip install uv==0.12.19
export PATH="/tmp/fednow-build-tools/bin:$PATH"
REPO_DIR="$(pwd)"
uv sync --locked --python 3.12
uv run --locked python scripts/generate_capabilities.py --check
uv build --all-packages --no-build-isolation
uv export --locked --no-dev --no-emit-workspace --no-hashes --output-file /tmp/fednow-runtime.txt
```

Use fresh temporary environment paths if these already exist. The source developer
workspace installs the simulator for tests. SDK isolation is verified using a
separate wheel environment below, not by inspecting that development workspace.
The runtime export fixes lxml's version; it is not an artifact hash-verification
manifest. Release artifacts require their own recorded SHA-256 checksums.

## Track A: SDK only

```sh
uv venv /tmp/fednow-sdk --python 3.12
uv pip install --python /tmp/fednow-sdk/bin/python -r /tmp/fednow-runtime.txt \
  "$REPO_DIR"/dist/fednow_iso20022-*.whl "$REPO_DIR"/dist/fednow_iso20022_schemas-*.whl
cd /tmp
/tmp/fednow-sdk/bin/fednow-validate --capabilities
/tmp/fednow-sdk/bin/fednow-validate "$REPO_DIR/tests/fixtures/generic/transfer.xml" \
  --profile pacs.008.001.08 --isolated
/tmp/fednow-sdk/bin/python "$REPO_DIR/examples/sdk_quickstart.py"
/tmp/fednow-sdk/bin/python "$REPO_DIR/scripts/check_installed.py" \
  "$REPO_DIR/data/samples/valid_payment.xml" "$REPO_DIR/tests/fixtures/generic/transfer.xml"
```

Successful generic results say `valid_for_scope` and `document-structure` with
explicit exclusions. No payment is sent. The SDK-only environment has neither the
simulator nor server/database frameworks. Do not install `dist/*.whl` for Track A:
that also selects the simulator wheel. No signatures or simulator are prerequisites.

## Track B: local simulator

In the same shell, retain REPO_DIR from the build step:

```sh
uv venv /tmp/fednow-simulator --python 3.12
uv pip install --python /tmp/fednow-simulator/bin/python -r /tmp/fednow-runtime.txt \
  "$REPO_DIR"/dist/fednow_iso20022-*.whl "$REPO_DIR"/dist/fednow_iso20022_schemas-*.whl \
  "$REPO_DIR"/dist/fednow_simulator-*.whl
/tmp/fednow-simulator/bin/fednow-simulator init --credentials /tmp/fednow-credentials.json
```

The initializer refuses to overwrite an existing credential file. Keep it owner-only;
do not commit it, put tokens in URLs, or paste credentials into bug reports.

Start the server in one terminal:

```sh
# Linux: the child memory cap is enabled.
/tmp/fednow-simulator/bin/fednow-simulator serve --credentials /tmp/fednow-credentials.json
# Native macOS development: use this alternative command, with an explicit weaker-isolation mode.
/tmp/fednow-simulator/bin/fednow-simulator serve --credentials /tmp/fednow-credentials.json --development-no-memory-cap
```

Run only one of those alternatives. In a second terminal, set REPO_DIR to the same
absolute checkout path, then run the independent clients:

```sh
/tmp/fednow-simulator/bin/python "$REPO_DIR/examples/simulator/sender.py" \
  --credentials /tmp/fednow-credentials.json --stream
/tmp/fednow-simulator/bin/python "$REPO_DIR/examples/simulator/receiver.py" \
  --credentials /tmp/fednow-credentials.json --decision ACCP
/tmp/fednow-simulator/bin/python "$REPO_DIR/examples/simulator/receiver.py" \
  --credentials /tmp/fednow-credentials.json --decision RJCT --stream
```

Each client creates a session. The default quota is four per principal; rerunning
examples repeatedly eventually returns 429. Stop the server with Ctrl-C and restart
to discard all exercise state, or wait for expiry. Deleted sessions still count
until expiry because their retry receipts are retained. Restart is not durable recovery.

For an automated clean-environment check, stop the manual server and run:

```sh
/tmp/fednow-simulator/bin/python "$REPO_DIR/scripts/check_simulator_installed.py" \
  "$REPO_DIR/examples/simulator"
```

The check provisions temporary credentials, selects a free loopback port, drives
both roles and shuts down. On Linux it uses the cap; on macOS it opts out explicitly.
See [verification evidence](verification.md) for what has actually been tested.
