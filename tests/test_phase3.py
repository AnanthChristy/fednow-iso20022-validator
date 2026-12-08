"""Independent state-machine transcripts, isolation and transport boundary tests."""

import asyncio
import base64
import json
import sys
import threading
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fednow_simulator.adapters.http import LocalHTTP
from fednow_simulator.adapters.process import ProcessPool
from fednow_simulator.composition import compose
from fednow_simulator.domain.model import (
    CreateSession,
    Mutation,
    Quotas,
    Rejection,
    Work,
    WorkerResult,
)

ROOT = Path(__file__).resolve().parents[1]
TRANSFER = (ROOT / "tests/fixtures/generic/transfer.xml").read_bytes()
STATUS = (ROOT / "tests/fixtures/generic/status.xml").read_bytes()
TIME = datetime(2026, 11, 21, tzinfo=timezone.utc)
TOKEN = "a" * 43
OTHER = "b" * 43


class FakeClock:
    now = 0

    def monotonic(self):
        return self.now


class FakePool:
    def cancellation(self):
        return threading.Event()

    async def execute(self, work, cancel):
        if work.kind == "generate":
            return WorkerResult("valid", "injected", "injected-e2e", xml=b"<synthetic/>")
        if work.kind == "sender":
            return WorkerResult("valid", "transfer-1", "e2e-1", xml=b"<synthetic/>")
        return WorkerResult(
            "valid",
            "status-1",
            "injected-e2e",
            "injected",
            "pacs.008.001.08",
            "RJCT" if work.content == b"reject" else "ACCP",
        )


class GatePool(FakePool):
    def __init__(self):
        self.entered = asyncio.Event()
        self.release = asyncio.Event()

    async def execute(self, work, cancel):
        self.entered.set()
        await self.release.wait()
        return await super().execute(work, cancel)  # Deliberately return late despite cancellation.


def decode(view):
    return json.loads(view.data)


async def setup(role="sender_under_test", *, pool=None, quotas=Quotas(), clock=None):
    c, q = compose(pool=pool or FakePool(), quotas=quotas, clock=clock)
    caps = decode(await q.capabilities())
    registration = CreateSession(
        "create",
        role,
        "test-app",
        "synthetic-peer",
        42,
        TIME,
        caps["profile_digest"],
        caps["policy_digest"],
    )
    sid = decode(await c.create("local", registration))["session"]
    return c, q, sid, registration


async def drain(c):
    while c.tasks:
        await asyncio.wait_for(asyncio.gather(*tuple(c.tasks)), 5)


async def start(c, sid, scenario="accepted", key="start", generation=1):
    receipt = decode(
        await c.mutate("local", Mutation(sid, generation, key, "start", scenario=scenario))
    )
    await drain(c)
    return receipt["run"]


async def submit(c, sid, run, content=TRANSFER, key="submit", generation=1):
    result = await c.mutate(
        "local", Mutation(sid, generation, key, "message", run=run, content=content)
    )
    await drain(c)
    return result


async def events(q, sid, principal="local", cursor=""):
    return decode(await q.read(principal, sid, "events", cursor))["events"]


async def outcomes(q, sid):
    return [r["outcome"] for r in decode(await q.read("local", sid, "evidence"))["commands"]]


