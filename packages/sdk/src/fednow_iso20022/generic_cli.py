"""Explicit generic profile selection; no automatic fallback to the demo."""

import argparse
import json
from pathlib import Path

from fednow_iso20022_schemas import MESSAGE_IDS

from .api import validate
from .domain.models import Check, Code, Limits, Outcome, Status, ValidationContext, result_for
from .profiles.generic import generic_profile
from .runtime.isolated import validate_isolated


def main(argv=None):
    parser = argparse.ArgumentParser(description="Unsigned generic ISO document structure only")
    parser.add_argument("xml_path", nargs="?")
    parser.add_argument("--profile", choices=MESSAGE_IDS)
    parser.add_argument("--capabilities", action="store_true")
    parser.add_argument("--isolated", action="store_true")
    args = parser.parse_args(argv)
    if args.capabilities:
        print(
            json.dumps(
                {
                    "profiles": [
                        {
                            "message": name,
                            "digest": generic_profile(name).digest,
                            "scope": "document-structure",
                            "fednow_conformance": False,
                        }
                        for name in MESSAGE_IDS
                    ]
                }
            )
        )
        return 0
    if not args.xml_path or not args.profile:
        parser.error("xml_path and --profile are required")
    profile, limits = generic_profile(args.profile), Limits()
    context = ValidationContext(profile.digest, limits.digest)
    try:
        path = Path(args.xml_path)
        if not path.is_file():
            raise OSError
        with path.open("rb") as stream:
            content = stream.read(limits.max_bytes + 1)
    except (OSError, ValueError):
        result = result_for(
            profile,
            context,
            (Check("input", Status.ERROR, Code.INPUT_UNAVAILABLE),),
            policy_digest=limits.digest,
        )
    else:
        operation = validate_isolated if args.isolated else validate
        result = operation(content, profile, context, limits=limits)
    print(result.to_json())
    return 0 if result.outcome == Outcome.VALID else 1
