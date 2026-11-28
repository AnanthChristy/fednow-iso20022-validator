"""Restricted local HTTP/1.1 transport, one request per connection, no proxy mode.

Only Content-Length framing is supported; compression, chunking, pipelining and
browser origins are rejected. Header/body/read/write/connection budgets are fixed.
Transport bookkeeping contains no session state; all use cases go through CQRS.
"""

import asyncio
import base64
import hmac
import json
import re
from datetime import datetime
from urllib.parse import parse_qs, urlsplit

from ..domain.model import CreateSession, Mutation, Rejection, View


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def fields(body, required, optional=()):
    if (
        not isinstance(body, dict)
        or not set(required) <= body.keys()
        or not body.keys() <= set(required) | set(optional)
    ):
        raise Rejection(400, "invalid_fields")


class LocalHTTP:
    def __init__(self, commands, queries, credentials, *, port=8765):
        if not 0 <= port <= 65535 or not 1 <= len(credentials) <= 4:
            raise ValueError("Invalid local server configuration")
        if any(
            not re.fullmatch(r"[A-Za-z0-9_-]{32,128}", token)
            or not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", principal)
            for token, principal in credentials.items()
        ):
            raise ValueError("Invalid credentials")
        self.commands, self.queries = commands, queries
        self.credentials, self.port = dict(credentials), port
        self.server = None
        self.connections = set()
        self.streams = {}
        self.closing = False

    async def start(self):
        self.server = await asyncio.start_server(
            self._handle, "127.0.0.1", self.port, limit=16384, backlog=16
        )
        self.port = self.server.sockets[0].getsockname()[1]
        return self

    async def close(self):
        self.closing = True
        if self.server:
            self.server.close()
            await self.server.wait_closed()
        for writer in tuple(self.connections):
            writer.close()
        await self.commands.shutdown()

    def _principal(self, headers):
        value = headers.get("authorization", "")
        for token, principal in self.credentials.items():
            if hmac.compare_digest(value, "Bearer " + token):
                return principal
        raise Rejection(401, "unauthorized")

    async def _send(self, writer, status, view):
        headers = (
            f"HTTP/1.1 {status} Response\r\nContent-Type: application/json\r\n"
            f"Content-Length: {len(view.data)}\r\nConnection: close\r\nCache-Control: no-store\r\n"
            "X-Content-Type-Options: nosniff\r\n"
        )
        if status == 429:
            headers += "Retry-After: 1\r\n"
        writer.write(headers.encode() + b"\r\n" + view.data)
        await asyncio.wait_for(writer.drain(), 2)

    async def _handle(self, reader, writer):
        if self.closing or len(self.connections) >= 8:
            # Bounded immediate rejection; do not allocate a body reader or await a slow client.
            payload = b'{"error":"connection_quota"}'
            status = 503 if self.closing else 429
            writer.write(
                (
                    f"HTTP/1.1 {status} Response\r\nContent-Length: {len(payload)}\r\n"
                    "Retry-After: 1\r\nConnection: close\r\n\r\n"
                ).encode()
                + payload
            )
            writer.close()
            return
        self.connections.add(writer)
        streaming = False
        try:
            header = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), 3)
            if len(header) > 16384:
                raise Rejection(413, "headers_too_large")
            lines = header.decode("ascii").split("\r\n")
            request = lines[0].split(" ")
            if (
                len(request) != 3
                or request[2] != "HTTP/1.1"
                or request[0] not in ("GET", "POST", "DELETE")
            ):
                raise Rejection(400, "invalid_request")
            method, target, _ = request
            if (
                len(target) > 512
                or not target.startswith("/")
                or target.startswith("//")
                or "#" in target
                or "%" in target.split("?", 1)[0]
            ):
                raise Rejection(400, "invalid_target")
            headers = {}
            for line in lines[1:-2]:
                name, separator, value = line.partition(":")
                if (
                    not separator
                    or not re.fullmatch("[A-Za-z0-9-]+", name)
                    or name.lower() in headers
                ):
                    raise Rejection(400, "invalid_headers")
                if any(ord(c) < 32 or ord(c) == 127 for c in value):
                    raise Rejection(400, "invalid_headers")
                headers[name.lower()] = value.strip()
            if headers.get("host") != f"127.0.0.1:{self.port}" or "origin" in headers:
                raise Rejection(403, "local_boundary")
            if any(key in headers for key in ("transfer-encoding", "content-encoding", "expect")):
                raise Rejection(400, "unsupported_framing")
            raw_length = headers.get("content-length", "0")
            if not re.fullmatch("[0-9]{1,8}", raw_length):
                raise Rejection(400, "invalid_length")
            length = int(raw_length)
            if length > 2 * 1024 * 1024:
                raise Rejection(413, "body_too_large")
            if method == "GET" and length:
                raise Rejection(400, "unexpected_body")
            if target == "/health" and method == "GET":
                await self._send(writer, 200, View.of({"alive": True}))
                return
            principal = self._principal(headers)  # Authenticate before reading body.
            body = {}
            if method in ("POST", "DELETE"):
                if headers.get("content-type") != "application/json" or not length:
                    raise Rejection(400, "json_body_required")
                data = await asyncio.wait_for(reader.readexactly(length), 3)
                body = json.loads(
                    data,
                    object_pairs_hook=_object,
                    parse_constant=lambda _: (_ for _ in ()).throw(ValueError()),
                )
            split = urlsplit(target)
            params = parse_qs(split.query, keep_blank_values=True, strict_parsing=True)
            if any(key != "cursor" or len(value) != 1 for key, value in params.items()):
                raise Rejection(400, "invalid_query")
            if split.path.endswith("/events") and method == "GET":
                match = re.fullmatch(r"/v1/sessions/([a-f0-9]{32})/events", split.path)
                if not match:
                    raise Rejection(404, "route_not_found")
                cursor = params.get("cursor", [headers.get("last-event-id", "")])[0]
                sid = match[1]
                initial = await self.queries.read(principal, sid, "events", cursor)
                key = (principal, sid)
                if self.streams.get(key, 0) >= 2:
                    raise Rejection(429, "stream_quota")
                self.streams[key] = self.streams.get(key, 0) + 1
                streaming = True
                try:
                    await self._stream(writer, principal, sid, cursor, initial)
                finally:
                    self.streams[key] -= 1
                    if not self.streams[key]:
                        del self.streams[key]
                return
            status, view = await self.dispatch(principal, method, split.path, body, params)
            await self._send(writer, status, view)
        except Rejection as error:
            if not streaming:
                await self._safe_error(writer, error.status, error.code)
        except (ValueError, TypeError, UnicodeError, RecursionError, asyncio.LimitOverrunError):
            if not streaming:
                await self._safe_error(writer, 400, "invalid_request")
        except (asyncio.TimeoutError, asyncio.IncompleteReadError, ConnectionError, OSError):
            pass
        except Exception:
            if not streaming:
                await self._safe_error(writer, 500, "internal_error")
        finally:
            self.connections.discard(writer)
            writer.close()
            try:
                await asyncio.wait_for(writer.wait_closed(), 1)
            except (OSError, asyncio.TimeoutError):
                pass

    async def _safe_error(self, writer, status, code):
        try:
            await self._send(writer, status, View.of({"error": code}))
        except (OSError, asyncio.TimeoutError):
            pass

    async def _stream(self, writer, principal, sid, cursor, initial):
        writer.write(
            b"HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\n"
            b"Cache-Control: no-store\r\nConnection: close\r\n\r\n"
        )
        batch = initial
        initial_value = json.loads(initial.data)
        if not cursor:
            cursor = f"{initial_value['boot']}:{sid}:{initial_value['generation']}:0"
        while not self.closing:
            for event in json.loads(batch.data)["events"]:
                cursor = event["id"]
                writer.write(("id: " + cursor + "\ndata: " + json.dumps(event) + "\n\n").encode())
                await asyncio.wait_for(writer.drain(), 2)
            writer.write(b": heartbeat\n\n")
            await asyncio.wait_for(writer.drain(), 2)
            await asyncio.sleep(0.1)
            try:
                batch = await self.queries.read(principal, sid, "events", cursor)
            except Rejection as error:
                writer.write(
                    ("event: closed\ndata: " + json.dumps({"error": error.code}) + "\n\n").encode()
                )
                await asyncio.wait_for(writer.drain(), 2)
                return

    async def dispatch(self, principal, method, path, body, params):
        if params and not (method == "GET" and path.endswith("/event-history")):
            raise Rejection(400, "invalid_query")
        if path == "/v1/capabilities" and method == "GET":
            return 200, await self.queries.capabilities()
        if path == "/v1/sessions" and method == "POST":
            fields(
                body,
                (
                    "key",
                    "role",
                    "application",
                    "peer",
                    "seed",
                    "initial_time",
                    "profile_digest",
                    "policy_digest",
                ),
            )
            if not isinstance(body["initial_time"], str) or len(body["initial_time"]) > 40:
                raise Rejection(400, "invalid_time")
            command = CreateSession(
                **{**body, "initial_time": datetime.fromisoformat(body["initial_time"])}
            )
            return 202, await self.commands.create(principal, command)
        match = re.fullmatch(r"/v1/sessions/([a-f0-9]{32})(.*)", path)
        if not match:
            raise Rejection(404, "route_not_found")
        sid, suffix = match.groups()
        if method == "GET":
            kinds = {"": "status", "/event-history": "events", "/evidence": "evidence"}
            if suffix in kinds:
                return 200, await self.queries.read(
                    principal, sid, kinds[suffix], params.get("cursor", [""])[0]
                )
            outcome = re.fullmatch(r"/runs/([A-Za-z0-9_.-]{1,64})/outcome", suffix)
            if outcome:
                return 200, await self.queries.read(principal, sid, "outcome", run=outcome[1])
        commands = {
            ("POST", "/runs"): ("start", ("scenario",)),
            ("POST", "/messages"): ("message", ("run", "xml_base64")),
            ("POST", "/clock/advance"): ("advance", ("seconds",)),
            ("POST", "/reset"): ("reset", ()),
            ("DELETE", ""): ("delete", ()),
        }
        if (method, suffix) not in commands:
            raise Rejection(404, "route_not_found")
        kind, required = commands[(method, suffix)]
        fields(body, ("generation", "key", *required))
        values = dict(body)
        if kind == "message":
            encoded = values.pop("xml_base64")
            if not isinstance(encoded, str) or len(encoded) > 1398104:
                raise Rejection(413, "xml_too_large")
            values["content"] = base64.b64decode(encoded, validate=True)
        return 202, await self.commands.mutate(principal, Mutation(sid, kind=kind, **values))