@pytest.mark.parametrize("scenario", ["accepted", "rejected", "delayed", "lost", "deadline"])
def test_sender_transcripts(scenario):
    async def run():
        c, q, sid, _ = await setup()
        rid = await start(c, sid, scenario)
        await submit(c, sid, rid)
        expected = ["run_started"]
        if scenario in ("accepted", "rejected"):
            expected.append("response:" + scenario)
        else:
            assert [e["kind"] for e in await events(q, sid)] == ["run_started"]
            if scenario == "lost":
                assert (
                    decode(await q.read("local", sid, "outcome", run=rid))["network_truth"]
                    == "accepted"
                )
            seconds = 5 if scenario == "delayed" else 30
            await c.mutate("local", Mutation(sid, 1, "clock", "advance", seconds=seconds))
            await drain(c)
            expected.append("response:accepted" if scenario == "delayed" else "deadline:unknown")
        actual = [
            e["kind"] + (":" + e["outcome"] if e["outcome"] else "") for e in await events(q, sid)
        ]
        assert actual == expected
        transcript = json.loads((ROOT / "tests/fixtures/simulator/transcripts.json").read_bytes())
        independent = [
            s
            for s in transcript["sender_" + scenario]
            if not s.startswith(("advance:", "control:"))
        ]
        assert actual == independent
        # Transport retry reuses receipt; a new key with same protocol ID is a duplicate.
        first = await submit(c, sid, rid)
        assert await submit(c, sid, rid) == first
        await submit(c, sid, rid, key="new-key")
        assert (await outcomes(q, sid))[-1] == "protocol_duplicate"
        await c.shutdown()

    asyncio.run(run())


@pytest.mark.parametrize("content,expected", [(b"accept", "accepted"), (b"reject", "rejected")])
def test_receiver_actual_response_drives_outcome(content, expected):
    async def run():
        c, q, sid, _ = await setup("receiver_under_test")
        rid = await start(c, sid, "receiver")
        assert [e["kind"] for e in await events(q, sid)] == ["run_started", "transfer"]
        assert decode(await q.read("local", sid, "outcome", run=rid))["state"] == "waiting"
        await submit(c, sid, rid, content)
        assert (await events(q, sid))[-1]["outcome"] == expected
        await submit(c, sid, rid, content, key="duplicate")
        assert (await outcomes(q, sid))[-1] == "protocol_duplicate"
        await c.shutdown()

    asyncio.run(run())


def test_receiver_missing_and_late_response():
    async def run():
        c, q, sid, _ = await setup("receiver_under_test")
        rid = await start(c, sid, "receiver")
        await c.mutate("local", Mutation(sid, 1, "clock", "advance", seconds=30))
        await drain(c)
        await submit(c, sid, rid, b"accept")
        assert (await outcomes(q, sid))[-1] == "late_response"
        assert (await events(q, sid))[-1]["outcome"] == "unknown"
        await c.shutdown()

    asyncio.run(run())


def test_reset_generation_barrier_and_retry():
    async def run():
        pool = GatePool()
        c, q, sid, _ = await setup(pool=pool)
        rid = await start(c, sid)
        await c.mutate("local", Mutation(sid, 1, "msg", "message", run=rid, content=TRANSFER))
        await pool.entered.wait()
        with pytest.raises(Rejection, match="work_pending"):
            await c.mutate("local", Mutation(sid, 1, "clock", "advance", seconds=1))
        reset = Mutation(sid, 1, "reset", "reset")
        receipt = await c.mutate("local", reset)
        assert await c.mutate("local", reset) == receipt
        with pytest.raises(Rejection, match="idempotency_conflict"):
            await c.mutate("local", replace(reset, generation=2))
        pool.release.set()
        await drain(c)
        assert decode(await q.read("local", sid))["generation"] == 2
        assert await events(q, sid) == []
        assert "cancelled" in await outcomes(q, sid)
        await c.shutdown()

    asyncio.run(run())


def test_authorization_cursor_gaps_and_query_purity():
    async def run():
        clock = FakeClock()
        c, q, sid, _ = await setup(quotas=Quotas(event_count=1), clock=clock)
        rid = await start(c, sid)
        old = (await events(q, sid))[0]["id"]
        await submit(c, sid, rid)
        with pytest.raises(Rejection, match="replay_gap"):
            await events(q, sid)
        assert len(await events(q, sid, cursor=old)) == 1
        with pytest.raises(Rejection, match="session_not_found"):
            await events(q, sid, principal="other", cursor="secret-invalid-cursor")
        before = (await q.read("local", sid, "evidence")).data
        clock.now = 899
        for _ in range(3):
            await q.read("local", sid)
        assert (await q.read("local", sid, "evidence")).data == before
        clock.now = 900
        await c.expire()
        with pytest.raises(Rejection, match="session_not_found"):
            await q.read("local", sid)
        await c.shutdown()

    asyncio.run(run())


