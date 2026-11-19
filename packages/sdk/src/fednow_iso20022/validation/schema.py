"""Compile only administrator-approved immutable schema bytes, without filesystem IO."""

from lxml import etree

from .._xml_support import preflight, xml_parser
from ..domain.errors import ValidationFailure
from ..domain.models import Code, Limits, ParsedMessage, ProfileSnapshot, Status


class _BundleResolver(etree.Resolver):
    def __init__(self, assets):
        super().__init__()
        self.assets = assets

    def resolve(self, url, public_id, context):
        # Exact identifiers only: no URI normalization, traversal, symlinks or fallback.
        name = url.removeprefix("bundle:///")
        if url not in (name, "bundle:///" + name) or name not in self.assets:
            raise ValidationFailure(Code.SCHEMA_CONFIGURATION, Status.ERROR)
        return self.resolve_string(self.assets[name], context, base_url="bundle:///" + name)


class BundledSchemaValidator:
    def validate(self, document: ParsedMessage, profile: ProfileSnapshot, limits: Limits) -> None:
        if not isinstance(document, ParsedMessage):
            raise ValidationFailure(Code.INTERNAL_ERROR, Status.ERROR)
        if (
            len(profile.assets) > 16
            or sum(len(a.content) for a in profile.assets) > 4 * 1024 * 1024
        ):
            raise ValidationFailure(Code.SCHEMA_CONFIGURATION, Status.ERROR)
        assets = {a.name: a.content for a in profile.assets}
        try:
            for content in assets.values():
                # Trusted-schema budgets are independent of message input policy.
                preflight(content, Limits())
            parser = xml_parser(_BundleResolver(assets))
            for name, content in assets.items():
                checked = etree.fromstring(content, parser, base_url="bundle:///" + name)
                for element in checked.iter():
                    if element.tag in (
                        "{http://www.w3.org/2001/XMLSchema}include",
                        "{http://www.w3.org/2001/XMLSchema}import",
                        "{http://www.w3.org/2001/XMLSchema}redefine",
                    ):
                        location = element.get("schemaLocation")
                        if location is not None and location not in assets:
                            raise ValidationFailure(Code.SCHEMA_CONFIGURATION, Status.ERROR)
            root = etree.fromstring(
                assets[profile.root_schema], parser, base_url="bundle:///" + profile.root_schema
            )
            schema = etree.XMLSchema(root)
        except (ValidationFailure, etree.LxmlError, OSError, ValueError):
            raise ValidationFailure(Code.SCHEMA_CONFIGURATION, Status.ERROR) from None
        try:
            # Revalidate the DTO at this adapter boundary; alternate parsers need no lxml type.
            preflight(document.content, limits)
            tree = etree.fromstring(document.content, xml_parser())
            valid = schema.validate(tree)
        except (etree.LxmlError, ValueError):
            raise ValidationFailure(Code.INTERNAL_ERROR, Status.ERROR) from None
        if not valid:
            raise ValidationFailure(Code.INVALID_STRUCTURE)
