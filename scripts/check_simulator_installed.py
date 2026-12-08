"""Run outside the checkout with all three wheels installed; exercise the real launcher."""

import asyncio
import os
import re
import signal
import sys
import tempfile
from importlib.metadata import distribution, version
from pathlib import Path

import fednow_simulator


async def main():
    assert Path(fednow_simulator.__file__).resolve().is_relative_to(Path(sys.prefix).resolve())
    assert version("fednow-simulator") == "0.1.0"
    package = distribution("fednow-simulator")
    notices = [f for f in package.files if str(f).endswith("licenses/LICENSE")]
    assert len(notices) == 1
    assert "MIT License" in package.locate_file(notices[0]).read_text()
    launcher = Path(sys.executable).parent / "fednow-simulator"
    examples = Path(sys.argv[1])
    with tempfile.TemporaryDirectory() as directory:
        credentials = Path(directory) / "credentials.json"
        init = await asyncio.create_subprocess_exec(
            str(launcher),
            "init",
            "--credentials",
            str(credentials),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await init.communicate()
        assert init.returncode == 0, stderr.decode()
        assert b"Tokens are never printed" in stdout
        args = [str(launcher), "serve", "--credentials", str(credentials), "--port", "0"]
        if sys.platform != "linux":
            args.append("--development-no-memory-cap")
        env = {**os.environ, "WEB_CONCURRENCY": "1"}
        server = await asyncio.create_subprocess_exec(
            *args, env=env, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
        )
        try:
            line = await asyncio.wait_for(server.stdout.readline(), 5)
            match = re.search(rb"127\.0\.0\.1:(\d+)", line)
            assert match, line
            port = match[1].decode()
            for script, extra in [
                ("sender.py", ["--stream"]),
                ("receiver.py", ["--decision", "ACCP"]),
                ("receiver.py", ["--decision", "RJCT", "--stream"]),
            ]:
                client = await asyncio.create_subprocess_exec(
                    sys.executable,
                    str(examples / script),
                    "--url",
                    f"http://127.0.0.1:{port}",
                    "--credentials",
                    str(credentials),
                    *extra,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )
                stdout, stderr = await asyncio.wait_for(client.communicate(), 15)
                assert client.returncode == 0, stderr.decode()
                assert b"Synthetic" in stdout
        finally:
            if server.returncode is None:
                server.send_signal(signal.SIGTERM)
            try:
                _, stderr = await asyncio.wait_for(server.communicate(), 6)
            except asyncio.TimeoutError:
                server.kill()
                await server.communicate()
                raise
            assert server.returncode == 0, stderr.decode()
    print(
        "Installed simulator: private credentials, launcher, external sender/receiver, "
        "SSE and shutdown passed."
    )


if __name__ == "__main__":
    asyncio.run(main())