def test_quota_and_receipt_retention():
    async def run():
        c, q, sid, registration = await setup(quotas=Quotas(keys=2, per_principal=1))
        assert decode(await c.create("local", registration))["session"] == sid
        with pytest.raises(Rejection, match="session_quota"):
            await c.create("local", replace(registration, key="other-create"))
        rid = await start(c, sid)
        first = await submit(c, sid, rid)
        with pytest.raises(Rejection, match="key_quota"):
            await submit(c, sid, rid, key="third")
        assert await submit(c, sid, rid) == first
        await c.shutdown()

    asyncio.run(run())


def test_real_child_validation_and_generation():
    async def run():
        pool = ProcessPool(development_no_memory_cap=True)
        c, q, sid, _ = await setup(pool=pool)
        rid = await start(c, sid)
        await submit(c, sid, rid)
        response = base64.b64decode((await events(q, sid))[-1]["xml_base64"])
        assert b"<TxSts>ACCP</TxSts>" in response
        await c.shutdown()
        c, q, sid, _ = await setup("receiver_under_test", pool=pool)
        rid = await start(c, sid, "receiver")
        from xml.etree import ElementTree as ET

        injection = ET.fromstring(base64.b64decode((await events(q, sid))[-1]["xml_base64"]))
        mid = injection.find(".//{*}GrpHdr/{*}MsgId").text
        e2e = injection.find(".//{*}EndToEndId").text
        reply = STATUS.replace(b"transfer-1", mid.encode()).replace(b"e2e-1", e2e.encode())
        await submit(c, sid, rid, STATUS, key="wrong-correlation")
        assert (await outcomes(q, sid))[-1] == "correlation_mismatch"
        await submit(c, sid, rid, reply)
        assert (await events(q, sid))[-1]["outcome"] == "rejected"
        await c.shutdown()

    asyncio.run(run())


def test_process_timeout_recovery_and_hostile_xml():
    async def run():
        c, _, _, _ = await setup()
        work = Work("sender", TRANSFER, c.profiles, TIME, "generated", "ACCP")
        tiny = ProcessPool(wall_seconds=0.001, development_no_memory_cap=sys.platform != "linux")
        assert (await tiny.execute(work, tiny.cancellation())).code == "worker_timeout"
        pool = ProcessPool(development_no_memory_cap=sys.platform != "linux")
        assert (await pool.execute(work, pool.cancellation())).code == "valid"
        hostile = replace(work, content=b'<!DOCTYPE x SYSTEM "file:///secret"><x/>')
        assert (await pool.execute(hostile, pool.cancellation())).code == "invalid_xml"
        cancel = pool.cancellation()
        cancel.set()
        assert (await pool.execute(work, cancel)).code == "cancelled"

    asyncio.run(run())


async def http(port, method, path, body=None, token=TOKEN, headers=None):
    reader, writer = await asyncio.open_connection("127.0.0.1", port)
    content = json.dumps(body).encode() if body is not None else b""
    values = {
        "Host": f"127.0.0.1:{port}",
        "Authorization": "Bearer " + token,
        "Content-Length": str(len(content)),
        "Content-Type": "application/json",
    }
    values.update(headers or {})
    writer.write(
        (
            f"{method} {path} HTTP/1.1\r\n"
            + "".join(f"{k}: {v}\r\n" for k, v in values.items())
            + "\r\n"
        ).encode()
        + content
    )
    await writer.drain()
    response = await asyncio.wait_for(reader.read(), 5)
    writer.close()
    await writer.wait_closed()
    head, body = response.split(b"\r\n\r\n", 1)
    return int(head.split()[1]), json.loads(body)


