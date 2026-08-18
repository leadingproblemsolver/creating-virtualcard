from dataclasses import dataclass
from typing import Any, Dict


@dataclass(frozen=True)
class OrderRequest:
    """Provider payload is intentionally opaque until copied from Mastercard's live use-case docs."""
    payload: Dict[str, Any]

    @classmethod
    def from_payload(cls, payload: dict | None) -> "OrderRequest":
        if not isinstance(payload, dict) or not payload:
            raise ValueError("order payload must be a non-empty JSON object")
        return cls(payload=dict(payload))


@dataclass(frozen=True)
class OrderResponse:
    state: str
    provider_order_id: str | None = None
    virtual_card_reference: str | None = None
    masked_pan: str | None = None
    error_code: str | None = None
    error_message: str | None = None

    def as_dict(self) -> Dict[str, Any]:
        return {k: v for k, v in self.__dict__.items() if v is not None}
