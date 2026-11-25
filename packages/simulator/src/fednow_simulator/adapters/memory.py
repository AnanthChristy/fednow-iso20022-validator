"""Exactly one asyncio owner lock, one process-local model, no background mutations."""

import asyncio
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from uuid import uuid4

from ..domain.model import Rejection, RunSnapshot, SessionSnapshot, View


@dataclass
class State:
    boot: str = field(default_factory=lambda: uuid4().hex)
    sessions: dict = field(default_factory=dict)
    reserved: int = 0
    stopping: bool = False
    capabilities: View = field(default_factory=lambda: View.of({}))


class MemoryOwner:
    def __init__(self):
        self.state = State()
        self.lock = asyncio.Lock()

    @asynccontextmanager
    async def transaction(self):
        async with self.lock:
            yield self.state

    async def snapshot(self, principal, sid):
        async with self.lock:
            s = self.state.sessions.get(sid)
            if s is None or s.principal != principal or s.deleted:
                raise Rejection(404, "session_not_found")
            return SessionSnapshot(
                s.id,
                self.state.boot,
                s.generation,
                s.sequence,
                s.committed_sequence,
                s.revision,
                s.profile_digest,
                s.policy_digest,
                s.event_sequence,
                tuple(s.events),
                tuple(RunSnapshot(r.id, r.state, r.truth, r.observed) for r in s.runs.values()),
                tuple((r.receipt, r.outcome) for r in s.records.values()),
                s.virtual_time,
                s.role,
                s.active_run,
                len(s.queue) + int(s.running),
            )

    async def capabilities(self):
        async with self.lock:
            return self.state.capabilities


class MonotonicClock:
    def monotonic(self):
        return time.monotonic()