def test_http_auth_host_origin_limits_and_routes():
    async def run():
        c, q, sid, _ = await setup()
        server = await LocalHTTP(c, q, {TOKEN: "local", OTHER: "other"}, port=0).start()
        try:
            assert (await http(server.port, "GET", "/health", token="wrong")) == (
                200,
                {"alive": True},
            )
            assert (await http(server.port, "GET", "/v1/capabilities", token="wrong"))[0] == 401
            for headers in (
                {"Origin": "http://evil"},
                {"Host": "evil.example"},
                {"Transfer-Encoding": "chunked"},
                {"Content-Encoding": "gzip"},
                {"Content-Length": "9999999"},
            ):
                assert (await http(server.port, "GET", "/v1/capabilities", headers=headers))[0] in (
                    400,
                    403,
                    413,
                )
            assert (await http(server.port, "GET", f"/v1/sessions/{sid}", token=OTHER))[0] == 404
            assert (await http(server.port, "GET", "/v1/capabilities?token=secret"))[0] == 400
            status, receipt = await http(
                server.port,
                "POST",
                f"/v1/sessions/{sid}/runs",
                {"generation": 1, "key": "s", "scenario": "accepted"},
            )
            assert status == 202
            await drain(c)
            status, _ = await http(
                server.port,
                "POST",
                f"/v1/sessions/{sid}/messages",
                {
                    "generation": 1,
                    "key": "m",
                    "run": receipt["run"],
                    "xml_base64": base64.b64encode(TRANSFER).decode(),
                },
            )
            assert status == 202
            await drain(c)
            status, evidence = await http(server.port, "GET", f"/v1/sessions/{sid}/evidence")
            assert status == 200 and "Synthetic Debtor" not in json.dumps(evidence)
        finally:
            await server.close()

    asyncio.run(run())


def test_failed_injection_does_not_leave_run_permanently_starting():
    class BrokenPool(FakePool):
        async def execute(self, work, cancel):
            return WorkerResult("worker_failed")

    async def run():
        c, q, sid, _ = await setup("receiver_under_test", pool=BrokenPool())
        rid = await start(c, sid, "receiver")
        assert decode(await q.read("local", sid, "outcome", run=rid))["state"] == "error"
        assert await start(c, sid, "receiver", key="again") != rid
        assert (await outcomes(q, sid))[-1] == "worker_failed"
        await c.shutdown()

    asyncio.run(run())


def test_cancellation_barrier_is_available_under_byte_pressure():
    async def run():
        pool = GatePool()
        c, q, sid, _ = await setup(pool=pool, quotas=Quotas(session_queued_bytes=530000))
        rid = await start(c, sid)
        await c.mutate("local", Mutation(sid, 1, "message", "message", run=rid, content=b"x"))
        await pool.entered.wait()
        try:
            await c.mutate("local", Mutation(sid, 1, "reset", "reset"))
        finally:
            pool.release.set()
            await drain(c)
        assert decode(await q.read("local", sid))["generation"] == 2
        await c.shutdown()

    asyncio.run(run())


def test_no_unbounded_expired_session_retry_window():
    async def run():
        clock = FakeClock()
        c, q, sid, registration = await setup(clock=clock)
        await start(c, sid)
        clock.now = 900
        await c.expire()
        assert decode(await c.create("local", registration))["session"] != sid
        await c.shutdown()

    asyncio.run(run())


def test_external_clients_use_real_http_and_their_own_xml(tmp_path):
    import sys

    async def run():
        c, q = compose(development_no_memory_cap=True)
        server = await LocalHTTP(c, q, {TOKEN: "local"}, port=0).start()
        credentials = tmp_path / "credentials.json"
        credentials.write_text(json.dumps({TOKEN: "local"}))
        try:
            for script, extra, expected in [
                ("sender.py", ["--stream"], b"accepted"),
                ("receiver.py", ["--decision", "ACCP"], b"accepted"),
                ("receiver.py", ["--decision", "RJCT", "--stream"], b"rejected"),
            ]:
                process = await asyncio.create_subprocess_exec(
                    sys.executable,
                    str(ROOT / "examples/simulator" / script),
                    "--url",
                    f"http://127.0.0.1:{server.port}",
                    "--credentials",
                    str(credentials),
                    *extra,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )
                stdout, stderr = await asyncio.wait_for(process.communicate(), 15)
                assert process.returncode == 0, stderr.decode()
                assert expected in stdout
        finally:
            await server.close()

    asyncio.run(run())


