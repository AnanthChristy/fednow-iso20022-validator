"""Supported single-process, loopback-only launcher and private credential provisioning."""

import argparse
import asyncio
import json
import os
import secrets
import signal
import stat
from pathlib import Path

from .adapters.http import LocalHTTP
from .composition import compose


def load_credentials(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077 or info.st_uid != os.getuid():
            raise ValueError("Credentials require an owner-only regular file")
        data = stream.read(4097)
    if len(data) > 4096:
        raise ValueError("Credential file too large")
    value = json.loads(data)
    if not isinstance(value, dict):
        raise ValueError("Invalid credentials")
    return value


async def serve(args):
    commands, queries = compose(development_no_memory_cap=args.development_no_memory_cap)
    server = LocalHTTP(commands, queries, load_credentials(args.credentials), port=args.port)
    await server.start()
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for signum in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(signum, stop.set)
    print(f"Local generic simulator listening on 127.0.0.1:{server.port}", flush=True)
    try:
        while not stop.is_set():
            await commands.expire()
            try:
                await asyncio.wait_for(stop.wait(), 0.2)
            except asyncio.TimeoutError:
                pass
    finally:
        await server.close()


def main(argv=None):
    parser = argparse.ArgumentParser(description="Local generic simulator; no FedNow connection")
    parser.add_argument("action", choices=("init", "serve"))
    parser.add_argument("--credentials", required=True, type=Path)
    parser.add_argument("--host", choices=("127.0.0.1",), default="127.0.0.1")
    parser.add_argument("--workers", type=int, choices=(1,), default=1)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--development-no-memory-cap", action="store_true")
    args = parser.parse_args(argv)
    if os.environ.get("WEB_CONCURRENCY", "1") != "1":
        parser.error("Only one state-owning server process is supported")
    try:
        if args.action == "init":
            fd = os.open(args.credentials, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w") as stream:
                json.dump({secrets.token_urlsafe(32): "local"}, stream)
            print("Private credentials created. Tokens are never printed.")
        else:
            asyncio.run(serve(args))
        return 0
    except (ValueError, OSError):
        print("Simulator configuration or startup failed; check private credentials and platform.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
