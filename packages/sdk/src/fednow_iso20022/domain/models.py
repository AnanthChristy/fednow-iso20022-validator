"""Immutable SDK values. No XML, transport or process dependencies."""

import hashlib
import json
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import StrEnum


@dataclass(frozen=True)
class ParsedMessage:
    """Stable parser/schema port value. It conveys bytes, never authenticity or trust."""

    content: bytes

    def __post_init__(self):
        if type(self.content) is not bytes:
            raise ValueError("Parsed message requires immutable bytes")


class Status(StrEnum):
    PASS = "pass"
    FAIL = "fail"
    UNAVAILABLE = "unavailable"
    ERROR = "error"
    NOT_APPLICABLE = "not_applicable"


class Outcome(StrEnum):
    INVALID = "invalid"
    ERROR = "error"
    INCOMPLETE = "incomplete"
    VALID = "valid_for_scope"


class Code(StrEnum):
    OK = "OK"
    MALFORMED_XML = "MALFORMED_XML"
    DTD_FORBIDDEN = "DTD_FORBIDDEN"
    INPUT_LIMIT = "INPUT_LIMIT"
    UNSUPPORTED_ENCODING = "UNSUPPORTED_ENCODING"
    INVALID_STRUCTURE = "INVALID_STRUCTURE"
    SCHEMA_CONFIGURATION = "SCHEMA_CONFIGURATION"
    PROFILE_MISMATCH = "PROFILE_MISMATCH"
    CONTEXT_MISSING = "CONTEXT_MISSING"
    CHECK_BLOCKED = "CHECK_BLOCKED"
    INTERNAL_ERROR = "INTERNAL_ERROR"
    INPUT_UNAVAILABLE = "INPUT_UNAVAILABLE"
    WORKER_TIMEOUT = "WORKER_TIMEOUT"
    WORKER_FAILED = "WORKER_FAILED"
    EXECUTION_LIMIT = "EXECUTION_LIMIT"
    ISOLATION_UNSUPPORTED = "ISOLATION_UNSUPPORTED"


@dataclass(frozen=True)
class Check:
    id: str
    status: Status
    code: Code = Code.OK
    required: bool = True
    path: str | None = None
    source_version: str = "sdk-structural-v1"

    def __post_init__(self):
        if not isinstance(self.status, Status) or not isinstance(self.code, Code):
            raise ValueError("Check status/code must be typed enums")
        if type(self.required) is not bool:
            raise ValueError("Invalid requirement level")


def aggregate(checks: tuple[Check, ...]) -> Outcome:
    required = tuple(c.status for c in checks if c.required)
    if not required:
        return Outcome.ERROR
    for status, outcome in (
        (Status.FAIL, Outcome.INVALID),
        (Status.ERROR, Outcome.ERROR),
        (Status.UNAVAILABLE, Outcome.INCOMPLETE),
    ):
        if status in required:
            return outcome
    # A profile with no applicable checks is not evidence of validity.
    return Outcome.VALID if Status.PASS in required else Outcome.INCOMPLETE


@dataclass(frozen=True)
class Limits:
    max_bytes: int = 1024 * 1024
    max_depth: int = 64
    max_elements: int = 50_000
    max_text: int = 256 * 1024
    max_attributes: int = 128

    def __post_init__(self):
        if any(type(v) is not int or v <= 0 for v in asdict(self).values()):
            raise ValueError("Invalid limits configuration")

    @property
    def digest(self) -> str:
        return hashlib.sha256(
            json.dumps({"version": "input-policy-v1", **asdict(self)}, sort_keys=True).encode()
        ).hexdigest()


@dataclass(frozen=True)
class Evidence:
    source_id: str
    observed_at: datetime
    valid_until: datetime
    provenance: str = field(default="caller-supplied; not independently verified", init=False)

    def __post_init__(self):
        if not isinstance(self.source_id, str) or len(self.source_id) > 128:
            raise ValueError("Invalid evidence source ID")
        for name in ("observed_at", "valid_until"):
            value = getattr(self, name)
            if value.tzinfo is None or value.utcoffset() is None:
                raise ValueError("Evidence timestamps must be timezone-aware")
            object.__setattr__(self, name, value.astimezone(timezone.utc))
        if self.valid_until < self.observed_at:
            raise ValueError("Invalid evidence interval")


@dataclass(frozen=True)
class ValidationContext:
    profile_digest: str
    policy_digest: str
    evaluation_time: datetime | None = None
    direction: str | None = None
    role: str | None = None
    evidence: tuple[Evidence, ...] = ()

    def __post_init__(self):
        if (
            not isinstance(self.profile_digest, str)
            or len(self.profile_digest) > 128
            or not isinstance(self.policy_digest, str)
            or len(self.policy_digest) > 128
        ):
            raise ValueError("Invalid context digests")
        if (
            type(self.evidence) is not tuple
            or len(self.evidence) > 16
            or any(not isinstance(e, Evidence) for e in self.evidence)
        ):
            raise ValueError("Evidence must be an immutable tuple")
        if self.direction not in (None, "inbound", "outbound"):
            raise ValueError("Invalid direction")
        if self.role not in (None, "sender_under_test", "receiver_under_test"):
            raise ValueError("Invalid role")
        if self.evaluation_time is not None:
            if self.evaluation_time.tzinfo is None or self.evaluation_time.utcoffset() is None:
                raise ValueError("Evaluation time must be timezone-aware")
            object.__setattr__(
                self, "evaluation_time", self.evaluation_time.astimezone(timezone.utc)
            )