async def open_stream(server, sid, cursor=""):
    reader, writer = await asyncio.open_connection("127.0.0.1", server.port)
    writer.write(
        (
            f"GET /v1/sessions/{sid}/events HTTP/1.1\r\nHost: 127.0.0.1:{server.port}\r\n"
            f"Authorization: Bearer {TOKEN}\r\nLast-Event-ID: {cursor}\r\n\r\n"
        ).encode()
    )
    await writer.drain()
    header = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), 2)
    return int(header.split()[1]), reader, writer


def test_sse_ownership_quota_reset_and_empty_stream_generation():
    async def run():
        c, q, sid, _ = await setup()
        server = await LocalHTTP(c, q, {TOKEN: "local"}, port=0).start()
        writers = []
        try:
            for _ in range(2):
                status, reader, writer = await open_stream(server, sid)
                assert status == 200
                writers.append(writer)
            status, _, writer = await open_stream(server, sid)
            writers.append(writer)
            assert status == 429
            await c.mutate("local", Mutation(sid, 1, "reset", "reset"))
            body = await asyncio.wait_for(reader.read(), 2)
            assert b"obsolete_generation" in body
        finally:
            for writer in writers:
                writer.close()
            await server.close()

    asyncio.run(run())


def test_sse_reconnect_and_slow_consumer_gap():
    class SlowWriter:
        def __init__(self):
            self.output = bytearray()
            self.paused = asyncio.Event()
            self.release = asyncio.Event()
            self.first = True

        def write(self, data):
            self.output.extend(data)

        async def drain(self):
            if self.first:
                self.first = False
                self.paused.set()
                await self.release.wait()

    async def run():
        c, q, sid, _ = await setup(quotas=Quotas(event_count=1))
        server = LocalHTTP(c, q, {TOKEN: "local"})
        initial = await q.read("local", sid, "events")
        writer = SlowWriter()
        stream = asyncio.create_task(server._stream(writer, "local", sid, "", initial))
        await writer.paused.wait()
        rid = await start(c, sid)
        first_cursor = (await events(q, sid))[0]["id"]
        await submit(c, sid, rid)
        writer.release.set()
        await asyncio.wait_for(stream, 2)
        assert b"replay_gap" in writer.output
        assert (await events(q, sid, cursor=first_cursor))[0]["kind"] == "response"
        await c.shutdown()

    asyncio.run(run())


def test_profile_install_pins_old_sessions_and_creation_retries():
    from fednow_simulator.composition import install_profiles

    async def run():
        c, q, sid, registration = await setup(pool=ProcessPool(development_no_memory_cap=True))
        old = decode(await q.read("local", sid))["profile_digest"]
        updated = tuple(
            replace(p, source_digest="reviewed-administrator-revision") for p in c.profiles
        )
        await install_profiles(c, updated)
        current = decode(await q.capabilities())["profile_digest"]
        assert current != old
        assert decode(await q.read("local", sid))["profile_digest"] == old
        assert decode(await c.create("local", registration))["session"] == sid
        new = decode(
            await c.create("local", replace(registration, key="new", profile_digest=current))
        )
        assert new["profile_digest"] == current
        rid = await start(c, sid)
        await submit(c, sid, rid)
        assert (await events(q, sid))[-1]["profile_digest"] == old
        await c.shutdown()

    asyncio.run(run())


