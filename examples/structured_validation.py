"""SDK example using only the explicitly illustrative profile."""

import argparse
from pathlib import Path

from fednow_iso20022.domain.models import Limits, Outcome, ValidationContext
from fednow_iso20022.profiles.demo import demo_profile
from fednow_iso20022.runtime.isolated import validate_isolated


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("xml_path")
    args = parser.parse_args()
    limits = Limits()
    profile = demo_profile()
    context = ValidationContext(profile.digest, limits.digest)
    try:
        with Path(args.xml_path).open("rb") as stream:
            content = stream.read(limits.max_bytes + 1)
    except OSError:
        print("Local input unavailable")
        return 1
    result = validate_isolated(content, profile, context, limits=limits)
    print(result.to_json())
    return 0 if result.outcome == Outcome.VALID else 1


if __name__ == "__main__":
    raise SystemExit(main())
