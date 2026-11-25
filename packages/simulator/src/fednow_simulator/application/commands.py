"""Lightweight CQRS commands. All mutation is serialized through the owner port."""

import asyncio
import base64
import json
import re
from dataclasses import asdict, replace
from datetime import timedelta, timezone
from hashlib import sha256
from uuid import uuid4

from ..domain.model import (
    SCENARIOS,
    VERSION,
    CommandRecord,
    CreateSession,
    Mutation,
    Quotas,
    Rejection,
    Run,
    Session,
    View,
    Work,
    WorkerResult,
)
from ..domain.transitions import DEADLINE_SECONDS, response_delay, response_outcome
from ..ports import Clock, StateOwner, ValidationPool


def token(value, maximum=64):
    if not isinstance(value, str) or not re.fullmatch(
        r"[A-Za-z0-9_.-]{1," + str(maximum) + "}", value
    ):
        raise Rejection(400, "invalid_identifier")


def fingerprint(command):
    data = asdict(command)
    if "content" in data:
        data["content"] = sha256(data["content"]).hexdigest()
    if "initial_time" in data:
        data["initial_time"] = data["initial_time"].isoformat()
    return sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def usage(s):
    return (
        s.reserved
        + s.event_bytes
        + len(s.records) * 4096
        + sum(len(r.response) + 2048 for r in s.runs.values())
        + sum(len(a.content) for p in s.profiles for a in p.assets)
        + 16384
    )


def owned(state, principal, sid):
    session = state.sessions.get(sid)
    if session is None or session.principal != principal:
        raise Rejection(404, "session_not_found")
    return session