def test_queries_have_only_immutable_snapshot_access_and_committed_revision():
    from dataclasses import FrozenInstanceError

    async def run():
        pool = GatePool()
        c, q, sid, _ = await setup(pool=pool)
        rid = await start(c, sid)
        await c.mutate("local", Mutation(sid, 1, "first", "message", run=rid, content=b"x"))
        await pool.entered.wait()
        await c.mutate("local", Mutation(sid, 1, "second", "message", run=rid, content=b"x"))
        view = decode(await q.read("local", sid))
        assert view["command_sequence"] == 1 and view["admission_sequence"] == 3
        snapshot = await q.reader.snapshot("local", sid)
        with pytest.raises(FrozenInstanceError):
            snapshot.generation = 42
        assert type(snapshot.events) is tuple and type(snapshot.records) is tuple
        await c.mutate("local", Mutation(sid, 1, "reset", "reset"))
        assert snapshot.generation == 1
        pool.release.set()
        await drain(c)
        assert decode(await q.read("local", sid))["command_sequence"] == 4
        await c.shutdown()

    asyncio.run(run())


def test_queued_command_quota_delete_and_shutdown_cancel_explicitly():
    async def run():
        pool = GatePool()
        c, q, sid, _ = await setup(pool=pool, quotas=Quotas(pending=2))
        rid = await start(c, sid)
        await c.mutate("local", Mutation(sid, 1, "first", "message", run=rid, content=b"x"))
        await pool.entered.wait()
        await c.mutate("local", Mutation(sid, 1, "second", "message", run=rid, content=b"x"))
        with pytest.raises(Rejection, match="command_quota"):
            await c.mutate("local", Mutation(sid, 1, "third", "message", run=rid, content=b"x"))
        delete = Mutation(sid, 1, "delete", "delete")
        receipt = await c.mutate("local", delete)
        assert await c.mutate("local", delete) == receipt
        with pytest.raises(Rejection, match="session_not_found"):
            await q.read("local", sid)
        pool.release.set()
        await drain(c)
        async with c.owner.transaction() as state:
            assert state.reserved == 0
            assert state.sessions[sid].records["first"].outcome == "cancelled"
            assert state.sessions[sid].records["second"].outcome == "cancelled"
        await c.shutdown()

    asyncio.run(run())


def _crash_child(*args):
    import os

    os._exit(3)


def test_worker_death_recovers(monkeypatch):
    from fednow_simulator.adapters import process

    async def run():
        c, _, _, _ = await setup()
        pool = ProcessPool(development_no_memory_cap=True)
        work = Work("sender", TRANSFER, c.profiles, TIME, "generated", "ACCP")
        with monkeypatch.context() as patch:
            patch.setattr(process, "_child", _crash_child)
            assert (await pool.execute(work, pool.cancellation())).code == "worker_failed"
        assert (await pool.execute(work, pool.cancellation())).code == "valid"

    asyncio.run(run())


def test_cancelled_await_keeps_child_slot_reserved_until_reaped(monkeypatch):
    async def run():
        pool = ProcessPool(development_no_memory_cap=True)
        release = threading.Event()
        lock = threading.Lock()
        count = 0
        maximum = 0

        def run_child(work, cancel):
            nonlocal count, maximum
            with lock:
                count += 1
                maximum = max(count, maximum)
            release.wait(2)
            with lock:
                count -= 1
            return WorkerResult("cancelled")

        monkeypatch.setattr(pool, "_run", run_child)
        tasks = [asyncio.create_task(pool.execute(None, pool.cancellation())) for _ in range(3)]
        for _ in range(100):
            if count == 2:
                break
            await asyncio.sleep(0.005)
        assert count == 2
        tasks[0].cancel()
        await asyncio.sleep(0.02)
        assert count == 2 and not tasks[0].done()
        release.set()
        await asyncio.gather(*tasks, return_exceptions=True)
        assert maximum == 2

    asyncio.run(run())


