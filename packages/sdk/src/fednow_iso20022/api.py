"""Public composition root. Embedded calls have no hard CPU/memory guarantee."""

from .application.validation import ValidationService
from .domain.models import Limits, ProfileSnapshot, ValidationContext, ValidationResult
from .parsing.xml import SafeXmlParser
from .validation.schema import BundledSchemaValidator


def validate(
    content: bytes,
    profile: ProfileSnapshot,
    context: ValidationContext,
    *,
    limits: Limits = Limits(),
) -> ValidationResult:
    return ValidationService(SafeXmlParser(), BundledSchemaValidator(), limits).validate(
        content, profile, context
    )
