"""Application ports; no concrete transport, XML or process dependencies."""

from contextlib import AbstractAsyncContextManager
from typing import Protocol

from .domain.model import SessionSnapshot, View, Work, WorkerResult


class StateOwner(Protocol):
    def transaction(self) -> AbstractAsyncContextManager: ...


class Clock(Protocol):
    def monotonic(self) -> float: ...


class ValidationPool(Protocol):
    async def execute(self, work: Work, cancel) -> WorkerResult: ...
    def cancellation(self): ...


class SnapshotReader(Protocol):
    async def snapshot(self, principal: str, sid: str) -> SessionSnapshot:
        """Return an immutable domain snapshot, after authorizing ownership."""
        ...

    async def capabilities(self) -> View: ...