def test_module_boundaries_and_external_clients():
    import ast
    import sys

    root = ROOT / "packages/simulator/src/fednow_simulator"
    files = [
        *(root / "domain").glob("*.py"),
        *(root / "application").glob("*.py"),
        root / "ports.py",
    ]
    for file in files:
        for node in ast.walk(ast.parse(file.read_text())):
            if isinstance(node, ast.ImportFrom):
                module = node.module or ""
                assert "adapters" not in module.split(".")
                if not node.level:
                    assert module.split(".")[0] in sys.stdlib_module_names or module.startswith(
                        "fednow_iso20022.domain."
                    )
            if isinstance(node, ast.Import):
                assert all(n.name.split(".")[0] in sys.stdlib_module_names for n in node.names)
    source = (root / "application/queries.py").read_text()
    assert ".transaction(" not in source and ".commands import" not in source
    for file in (ROOT / "examples/simulator").glob("*.py"):
        assert (
            "fednow_iso20022" not in file.read_text() and "fednow_simulator" not in file.read_text()
        )


def test_credential_file_permissions_and_launcher_guards(tmp_path, monkeypatch):
    from fednow_simulator.launcher import load_credentials, main

    path = tmp_path / "credentials"
    assert main(["init", "--credentials", str(path)]) == 0
    credentials = load_credentials(path)
    assert len(next(iter(credentials))) >= 32
    assert main(["init", "--credentials", str(path)]) == 1
    path.chmod(0o644)
    with pytest.raises(ValueError):
        load_credentials(path)
    monkeypatch.setenv("WEB_CONCURRENCY", "2")
    with pytest.raises(SystemExit):
        main(["serve", "--credentials", str(path)])
    with pytest.raises(SystemExit):
        main(["serve", "--credentials", str(path), "--host", "0.0.0.0"])


def _exhaust_memory(workload, output, size, memory_bytes):
    import resource

    resource.setrlimit(resource.RLIMIT_AS, (memory_bytes, memory_bytes))
    allocation = bytearray(1024 * 1024 * 1024)
    assert allocation is not None


@pytest.mark.skipif(__import__("sys").platform != "linux", reason="Linux address-space cap only")
def test_simulator_linux_memory_cap_and_recovery(monkeypatch):
    from fednow_simulator.adapters import process

    async def run():
        c, _, _, _ = await setup()
        pool = ProcessPool()
        work = Work("sender", TRANSFER, c.profiles, TIME, "generated", "ACCP")
        with monkeypatch.context() as patch:
            patch.setattr(process, "_child", _exhaust_memory)
            assert (await pool.execute(work, pool.cancellation())).code == "worker_failed"
        assert (await pool.execute(work, pool.cancellation())).code == "valid"

    asyncio.run(run())


def test_raw_http_duplicate_headers_and_json_keys_do_not_leak_data():
    async def run():
        c, q, _, _ = await setup()
        server = await LocalHTTP(c, q, {TOKEN: "local"}, port=0).start()
        try:
            for extra, body in [
                (b"Content-Length: 2\r\n", b"{}"),
                (b"", b'{"SECRET_PII":1,"SECRET_PII":2}'),
                (b"Transfer-Encoding: chunked\r\n", b"{}"),
            ]:
                reader, writer = await asyncio.open_connection("127.0.0.1", server.port)
                writer.write(
                    (
                        f"POST /v1/sessions HTTP/1.1\r\nHost: 127.0.0.1:{server.port}\r\n"
                        f"Authorization: Bearer {TOKEN}\r\nContent-Type: application/json\r\n"
                        f"Content-Length: {len(body)}\r\n"
                    ).encode()
                    + extra
                    + b"\r\n"
                    + body
                )
                await writer.drain()
                response = await asyncio.wait_for(reader.read(), 2)
                assert b"400 Response" in response and b"SECRET_PII" not in response
                assert TOKEN.encode() not in response and b"Traceback" not in response
                writer.close()
                await writer.wait_closed()
        finally:
            await server.close()

    asyncio.run(run())


