"""Stateless orchestration. Concrete XML/runtime adapters belong in the composition root."""

from ..domain.errors import ValidationFailure
from ..domain.models import (
    Check,
    Code,
    Limits,
    ProfileSnapshot,
    Status,
    ValidationContext,
    ValidationResult,
    result_for,
)
from ..ports import MessageParser, SchemaValidator


def admission_result(
    content: bytes, profile: ProfileSnapshot, context: ValidationContext, limits: Limits
) -> ValidationResult | None:
    """Shared cheap preconditions for embedded and isolated execution."""
    if context.profile_digest != profile.digest or context.policy_digest != limits.digest:
        return result_for(
            profile,
            context,
            (
                Check("context", Status.ERROR, Code.PROFILE_MISMATCH),
                Check("parse", Status.UNAVAILABLE, Code.CHECK_BLOCKED),
                Check("schema", Status.UNAVAILABLE, Code.CHECK_BLOCKED),
            ),
            policy_digest=limits.digest,
        )
    if len(profile.assets) > 16 or sum(len(a.content) for a in profile.assets) > 4 * 1024 * 1024:
        return result_for(
            profile,
            context,
            (Check("profile", Status.ERROR, Code.SCHEMA_CONFIGURATION),),
            policy_digest=limits.digest,
        )
    context_check = (
        Check("context", Status.UNAVAILABLE, Code.CONTEXT_MISSING)
        if profile.requires_evaluation_time and context.evaluation_time is None
        else Check("context", Status.PASS)
    )
    if type(content) is not bytes or len(content) > limits.max_bytes:
        code = Code.MALFORMED_XML if type(content) is not bytes else Code.INPUT_LIMIT
        return result_for(
            profile,
            context,
            (
                context_check,
                Check("parse", Status.FAIL, code),
                Check("schema", Status.UNAVAILABLE, Code.CHECK_BLOCKED),
            ),
            policy_digest=limits.digest,
        )
    return None


class ValidationService:
    def __init__(self, parser: MessageParser, schemas: SchemaValidator, limits: Limits):
        self._parser = parser
        self._schemas = schemas
        self._limits = limits

    def validate(
        self, content: bytes, profile: ProfileSnapshot, context: ValidationContext
    ) -> ValidationResult:
        precondition = admission_result(content, profile, context, self._limits)
        if precondition is not None:
            return precondition
        checks = []
        if profile.requires_evaluation_time and context.evaluation_time is None:
            checks.append(Check("context", Status.UNAVAILABLE, Code.CONTEXT_MISSING))
        else:
            checks.append(Check("context", Status.PASS))
        try:
            document = self._parser.parse(content, self._limits)
            checks.append(Check("parse", Status.PASS))
        except ValidationFailure as error:
            checks.extend(
                (
                    Check("parse", error.status, error.code),
                    Check("schema", Status.UNAVAILABLE, Code.CHECK_BLOCKED),
                )
            )
            return result_for(profile, context, tuple(checks), policy_digest=self._limits.digest)
        except Exception:
            checks.extend(
                (
                    Check("parse", Status.ERROR, Code.INTERNAL_ERROR),
                    Check("schema", Status.UNAVAILABLE, Code.CHECK_BLOCKED),
                )
            )
            return result_for(profile, context, tuple(checks), policy_digest=self._limits.digest)
        try:
            self._schemas.validate(document, profile, self._limits)
            checks.append(Check("schema", Status.PASS, source_version=profile.rule_version))
        except ValidationFailure as error:
            checks.append(
                Check("schema", error.status, error.code, source_version=profile.rule_version)
            )
        except Exception:
            checks.append(Check("schema", Status.ERROR, Code.INTERNAL_ERROR))
        return result_for(profile, context, tuple(checks), policy_digest=self._limits.digest)
