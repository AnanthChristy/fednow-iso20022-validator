"""Explicit builder inputs; no clock, generated identifiers, or settlement inference."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal


@dataclass(frozen=True)
class CreditTransfer:
    message_id: str
    created_at: datetime
    end_to_end_id: str
    amount: Decimal
    currency: str
    debtor_name: str
    debtor_agent_bic: str
    creditor_name: str
    creditor_agent_bic: str
    settlement_method: str
    charge_bearer: str


@dataclass(frozen=True)
class TransactionStatus:
    message_id: str
    created_at: datetime
    original_message_id: str
    original_message_name: str
    original_end_to_end_id: str
    transaction_status: str
    proprietary_reason: str | None = None
