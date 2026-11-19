"""Independent, standard-library-only, immutable official artifact reader."""

import hashlib
import json
from importlib.resources import files

__version__ = "1.0.0"
MESSAGE_IDS = ("pacs.008.001.08", "pacs.002.001.10")


def manifest_bytes() -> bytes:
    content = files(__package__).joinpath("data/manifest.json").read_bytes()
    if (
        hashlib.sha256(content).hexdigest()
        != "b3fca0c3f10e61b0da1c8b510fde70ba7d973d9fec38f4c9c558237444fb0ebe"
    ):
        raise ValueError("Schema manifest integrity failure")
    return content


def schema_bytes(message_id: str) -> bytes:
    if message_id not in MESSAGE_IDS:
        raise ValueError("Unsupported generic message version")
    manifest = json.loads(manifest_bytes())
    if manifest["release"] != __version__:
        raise ValueError("Schema release mismatch")
    # Verify the complete release, including the redistribution license.
    for name in (*[m + ".xsd" for m in MESSAGE_IDS], "SWIFTStandards_LIC_OUT_V5_.pdf"):
        content = files(__package__).joinpath("data/" + name).read_bytes()
        if hashlib.sha256(content).hexdigest() != manifest["assets"][name]["sha256"]:
            raise ValueError("Schema release integrity failure")
        if name == message_id + ".xsd":
            selected = content
    return selected
