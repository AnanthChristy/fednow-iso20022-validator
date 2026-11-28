"""Independent standard-library HTTP client: no SDK or simulator package imports."""

import argparse
import base64
import json
import time
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from uuid import uuid4


def arguments():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8765")
    parser.add_argument("--credentials", required=True, type=Path)
    parser.add_argument("--decision", choices=("ACCP", "RJCT"), default="ACCP")
    parser.add_argument("--stream", action="store_true")
    args = parser.parse_args()
    url = urlsplit(args.url)
    if (
        url.scheme != "http"
        or url.hostname != "127.0.0.1"
        or url.username
        or url.query
        or url.fragment
        or url.path
    ):
        parser.error("Use a local http://127.0.0.1:PORT URL")
    args.token = next(iter(json.loads(args.credentials.read_bytes())))
    return args


def request(args, method, path, data=None):
    body = json.dumps(data).encode() if data is not None else None
    req = Request(
        args.url + path,
        data=body,
        method=method,
        headers={"Authorization": "Bearer " + args.token, "Content-Type": "application/json"},
    )
    with urlopen(req, timeout=5) as response:
        return json.load(response)


def session(args, role):
    caps = request(args, "GET", "/v1/capabilities")
    receipt = request(
        args,
        "POST",
        "/v1/sessions",
        {
            "key": uuid4().hex,
            "role": role,
            "application": "external-client",
            "peer": "synthetic-peer",
            "seed": 42,
            "initial_time": "2026-11-21T00:00:00Z",
            "profile_digest": caps["profile_digest"],
            "policy_digest": caps["policy_digest"],
        },
    )
    return "/v1/sessions/" + receipt["session"]


def command(args, path, suffix, **data):
    return request(args, "POST", path + suffix, {"key": uuid4().hex, "generation": 1, **data})


def wait_event(args, path, kind):
    if args.stream:
        req = Request(
            args.url + path + "/events", headers={"Authorization": "Bearer " + args.token}
        )
        with urlopen(req, timeout=10) as stream:
            while True:
                line = stream.readline(65537)
                if not line or len(line) > 65536:
                    raise RuntimeError("Event stream closed")
                if line.startswith(b"data: "):
                    event = json.loads(line[6:])
                    if event.get("kind") == kind:
                        return event
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        for event in request(args, "GET", path + "/event-history")["events"]:
            if event["kind"] == kind:
                return event
        time.sleep(0.05)
    raise RuntimeError("Exercise timed out")


def submit(args, path, run, xml):
    return command(args, path, "/messages", run=run, xml_base64=base64.b64encode(xml).decode())
