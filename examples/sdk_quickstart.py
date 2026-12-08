"""SDK-only synthetic example; safe spawn entry point, no simulator dependency."""

from datetime import datetime, timezone
from decimal import Decimal

from fednow_iso20022.builders.generic import GenericMessageBuilder
from fednow_iso20022.domain.messages import CreditTransfer
from fednow_iso20022.domain.models import Limits, Outcome, ValidationContext
from fednow_iso20022.profiles.generic import generic_profile
from fednow_iso20022.runtime.isolated import validate_isolated
from fednow_iso20022.validation.schema import BundledSchemaValidator


def main():
    profile = generic_profile("pacs.008.001.08")
    transfer = CreditTransfer(
        "synthetic-transfer",
        datetime(2026, 11, 28, tzinfo=timezone.utc),
        "synthetic-e2e",
        Decimal("1.23"),
        "USD",
        "Synthetic Debtor",
        "TESTUS33XXX",
        "Synthetic Creditor",
        "DEMOUS44XXX",
        "CLRG",
        "SLEV",
    )
    # This trusted synthetic builder runs in-process. Untrusted validation runs in a child.
    xml = GenericMessageBuilder(BundledSchemaValidator()).build(transfer, profile)
    limits = Limits()
    result = validate_isolated(
        xml, profile, ValidationContext(profile.digest, limits.digest), limits=limits
    )
    print(result.to_json())
    return 0 if result.outcome == Outcome.VALID else 1


if __name__ == "__main__":
    raise SystemExit(main())
