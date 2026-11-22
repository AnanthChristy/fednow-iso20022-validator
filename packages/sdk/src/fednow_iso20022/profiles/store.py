"""Local administrator-only snapshot store; not an upload interface.

Root and its parents must be administrator owned. Files are bounded and opened
without following symlinks. Atomic pointer replacement is last-writer-wins.
No compilation cache or deletion: callers own pinned immutable snapshot lifetimes.
"""

import base64
import json
import os
import re
import stat
import tempfile
from dataclasses import asdict
from pathlib import Path

from ..domain.errors import ValidationFailure
from ..domain.models import Code, Limits, ParsedMessage, ProfileSnapshot, SchemaAsset
from ..ports import SchemaValidator

_MAX_FILE = 6 * 1024 * 1024


def _digest(value):
    if not isinstance(value, str) or not re.fullmatch("[0-9a-f]{64}", value):
        raise ValueError("Invalid snapshot digest")
    return value


class SnapshotStore:
    def __init__(self, root: Path, validator: SchemaValidator):
        self.root = Path(root).absolute()
        self.validator = validator
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        if self.root.is_symlink() or not self.root.is_dir():
            raise ValueError("Store root must be an administrator-owned directory")

    def _read(self, name: str) -> bytes:
        fd = os.open(self.root / name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise ValueError("Snapshot must be a regular file")
            content = stream.read(_MAX_FILE + 1)
        if len(content) > _MAX_FILE:
            raise ValueError("Snapshot exceeds storage budget")
        return content

    def _write(self, name: str, content: bytes, *, replace_existing: bool = True):
        fd, temporary = tempfile.mkstemp(prefix=".staging-", dir=self.root)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
            os.chmod(temporary, 0o400)
            if replace_existing:
                os.replace(temporary, self.root / name)
            else:
                # Publish once, atomically. Never overwrite an existing digest path,
                # including a dangling symlink or a concurrently published snapshot.
                os.link(temporary, self.root / name)
        finally:
            Path(temporary).unlink(missing_ok=True)

    def _verify(self, profile: ProfileSnapshot) -> None:
        if (
            len(profile.assets) > 16
            or sum(len(a.content) for a in profile.assets) > 4 * 1024 * 1024
        ):
            raise ValueError("Snapshot exceeds schema budget")
        # Compile through the injected validator. Invalid probe structure is expected.
        try:
            self.validator.validate(ParsedMessage(b"<probe/>"), profile, Limits())
        except ValidationFailure as error:
            if error.code != Code.INVALID_STRUCTURE:
                raise ValueError("Snapshot schema compilation failed") from None

    def stage(self, profile: ProfileSnapshot) -> str:
        self._verify(profile)
        record = asdict(profile)
        for asset in record["assets"]:
            asset["content"] = base64.b64encode(asset["content"]).decode("ascii")
        payload = json.dumps(record, sort_keys=True).encode()
        if len(payload) > _MAX_FILE:
            raise ValueError("Snapshot exceeds storage budget")
        name = profile.digest + ".json"
        try:
            self._write(name, payload, replace_existing=False)
        except FileExistsError:
            self.load(profile.digest)  # Never silently repair tampered content.
        return profile.digest

    def load(self, digest: str) -> ProfileSnapshot:
        record = json.loads(self._read(_digest(digest) + ".json"))
        record["assets"] = tuple(
            SchemaAsset(a["name"], base64.b64decode(a["content"], validate=True), a["sha256"])
            for a in record["assets"]
        )
        record["excluded_checks"] = tuple(record["excluded_checks"])
        profile = ProfileSnapshot(**record)
        if profile.digest != digest:
            raise ValueError("Snapshot manifest integrity failure")
        if (
            len(profile.assets) > 16
            or sum(len(a.content) for a in profile.assets) > 4 * 1024 * 1024
        ):
            raise ValueError("Snapshot exceeds schema budget")
        return profile

    def activate(self, digest: str) -> None:
        self._verify(self.load(digest))
        self._write("active", _digest(digest).encode("ascii"))

    def current(self) -> ProfileSnapshot:
        return self.load(self._read("active").decode("ascii"))
