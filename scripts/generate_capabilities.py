"""Generate the public capability table from the repository manifest; --check for CI."""

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "docs/capabilities.md"


def render(manifest):
    lines = [
        "# Capability reference",
        "",
        "Generated from capabilities.json. Regenerate with "
        "`python scripts/generate_capabilities.py`; CI rejects stale output.",
        "",
        "Implemented means code is present, not certification or release approval. "
        "See [verification evidence](verification.md) and "
        "the [release checklist](release-checklist.md).",
        "",
        "| Capability | Status | Enabled | Scope / boundary |",
        "| --- | --- | --- | --- |",
    ]
    for entry in manifest["capabilities"]:
        if entry["status"] == "planned" and entry.get("enabled", False):
            raise ValueError("Planned capabilities cannot be enabled")
        scope = entry.get("scope", entry.get("readiness", "Not implemented"))
        values = [
            entry["id"],
            entry["status"],
            str(entry.get("enabled", entry["status"] == "implemented")).lower(),
            scope,
        ]
        lines.append(
            "| "
            + " | ".join(value.replace("|", "\\|").replace("\n", " ") for value in values)
            + " |"
        )
    target = manifest["generic_targets"]
    lines.extend(
        [
            "",
            "Generic message versions: "
            + ", ".join("`" + m + "`" for m in target["messages"])
            + ".",
            "",
            "Schema distribution: `" + target["schema_package"] + "`.",
            "",
            "No capability authorizes payment submission, settlement or FedNow conformance. "
            "The local simulator is a separate package; its HTTP routes are not a FedNow API.",
            "",
        ]
    )
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    content = render(json.loads((ROOT / "capabilities.json").read_text()))
    if args.check:
        if not TARGET.exists() or TARGET.read_text() != content:
            parser.exit(1, "Capability documentation is stale; regenerate it.\n")
    else:
        TARGET.write_text(content)


if __name__ == "__main__":
    main()
