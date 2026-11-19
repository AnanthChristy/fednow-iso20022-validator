"""Bounded preflight before tree allocation; no promise of hard in-process limits."""

from xml.parsers import expat

from lxml import etree

from .domain.errors import ValidationFailure
from .domain.models import Code, Limits, Status


def preflight(content: bytes, limits: Limits) -> None:
    if type(content) is not bytes:
        raise ValidationFailure(Code.MALFORMED_XML)
    if len(content) > limits.max_bytes:
        raise ValidationFailure(Code.INPUT_LIMIT)
    parser = expat.ParserCreate()
    texts = []
    elements = 0

    def declaration(version, encoding, standalone):
        if encoding and encoding.upper().replace("-", "") not in (
            "UTF8",
            "UTF16",
            "UTF16LE",
            "UTF16BE",
        ):
            raise ValidationFailure(Code.UNSUPPORTED_ENCODING, Status.UNAVAILABLE)

    def start(name, attrs):
        nonlocal elements
        elements += 1
        texts.append(0)
        if (
            len(texts) > limits.max_depth
            or elements > limits.max_elements
            or len(attrs) > limits.max_attributes
        ):
            raise ValidationFailure(Code.INPUT_LIMIT)

    def text(value):
        if texts:
            texts[-1] += len(value.encode("utf-8"))
            if texts[-1] > limits.max_text:
                raise ValidationFailure(Code.INPUT_LIMIT)

    def forbidden(*args):
        raise ValidationFailure(Code.DTD_FORBIDDEN)

    parser.XmlDeclHandler = declaration
    parser.StartElementHandler = start
    parser.EndElementHandler = lambda name: texts.pop()
    parser.CharacterDataHandler = text
    parser.StartDoctypeDeclHandler = forbidden
    parser.ExternalEntityRefHandler = forbidden
    try:
        for index in range(0, len(content), 4096):
            parser.Parse(content[index : index + 4096], False)
        parser.Parse(b"", True)
    except (expat.ExpatError, LookupError, ValueError):
        raise ValidationFailure(Code.MALFORMED_XML) from None


class _DenyResolver(etree.Resolver):
    def resolve(self, url, public_id, context):
        raise ValidationFailure(Code.DTD_FORBIDDEN)


def xml_parser(resolver=None):
    parser = etree.XMLParser(
        resolve_entities=False,
        load_dtd=False,
        no_network=True,
        huge_tree=False,
        recover=False,
        remove_comments=False,
    )
    parser.resolvers.add(resolver if resolver is not None else _DenyResolver())
    return parser