@dataclass(frozen=True)
class SchemaAsset:
    name: str
    content: bytes
    sha256: str

    def __post_init__(self):
        if not re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]*\.xsd", self.name):
            raise ValueError("Invalid schema asset name")
        if type(self.content) is not bytes:
            raise ValueError("Schema content must be immutable bytes")
        if hashlib.sha256(self.content).hexdigest() != self.sha256:
            raise ValueError("Schema asset digest mismatch")


@dataclass(frozen=True)
class ProfileSnapshot:
    id: str
    version: str
    root_schema: str
    assets: tuple[SchemaAsset, ...]
    scope: str = "demo-structure"
    rule_version: str = "phase1-demo-v1"
    requires_evaluation_time: bool = False
    source_digest: str = ""
    policy_version: str = "structural-v1"
    excluded_checks: tuple[str, ...] = (
        "FedNow conformance",
        "signature verification",
        "screening",
        "historical duplicates",
        "participant reachability",
        "settlement",
    )

    def __post_init__(self):
        if (
            type(self.assets) is not tuple
            or not self.assets
            or any(not isinstance(a, SchemaAsset) for a in self.assets)
        ):
            raise ValueError("Profile requires immutable assets")
        if type(self.requires_evaluation_time) is not bool:
            raise ValueError("Invalid context requirement")
        names = [a.name for a in self.assets]
        if len(set(names)) != len(names) or self.root_schema not in names:
            raise ValueError("Invalid schema asset inventory")
        if any(
            not isinstance(value, str) or len(value) > 128
            for value in (
                self.id,
                self.version,
                self.rule_version,
                self.source_digest,
                self.policy_version,
            )
        ):
            raise ValueError("Invalid profile metadata")
        if (
            type(self.excluded_checks) is not tuple
            or len(self.excluded_checks) > 32
            or any(not isinstance(v, str) or len(v) > 128 for v in self.excluded_checks)
        ):
            raise ValueError("Excluded checks must be immutable")
        if self.scope not in ("demo-structure", "document-structure"):
            raise ValueError("Unsupported scope; Phase 1 supports structural checks only")

    @property
    def digest(self) -> str:
        content = asdict(self)
        content["assets"] = sorted((a.name, a.sha256) for a in self.assets)
        return hashlib.sha256(json.dumps(content, sort_keys=True).encode()).hexdigest()


@dataclass(frozen=True)
class ValidationResult:
    outcome: Outcome
    scope: str
    profile_digest: str
    policy_digest: str
    context: ValidationContext
    checks: tuple[Check, ...]
    excluded_checks: tuple[str, ...]
    warnings: tuple[str, ...]
    sdk_version: str = "0.1.0"
    rule_version: str = "phase1-demo-v1"

    def to_json(self) -> str:
        def encode(value):
            if isinstance(value, datetime):
                return value.isoformat()
            raise TypeError("Unsupported result value")

        return json.dumps(asdict(self), default=encode, sort_keys=True)


def result_for(
    profile: ProfileSnapshot,
    context: ValidationContext,
    checks: tuple[Check, ...],
    *,
    policy_digest: str,
) -> ValidationResult:
    return ValidationResult(
        aggregate(checks),
        profile.scope,
        profile.digest,
        policy_digest,
        context,
        checks,
        tuple(
            dict.fromkeys(
                (
                    *profile.excluded_checks,
                    "FedNow conformance",
                    "signature verification",
                    "screening",
                    "historical duplicates",
                    "participant reachability",
                    "settlement",
                )
            )
        ),
        tuple(c.code.value for c in checks if not c.required and c.status != Status.PASS),
        rule_version=profile.rule_version,
    )


def result_from_json(payload: str) -> ValidationResult:
    """Decode the bounded, trusted worker wire format; not an external API parser."""
    value = json.loads(payload)
    raw_context = value.pop("context")
    if raw_context["evaluation_time"] is not None:
        raw_context["evaluation_time"] = datetime.fromisoformat(raw_context["evaluation_time"])
    evidence = []
    for record in raw_context["evidence"]:
        evidence.append(
            Evidence(
                record["source_id"],
                datetime.fromisoformat(record["observed_at"]),
                datetime.fromisoformat(record["valid_until"]),
            )
        )
    raw_context["evidence"] = tuple(evidence)
    checks = []
    for record in value.pop("checks"):
        record["status"] = Status(record["status"])
        record["code"] = Code(record["code"])
        checks.append(Check(**record))
    value["outcome"] = Outcome(value["outcome"])
    value["excluded_checks"] = tuple(value["excluded_checks"])
    value["warnings"] = tuple(value["warnings"])
    result = ValidationResult(
        context=ValidationContext(**raw_context), checks=tuple(checks), **value
    )
    if result.outcome != aggregate(result.checks):
        raise ValueError("Inconsistent worker result")
    return result
