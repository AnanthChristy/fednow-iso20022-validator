"""Local-file compatibility adapter to the structured demo validation use case."""

from pathlib import Path

from .api import validate
from .domain.models import Check, Code, Limits, Outcome, Status, ValidationContext, result_for
from .profiles.demo import demo_profile
from .runtime.isolated import validate_isolated


def evaluate_demo(path: str | Path, *, isolated: bool = False):
    profile = demo_profile()
    limits = Limits()
    context = ValidationContext(profile.digest, limits.digest)
    try:
        source = Path(path)
        if not source.is_file():
            raise OSError
        with source.open("rb") as stream:
            content = stream.read(limits.max_bytes + 1)
    except (OSError, ValueError):
        return result_for(
            profile,
            context,
            (Check("input", Status.ERROR, Code.INPUT_UNAVAILABLE),),
            policy_digest=limits.digest,
        )
    operation = validate_isolated if isolated else validate
    return operation(content, profile, context, limits=limits)


def validate_demo(path: str | Path) -> bool:
    """Compatibility boolean, valid only for the explicitly illustrative demo scope."""
    return evaluate_demo(path).outcome == Outcome.VALID
