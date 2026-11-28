"""Thin local CLI adapter; validation logic lives in application services."""

import argparse

from .demo import evaluate_demo
from .domain.models import Outcome


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Local illustrative XML validation demo")
    parser.add_argument("xml_path", help="Path to a demo XML file")
    parser.add_argument(
        "--json", action="store_true", help="Emit structured scoped validation result"
    )
    parser.add_argument("--isolated", action="store_true", help="Use a one-shot child watchdog")
    args = parser.parse_args(argv)
    result = evaluate_demo(args.xml_path, isolated=args.isolated)
    if args.json:
        print(result.to_json())
    else:
        print("DEMO ONLY: illustrative schema; no FedNow or ISO conformance claim.")
        if result.outcome == Outcome.VALID:
            print("Demo schema validation passed. No payment was sent or settled.")
        else:
            print("Demo validation failed: input unavailable, unsupported, or invalid.")
    # Preserve legacy non-success behavior; JSON carries richer status distinctions.
    return 0 if result.outcome == Outcome.VALID else 1
