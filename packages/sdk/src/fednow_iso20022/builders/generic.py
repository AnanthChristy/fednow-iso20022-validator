"""Small deterministic builder subset. XSD validity is not payment acceptance."""

from datetime import datetime, timezone
from decimal import Decimal
from xml.etree.ElementTree import Element, SubElement, tostring

from ..domain.generic_contract import POLICY_VERSION, RULE_VERSION, SCHEMA_RELEASE
from ..domain.messages import CreditTransfer, TransactionStatus
from ..domain.models import Limits, ParsedMessage, ProfileSnapshot
from ..ports import SchemaValidator


def _text(parent, name, value):
    if not isinstance(value, str) or not 1 <= len(value) <= 140:
        raise ValueError("Builder text must contain 1–140 characters")
    node = SubElement(parent, name)
    node.text = value
    return node


def _timestamp(value):
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("An explicit timezone-aware creation time is required")
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


class GenericMessageBuilder:
    """Inject a SchemaValidator port; never loads profiles or starts processes."""

    def __init__(self, validator: SchemaValidator):
        self.validator = validator

    def build(self, message: CreditTransfer | TransactionStatus, profile: ProfileSnapshot) -> bytes:
        if type(message) is CreditTransfer:
            message_type, root_name = "pacs.008.001.08", "FIToFICstmrCdtTrf"
        elif type(message) is TransactionStatus:
            message_type, root_name = "pacs.002.001.10", "FIToFIPmtStsRpt"
        else:
            raise ValueError("Unsupported builder input")
        if (
            profile.id != "generic-credit-transfer-v1/" + message_type
            or profile.root_schema != message_type + ".xsd"
            or profile.scope != "document-structure"
            or profile.version != SCHEMA_RELEASE
            or profile.rule_version != RULE_VERSION
            or profile.policy_version != POLICY_VERSION
        ):
            raise ValueError("Builder/profile version mismatch")
        document = Element("Document", xmlns="urn:iso:std:iso:20022:tech:xsd:" + message_type)
        body = SubElement(document, root_name)
        group = SubElement(body, "GrpHdr")
        _text(group, "MsgId", message.message_id)
        _text(group, "CreDtTm", _timestamp(message.created_at))
        if isinstance(message, CreditTransfer):
            amount = message.amount
            if (
                type(amount) is not Decimal
                or not amount.is_finite()
                or len(amount.as_tuple().digits) > 18
                or not -5 <= amount.as_tuple().exponent <= 18
                or amount <= 0
                or amount >= Decimal("1e18")
            ):
                raise ValueError("Amount requires a positive bounded Decimal (up to 5 decimals)")
            _text(group, "NbOfTxs", "1")
            _text(SubElement(group, "SttlmInf"), "SttlmMtd", message.settlement_method)
            tx = SubElement(body, "CdtTrfTxInf")
            _text(SubElement(tx, "PmtId"), "EndToEndId", message.end_to_end_id)
            amount_node = _text(tx, "IntrBkSttlmAmt", format(amount, "f"))
            if not isinstance(message.currency, str) or len(message.currency) != 3:
                raise ValueError("Currency requires a three-letter code")
            amount_node.set("Ccy", message.currency)
            _text(tx, "ChrgBr", message.charge_bearer)
            _text(SubElement(tx, "Dbtr"), "Nm", message.debtor_name)
            for name, bic in (
                ("DbtrAgt", message.debtor_agent_bic),
                ("CdtrAgt", message.creditor_agent_bic),
            ):
                _text(SubElement(SubElement(tx, name), "FinInstnId"), "BICFI", bic)
            _text(SubElement(tx, "Cdtr"), "Nm", message.creditor_name)
        else:
            original = SubElement(body, "OrgnlGrpInfAndSts")
            _text(original, "OrgnlMsgId", message.original_message_id)
            _text(original, "OrgnlMsgNmId", message.original_message_name)
            tx = SubElement(body, "TxInfAndSts")
            _text(tx, "OrgnlEndToEndId", message.original_end_to_end_id)
            _text(tx, "TxSts", message.transaction_status)
            if message.proprietary_reason is not None:
                reason = SubElement(SubElement(tx, "StsRsnInf"), "Rsn")
                _text(reason, "Prtry", message.proprietary_reason)
        # XML parsers normalize literal CR/CRLF. Character references preserve the
        # caller's exact text (including IDs and reasons) across the wire.
        content = tostring(document, encoding="utf-8", xml_declaration=True).replace(
            b"\r", b"&#13;"
        )
        self.validator.validate(ParsedMessage(content), profile, Limits())
        return content
