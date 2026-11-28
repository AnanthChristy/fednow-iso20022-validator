"""State owned by one coordinator; immutable command, worker and query values."""

import json
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from fednow_iso20022.domain.models import ProfileSnapshot

VERSION = "generic-simulator-v1"
SCENARIOS = ("accepted", "rejected", "delayed", "lost", "deadline", "receiver")


class Rejection(Exception):
    def __init__(self, status: int, code: str):
        self.status, self.code = status, code
        super().__init__(code)


@dataclass(frozen=True)
class View:
    """An immutable serialized read snapshot; never a reference into mutable state."""

    data: bytes

    @classmethod
    def of(cls, value):
        return cls(json.dumps(value, sort_keys=True, separators=(",", ":")).encode())


@dataclass(frozen=True)
class CreateSession:
    key: str
    role: str
    application: str
    peer: str
    seed: int
    initial_time: datetime
    profile_digest: str
    policy_digest: str


@dataclass(frozen=True)
class Mutation:
    session: str
    generation: int
    key: str
    kind: str
    run: str = ""
    scenario: str = ""
    content: bytes = b""
    seconds: int = 0


@dataclass(frozen=True)
class Work:
    kind: str
    content: bytes
    profiles: tuple[ProfileSnapshot, ...]
    created_at: datetime
    message_id: str
    decision: str


@dataclass(frozen=True)
class WorkerResult:
    code: str
    message_id: str = ""
    end_to_end: str = ""
    original_message: str = ""
    original_name: str = ""
    status: str = ""
    xml: bytes = b""


@dataclass
class CommandRecord:
    fingerprint: str
    receipt: View
    outcome: str = "pending"


@dataclass
class Run:
    id: str
    scenario: str
    state: str = "starting"
    truth: str = "unknown"
    observed: str = "unknown"
    message_id: str = ""
    end_to_end: str = ""
    response: bytes = b""
    protocols: set[str] = field(default_factory=set)


@dataclass
class Session:
    id: str
    principal: str
    create_key: str
    create_fingerprint: str
    create_receipt: View
    role: str
    application: str
    peer: str
    seed: int
    virtual_time: datetime
    created: float
    touched: float
    profiles: tuple[ProfileSnapshot, ...]
    profile_digest: str
    policy_digest: str
    generation: int = 1
    sequence: int = 0
    committed_sequence: int = 0
    revision: int = 0
    event_sequence: int = 0
    run_sequence: int = 0
    records: dict[str, CommandRecord] = field(default_factory=dict)
    runs: dict[str, Run] = field(default_factory=dict)
    active_run: str = ""
    queue: deque = field(default_factory=deque)
    running: bool = False
    active_key: str = ""
    cancel: Any = None
    reserved: int = 0
    events: deque = field(default_factory=deque)
    event_bytes: int = 0
    scheduled: list = field(default_factory=list)
    deleted: bool = False
    expired: bool = False


@dataclass(frozen=True)
class Quotas:
    sessions: int = 16
    per_principal: int = 4
    keys: int = 256
    pending: int = 16
    queued_bytes: int = 8 * 1024 * 1024
    session_queued_bytes: int = 4 * 1024 * 1024
    event_count: int = 256
    event_bytes: int = 4 * 1024 * 1024
    idle_seconds: int = 900
    lifetime_seconds: int = 3600

    def __post_init__(self):
        # Tunable down for tests/development; never relax the reviewed ceilings.
        maxima = (16, 4, 256, 16, 8388608, 4194304, 256, 4194304, 900, 3600)
        for value, maximum in zip(self.__dict__.values(), maxima, strict=True):
            if type(value) is not int or not 1 <= value <= maximum:
                raise ValueError("Invalid simulator quota")


@dataclass(frozen=True)
class RunSnapshot:
    id: str
    state: str
    truth: str
    observed: str


@dataclass(frozen=True)
class SessionSnapshot:
    id: str
    boot: str
    generation: int
    sequence: int
    committed_sequence: int
    revision: int
    profile_digest: str
    policy_digest: str
    event_sequence: int
    events: tuple[tuple[int, View], ...]
    runs: tuple[RunSnapshot, ...]
    records: tuple[tuple[View, str], ...]
    virtual_time: datetime
    role: str
    active_run: str
    pending: int
