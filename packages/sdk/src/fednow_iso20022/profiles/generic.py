"""Composition adapter from the independent schema package to SDK domain values."""

from hashlib import sha256

from fednow_iso20022_schemas import __version__, manifest_bytes, schema_bytes

from ..domain.models import ProfileSnapshot, SchemaAsset


def generic_profile(message_id: str) -> ProfileSnapshot:
    content = schema_bytes(message_id)
    name = message_id + ".xsd"
    return ProfileSnapshot(
        id="generic-credit-transfer-v1/" + message_id,
        version=__version__,
        root_schema=name,
        assets=(SchemaAsset(name, content, sha256(content).hexdigest()),),
        scope="document-structure",
        rule_version="generic-xsd-only-v1",
        source_digest=sha256(manifest_bytes()).hexdigest(),
        excluded_checks=("external code list membership", "business usage rules"),
    )