class Commands:
    def __init__(
        self,
        owner: StateOwner,
        pool: ValidationPool,
        clock: Clock,
        profiles,
        profile_digest,
        policy_digest,
        quotas=Quotas(),
    ):
        self.owner, self.pool, self.clock = owner, pool, clock
        self.profiles, self.profile_digest, self.policy_digest = (
            profiles,
            profile_digest,
            policy_digest,
        )
        self.quotas = quotas
        self.tasks = set()

    async def create(self, principal: str, command: CreateSession) -> View:
        token(principal)
        token(command.key)
        token(command.application, 32)
        token(command.peer, 32)
        if (
            command.role not in ("sender_under_test", "receiver_under_test")
            or command.application == command.peer
            or type(command.seed) is not int
            or not 0 <= command.seed < 2**32
            or command.initial_time.tzinfo is None
            or command.initial_time.utcoffset() is None
            or not 2000 <= command.initial_time.year <= 2100
        ):
            raise Rejection(400, "invalid_registration")
        command = replace(command, initial_time=command.initial_time.astimezone(timezone.utc))
        fp = fingerprint(command)
        async with self.owner.transaction() as state:
            if state.stopping:
                raise Rejection(503, "stopping")
            for s in state.sessions.values():
                if not s.expired and s.principal == principal and s.create_key == command.key:
                    if s.create_fingerprint != fp:
                        raise Rejection(409, "idempotency_conflict")
                    return s.create_receipt
            if (
                command.profile_digest != self.profile_digest
                or command.policy_digest != self.policy_digest
            ):
                raise Rejection(409, "profile_policy_mismatch")
            if (
                len(state.sessions) >= self.quotas.sessions
                or sum(s.principal == principal for s in state.sessions.values())
                >= self.quotas.per_principal
            ):
                raise Rejection(429, "session_quota")
            profile_bytes = sum(len(a.content) for p in self.profiles for a in p.assets)
            if (
                sum(usage(item) for item in state.sessions.values()) + profile_bytes + 16384
                > 64 * 1024 * 1024
            ):
                raise Rejection(429, "byte_quota")
            sid = uuid4().hex
            receipt = View.of(
                {
                    "session": sid,
                    "boot": state.boot,
                    "generation": 1,
                    "profile_digest": self.profile_digest,
                    "policy_digest": self.policy_digest,
                }
            )
            now = self.clock.monotonic()
            state.sessions[sid] = Session(
                sid,
                principal,
                command.key,
                fp,
                receipt,
                command.role,
                command.application,
                command.peer,
                command.seed,
                command.initial_time,
                now,
                now,
                self.profiles,
                self.profile_digest,
                self.policy_digest,
            )
            return receipt

    def _emit(self, state, s, kind, run, outcome="", xml=b"", at=None):
        s.event_sequence += 1
        view = View.of(
            {
                "id": f"{state.boot}:{s.id}:{s.generation}:{s.event_sequence}",
                "sequence": s.event_sequence,
                "generation": s.generation,
                "run": run,
                "kind": kind,
                "outcome": outcome,
                "virtual_time": (at or s.virtual_time).isoformat(),
                "xml_base64": base64.b64encode(xml).decode(),
                "simulator_version": VERSION,
                "profile_digest": s.profile_digest,
                "policy_digest": s.policy_digest,
            }
        )
        s.events.append((s.event_sequence, view))
        s.event_bytes += len(view.data)
        while len(s.events) > self.quotas.event_count or s.event_bytes > self.quotas.event_bytes:
            _, removed = s.events.popleft()
            s.event_bytes -= len(removed.data)

    def _barrier(self, state, s):
        if s.cancel is not None:
            s.cancel.set()
        if s.active_key:
            s.records[s.active_key].outcome = "cancelled"
        while s.queue:
            cmd, cost = s.queue.popleft()
            s.records[cmd.key].outcome = "cancelled"
            s.reserved -= cost
            state.reserved -= cost
        s.scheduled.clear()
        for run in s.runs.values():
            if run.state in ("starting", "waiting"):
                run.state = "cancelled"
            run.response = b""

    async def mutate(self, principal: str, command: Mutation) -> View:
        token(command.key)
        if (
            type(command.generation) is not int
            or command.generation < 1
            or command.kind not in ("start", "message", "advance", "reset", "delete")
            or type(command.content) is not bytes
            or len(command.content) > 1024 * 1024
            or type(command.seconds) is not int
            or not 0 <= command.seconds <= 86400
        ):
            raise Rejection(400, "invalid_command")
        if command.run:
            token(command.run)
        if command.kind == "start" and command.scenario not in SCENARIOS:
            raise Rejection(400, "unsupported_scenario")
        fp = fingerprint(command)
        async with self.owner.transaction() as state:
            s = owned(state, principal, command.session)
            if s.expired:
                raise Rejection(404, "session_not_found")
            # Retry lookup precedes generation checks, notably across a reset/delete.
            previous = s.records.get(command.key)
            if previous:
                if previous.fingerprint != fp:
                    raise Rejection(409, "idempotency_conflict")
                return previous.receipt
            if state.stopping:
                raise Rejection(503, "stopping")
            if s.deleted:
                raise Rejection(404, "session_not_found")
            if command.generation != s.generation:
                raise Rejection(409, "generation_mismatch")
            if command.kind == "advance" and (s.running or s.queue):
                raise Rejection(409, "work_pending")
            if command.kind == "advance":
                try:
                    s.virtual_time + timedelta(seconds=command.seconds)
                except OverflowError:
                    raise Rejection(400, "invalid_time") from None
            if command.kind == "start" and (
                (s.role == "receiver_under_test") != (command.scenario == "receiver")
            ):
                raise Rejection(409, "role_scenario_mismatch")
            if len(s.records) >= self.quotas.keys:
                raise Rejection(429, "key_quota")
            schema_bytes = (
                sum(len(a.content) for p in s.profiles for a in p.assets)
                if command.kind == "message"
                or (command.kind == "start" and s.role == "receiver_under_test")
                else 0
            )
            cost = (len(command.content) + schema_bytes) * 4 + 65536
            if len(s.queue) + int(s.running) >= self.quotas.pending and command.kind not in (
                "reset",
                "delete",
            ):
                raise Rejection(429, "command_quota")
            if command.kind not in ("reset", "delete") and (
                state.reserved + cost > self.quotas.queued_bytes
                or s.reserved + cost > self.quotas.session_queued_bytes
                or usage(s) + cost + 4096 > 8 * 1024 * 1024
                or sum(usage(item) for item in state.sessions.values()) + cost + 4096
                > 64 * 1024 * 1024
            ):
                raise Rejection(429, "byte_quota")
            s.sequence += 1
            s.revision += 1
            if command.kind == "start":
                command = replace(command, run=f"r{s.generation}-{s.sequence}")
            receipt = View.of(
                {
                    "session": s.id,
                    "generation": s.generation,
                    "command": s.sequence,
                    "run": command.run,
                    "admitted": True,
                    "profile_digest": s.profile_digest,
                    "policy_digest": s.policy_digest,
                }
            )
            s.records[command.key] = CommandRecord(fp, receipt)
            s.touched = self.clock.monotonic()
            if command.kind in ("reset", "delete"):
                self._barrier(state, s)
                s.generation += 1
                s.active_run = ""
                s.events.clear()
                s.event_bytes = 0
                s.event_sequence = 0
                s.deleted = command.kind == "delete"
                s.records[command.key].outcome = "applied"
                s.committed_sequence = s.sequence
                return receipt
            s.reserved += cost
            state.reserved += cost
            s.queue.append((command, cost))
            if not s.running:
                s.running = True
                task = asyncio.create_task(self._drive(s.id))
                self.tasks.add(task)
                task.add_done_callback(self.tasks.discard)
            return receipt

    def _advance(self, state, s, seconds):
        target = s.virtual_time + timedelta(seconds=seconds)
        due = sorted(s.scheduled)
        s.scheduled = []
        for when, priority, sequence, kind, rid in due:
            if when > target:
                s.scheduled.append((when, priority, sequence, kind, rid))
                continue
            run = s.runs[rid]
            if run.state != "waiting":
                continue
            if kind == "deadline":
                run.state = "unknown"
                run.observed = "unknown"
                self._emit(state, s, "deadline", rid, "unknown", at=when)
                run.response = b""
            else:
                run.state = run.truth
                run.observed = run.truth
                self._emit(state, s, "response", rid, run.truth, run.response, when)
                run.response = b""
        s.virtual_time = target

    def _prepare(self, state, s, cmd):
        if cmd.kind == "advance":
            self._advance(state, s, cmd.seconds)
            return "applied"
        if cmd.kind == "start":
            old = s.runs.get(s.active_run)
            if old and old.state in ("starting", "waiting"):
                return "run_active"
            run = Run(cmd.run, cmd.scenario)
            s.runs[cmd.run] = run
            s.active_run = cmd.run
            s.run_sequence += 1
            self._emit(state, s, "run_started", run.id)
            if s.role == "sender_under_test":
                run.state = "waiting"
                return "applied"
            mid = sha256(f"{s.seed}:{s.run_sequence}".encode()).hexdigest()[:32]
            return Work("generate", b"", s.profiles, s.virtual_time, mid, "")
        run = s.runs.get(cmd.run)
        if run is None or cmd.run != s.active_run:
            return "run_not_active"
        # Validate duplicates/late messages too so classification is based on protocol ID.
        return Work(
            "sender" if s.role == "sender_under_test" else "receiver",
            cmd.content,
            s.profiles,
            s.virtual_time,
            sha256(f"{s.seed}:{s.run_sequence}:response".encode()).hexdigest()[:32],
            "RJCT" if run.scenario == "rejected" else "ACCP",
        )

    def _complete(self, state, s, cmd, result):
        if result.code != "valid":
            if cmd.kind == "start":
                s.runs[cmd.run].state = "error"
                self._emit(state, s, "error", cmd.run, result.code)
            return result.code
        run = s.runs[cmd.run]
        if result.message_id in run.protocols:
            return "protocol_duplicate"
        if run.state not in ("starting", "waiting"):
            return "late_response" if s.role == "receiver_under_test" else "run_complete"
        if result.code == "valid" and cmd.kind == "start":
            run.message_id, run.end_to_end = result.message_id, result.end_to_end
            run.state = "waiting"
            self._emit(state, s, "transfer", run.id, xml=result.xml)
            s.scheduled.append(
                (
                    s.virtual_time + timedelta(seconds=DEADLINE_SECONDS),
                    0,
                    s.sequence,
                    "deadline",
                    run.id,
                )
            )
            return "applied"
        if s.role == "receiver_under_test":
            if (
                result.original_message != run.message_id
                or result.end_to_end != run.end_to_end
                or result.original_name != "pacs.008.001.08"
            ):
                return "correlation_mismatch"
            run.protocols.add(result.message_id)
            run.truth = response_outcome(result.status)
            run.state = run.observed = run.truth
            self._emit(state, s, "outcome", run.id, run.observed)
        else:
            if run.message_id:  # A second transfer cannot replace the admitted one.
                return "transfer_already_submitted"
            run.protocols.add(result.message_id)
            run.message_id, run.end_to_end = result.message_id, result.end_to_end
            run.truth = "rejected" if run.scenario == "rejected" else "accepted"
            run.response = result.xml
            s.scheduled.append(
                (
                    s.virtual_time + timedelta(seconds=DEADLINE_SECONDS),
                    0,
                    s.sequence,
                    "deadline",
                    run.id,
                )
            )
            delay = response_delay(run.scenario)
            if delay is not None:
                s.scheduled.append(
                    (s.virtual_time + timedelta(seconds=delay), 1, s.sequence, "response", run.id)
                )
            else:
                run.response = b""
            self._advance(state, s, 0)
        return "applied"

    async def _drive(self, sid):
        while True:
            async with self.owner.transaction() as state:
                s = state.sessions[sid]
                if not s.queue:
                    s.running, s.active_key, s.cancel = False, "", None
                    s.revision += 1
                    return
                cmd, cost = s.queue.popleft()
                s.active_key, s.cancel = cmd.key, self.pool.cancellation()
                cancel = s.cancel
                prepared = self._prepare(state, s, cmd)
                s.revision += 1
            try:
                result = (
                    await self.pool.execute(prepared, cancel)
                    if isinstance(prepared, Work)
                    else prepared
                )
            except Exception:
                result = WorkerResult("worker_failed")
            async with self.owner.transaction() as state:
                s = state.sessions[sid]
                s.reserved -= cost
                state.reserved -= cost
                if cmd.generation == s.generation and not s.deleted:
                    s.records[cmd.key].outcome = (
                        self._complete(state, s, cmd, result)
                        if isinstance(result, WorkerResult)
                        else result
                    )
                s.committed_sequence = max(
                    s.committed_sequence, json.loads(s.records[cmd.key].receipt.data)["command"]
                )
                s.revision += 1
                s.active_key, s.cancel = "", None

    async def expire(self):
        now = self.clock.monotonic()
        async with self.owner.transaction() as state:
            for sid, s in list(state.sessions.items()):
                if (
                    now - s.touched >= self.quotas.idle_seconds
                    or now - s.created >= self.quotas.lifetime_seconds
                ):
                    self._barrier(state, s)
                    s.deleted = True
                    s.expired = True
                    if not s.running:
                        del state.sessions[sid]

    async def shutdown(self):
        async with self.owner.transaction() as state:
            state.stopping = True
            for s in state.sessions.values():
                self._barrier(state, s)
                s.deleted = True
        if self.tasks:
            await asyncio.wait_for(asyncio.gather(*tuple(self.tasks)), timeout=5)
