"""Replaceable synchronous adapter contracts; no concrete implementation imports."""

from typing import Protocol

from .domain.models import Limits, ParsedMessage, ProfileSnapshot


class MessageParser(Protocol):
    def parse(self, content: bytes, limits: Limits) -> ParsedMessage:
        """Return a immutable byte DTO or raise a controlled ValidationFailure."""
        ...


class SchemaValidator(Protocol):
    def validate(self, document: ParsedMessage, profile: ProfileSnapshot, limits: Limits) -> None:
        """Raise a controlled failure for invalid structure/configuration."""
        ...
