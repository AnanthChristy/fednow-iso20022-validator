#!/usr/bin/env bash
set -euo pipefail
cd /opt/repo
python scripts/container_environment.py
uv run --locked --no-sync python scripts/generate_capabilities.py --check
uv run --locked --no-sync ruff check --no-cache .
uv run --locked --no-sync ruff format --check --no-cache .
uv run --locked --no-sync pytest -p no:cacheprovider -ra --junitxml=/evidence/tests.xml
python scripts/container_environment.py /evidence/tests.xml
sha256sum dist/* > /evidence/distributions.sha256
uv pip freeze --python .venv/bin/python > /evidence/dependencies.txt
uv venv /runtime/sdk --python /usr/local/bin/python
uv pip install --offline --no-index --find-links /opt/runtime-wheels --python /runtime/sdk/bin/python -r /opt/runtime-requirements.txt dist/fednow_iso20022-*.whl dist/fednow_iso20022_schemas-*.whl
uv venv /runtime/simulator --python /usr/local/bin/python
uv pip install --offline --no-index --find-links /opt/runtime-wheels --python /runtime/simulator/bin/python -r /opt/runtime-requirements.txt dist/*.whl
cd /tmp
/runtime/sdk/bin/python /opt/repo/scripts/check_installed.py /opt/repo/data/samples/valid_payment.xml /opt/repo/tests/fixtures/generic/transfer.xml
/runtime/sdk/bin/python /opt/repo/examples/sdk_quickstart.py
/runtime/simulator/bin/python /opt/repo/scripts/check_simulator_installed.py /opt/repo/examples/simulator

# Retain the exact wheels/sdists exercised by this candidate run.
mkdir -p /evidence/dist
cp /opt/repo/dist/* /evidence/dist/
python /opt/repo/scripts/check_release_artifacts.py /evidence/dist > /evidence/artifact-inspection.json
