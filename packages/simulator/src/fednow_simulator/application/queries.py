"""Read-only use cases: reads never acknowledge events or refresh expiry."""

import json

from ..domain.model import VERSION, Rejection, View
from ..ports import SnapshotReader


class Queries:
    def __init__(self, reader: SnapshotReader):
        self.reader = reader

    async def capabilities(self):
        return await self.reader.capabilities()

    async def read(self, principal, sid, kind="status", cursor="", run=""):
        snapshot = await self.reader.snapshot(principal, sid)
        return View.of(self._capture(snapshot, sid, kind, cursor, run))

    @staticmethod
    def _capture(s, sid, kind, cursor, run):
        common = {
            "session": sid,
            "boot": s.boot,
            "revision": s.revision,
            "admission_sequence": s.sequence,
            "generation": s.generation,
            "command_sequence": s.committed_sequence,
            "profile_digest": s.profile_digest,
            "policy_digest": s.policy_digest,
            "simulator_version": VERSION,
        }
        if kind == "events":
            sequence = 0
            if cursor:
                parts = cursor.split(":")
                if len(parts) != 4 or parts[0] != s.boot or parts[1] != sid:
                    raise Rejection(400, "invalid_cursor")
                try:
                    generation, sequence = int(parts[2]), int(parts[3])
                except ValueError:
                    raise Rejection(400, "invalid_cursor") from None
                if generation != s.generation:
                    raise Rejection(409, "obsolete_generation")
                if sequence < 0 or sequence > s.event_sequence:
                    raise Rejection(400, "invalid_cursor")
            oldest = s.events[0][0] if s.events else s.event_sequence + 1
            if sequence < oldest - 1:
                raise Rejection(410, "replay_gap")
            events = [json.loads(v.data) for n, v in s.events if n > sequence]
            return {**common, "events": events}
        if kind == "outcome":
            value = next((r for r in s.runs if r.id == run), None)
            if value is None:
                raise Rejection(404, "run_not_found")
            return {
                **common,
                "simulator_control_only": True,
                "state": value.state,
                "network_truth": value.truth,
                "participant_observed": value.observed,
            }
        if kind == "evidence":
            return {
                **common,
                "simulator_control_only": True,
                "commands": [
                    {"receipt": json.loads(receipt.data), "outcome": outcome}
                    for receipt, outcome in s.records
                ],
                "payload_export": False,
            }
        if kind != "status":
            raise Rejection(404, "route_not_found")
        return {
            **common,
            "virtual_time": s.virtual_time.isoformat(),
            "role": s.role,
            "active_run": s.active_run,
            "pending": s.pending,
        }