def test_server_restart_loses_sessions_and_changes_boot():
    async def run():
        c, q, sid, _ = await setup()
        boot = decode(await q.read("local", sid))["boot"]
        await c.shutdown()
        new_c, new_q, new_sid, _ = await setup()
        assert decode(await new_q.read("local", new_sid))["boot"] != boot
        with pytest.raises(Rejection, match="session_not_found"):
            await new_q.read("local", sid)
        await new_c.shutdown()

    asyncio.run(run())


def test_concurrent_exact_retry_admits_once_and_rejects_changed_bytes():
    async def run():
        c, q, sid, _ = await setup()
        rid = await start(c, sid)
        command = Mutation(sid, 1, "same-key", "message", run=rid, content=TRANSFER)
        results = await asyncio.gather(*(c.mutate("local", command) for _ in range(10)))
        assert all(result == results[0] for result in results)
        with pytest.raises(Rejection, match="idempotency_conflict"):
            await c.mutate("local", replace(command, content=TRANSFER + b" "))
        await drain(c)
        assert await outcomes(q, sid) == ["applied", "applied"]
        assert [e["kind"] for e in await events(q, sid)] == ["run_started", "response"]
        await c.shutdown()

    asyncio.run(run())


def test_clock_large_step_keeps_due_order_and_shutdown_cancels_child():
    async def run():
        c, q, sid, _ = await setup()
        rid = await start(c, sid, "delayed")
        await submit(c, sid, rid)
        await c.mutate("local", Mutation(sid, 1, "advance", "advance", seconds=35))
        await drain(c)
        history = await events(q, sid)
        assert history[-1]["kind"] == "response"
        assert datetime.fromisoformat(history[-1]["virtual_time"]).second == 5
        assert decode(await q.read("local", sid))["virtual_time"].endswith("00:00:35+00:00")
        await c.shutdown()
        pool = ProcessPool(development_no_memory_cap=True)
        c, q, sid, _ = await setup(pool=pool)
        rid = await start(c, sid)
        await c.mutate("local", Mutation(sid, 1, "pending", "message", run=rid, content=TRANSFER))
        await asyncio.sleep(0.01)
        await asyncio.wait_for(c.shutdown(), 2)
        assert not c.tasks
        async with c.owner.transaction() as state:
            assert state.reserved == 0
            assert state.sessions[sid].records["pending"].outcome == "cancelled"

    asyncio.run(run())


def test_expiry_invalidates_receipts_even_while_child_is_finishing():
    async def run():
        pool, clock = GatePool(), FakeClock()
        c, q, sid, registration = await setup(pool=pool, clock=clock)
        rid = await start(c, sid)
        command = Mutation(sid, 1, "message", "message", run=rid, content=b"x")
        await c.mutate("local", command)
        await pool.entered.wait()
        clock.now = 900
        await c.expire()
        try:
            with pytest.raises(Rejection, match="session_not_found"):
                await c.mutate("local", command)
            assert decode(await c.create("local", registration))["session"] != sid
        finally:
            pool.release.set()
            await drain(c)
            await c.shutdown()

    asyncio.run(run())


def _wrong_job_child(workload, output, size, memory_bytes):
    from dataclasses import asdict

    record = asdict(WorkerResult("valid", "wrong-job"))
    record["xml"] = ""
    payload = json.dumps({"job_digest": "0" * 64, "result": record}).encode()
    output[: len(payload)] = payload
    size.value = len(payload)


def test_worker_completion_is_bound_to_exact_workload(monkeypatch):
    from fednow_simulator.adapters import process

    async def run():
        c, _, _, _ = await setup()
        pool = ProcessPool(development_no_memory_cap=True)
        monkeypatch.setattr(process, "_child", _wrong_job_child)
        work = Work("sender", TRANSFER, c.profiles, TIME, "generated", "ACCP")
        assert (await pool.execute(work, pool.cancellation())).code == "worker_failed"

    asyncio.run(run())
