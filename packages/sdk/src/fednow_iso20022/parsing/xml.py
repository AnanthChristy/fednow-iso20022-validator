"""Parser adapter producing the stable immutable message DTO, not an XML tree."""

from lxml import etree

from .._xml_support import preflight, xml_parser
from ..domain.errors import ValidationFailure
from ..domain.models import Code, Limits, ParsedMessage


class SafeXmlParser:
    def parse(self, content: bytes, limits: Limits) -> ParsedMessage:
        preflight(content, limits)
        try:
            etree.fromstring(content, xml_parser())
        except (etree.LxmlError, ValueError):
            raise ValidationFailure(Code.MALFORMED_XML) from None
        return ParsedMessage(content)
