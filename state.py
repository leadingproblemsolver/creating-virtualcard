from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import Enum
import json
import os
from pathlib import Path
from typing import Any, Dict


class LifecycleState(str, Enum):
    INITIATED = "initiated"
    ORDERING = "ordering"
    PROVISIONED = "provisioned"
    UNKNOWN = "unknown"
    FAILED = "failed"
    VERIFIED = "verified"


@dataclass
class ShipmentState:
    shipment_id: str
    state: LifecycleState = LifecycleState.INITIATED
    provider_order_id: str | None = None
    virtual_card_reference: str | None = None
    masked_pan: str | None = None
    last_error: str | None = None


def _db_path() -> Path:
    return Path(os.getenv("VCARD_STATE_FILE", ".virtual_card_state.json"))


def _read_all() -> Dict[str, Any]:
    path = _db_path()
    if not path.exists():
        return {}
    return json.loads(path.read_text())


def load_state(shipment_id: str) -> ShipmentState:
    raw = _read_all().get(shipment_id)
    if raw is None:
        return ShipmentState(shipment_id=shipment_id)
    raw["state"] = LifecycleState(raw["state"])
    return ShipmentState(**raw)


def save_state(shipment_id: str, st: ShipmentState) -> None:
    data = _read_all()
    row = asdict(st)
    row["state"] = st.state.value
    data[shipment_id] = row
    path = _db_path()
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True))
    tmp.replace(path)


def transition_on_provider_result(
    st: ShipmentState,
    cmd: str,
    provider_result: dict,
    is_read: bool = False,
):
    if cmd == "order_virtual_card":
        outcome = provider_result.get("outcome")
        if outcome == "success":
            st.state = LifecycleState.PROVISIONED
            st.provider_order_id = provider_result.get("provider_order_id")
            st.virtual_card_reference = provider_result.get("virtual_card_reference")
            st.masked_pan = provider_result.get("masked_pan")
            st.last_error = None
            return st, {
                "state": st.state.value,
                "provider_order_id": st.provider_order_id,
                "virtual_card_reference": st.virtual_card_reference,
                "masked_pan": st.masked_pan,
            }
        if outcome == "unknown":
            st.state = LifecycleState.UNKNOWN
            st.last_error = provider_result.get("error_message", "ambiguous provider outcome")
            return st, {
                "state": st.state.value,
                "error_code": "UNKNOWN_PROVIDER_OUTCOME",
                "error_message": st.last_error,
            }

        st.state = LifecycleState.FAILED
        st.last_error = provider_result.get("error_message", "provider rejected request")
        return st, {
            "state": st.state.value,
            "error_code": provider_result.get("error_code", "PROVIDER_ERROR"),
            "error_message": st.last_error,
        }

    if cmd == "get_card_status":
        if not provider_result.get("ok"):
            return st, {
                "state": st.state.value,
                "error_code": provider_result.get("error_code", "STATUS_LOOKUP_FAILED"),
            }

        status = str(provider_result.get("status", "")).upper()
        ref = provider_result.get("virtual_card_reference")
        if status in {"ACTIVE", "PROVISIONED", "READY"} and ref:
            st.state = LifecycleState.VERIFIED
            st.virtual_card_reference = ref
            st.provider_order_id = provider_result.get("provider_order_id") or st.provider_order_id
            st.masked_pan = provider_result.get("masked_pan") or st.masked_pan

        return st, {
            "state": st.state.value,
            "provider_status": status or None,
            "virtual_card_reference": st.virtual_card_reference,
        }

    raise ValueError(f"Unknown command: {cmd}")
