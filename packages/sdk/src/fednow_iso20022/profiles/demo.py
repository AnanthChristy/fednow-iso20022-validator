"""Explicitly illustrative profile; separate from the official generic ISO profiles."""

from hashlib import sha256
from importlib.resources import files

from ..domain.models import ProfileSnapshot, SchemaAsset


def demo_profile() -> ProfileSnapshot:
    content = files("fednow_iso20022").joinpath("data/demo_payment.xsd").read_bytes()
    return ProfileSnapshot(
        "legacy-demo",
        "1",
        "demo_payment.xsd",
        (SchemaAsset("demo_payment.xsd", content, sha256(content).hexdigest()),),
    )
