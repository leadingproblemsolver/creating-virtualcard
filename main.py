"""Orchestration boundary completed around the human-authored contract."""

from typing import Dict

from mastercard_client import MastercardClient
from models import OrderRequest
from state import LifecycleState, load_state, save_state, transition_on_provider_result


def handle_cmd(card_request_id: str, cmd: str, payload: dict | None = None) -> Dict:
    st = load_state(card_request_id)

    if cmd == "order_virtual_card":
        if st.state not in {LifecycleState.INITIATED, LifecycleState.FAILED}:
            raise ValueError(
                f"order not allowed from {st.state.value}; "
                "UNKNOWN must be verified before another write"
            )

        req = OrderRequest.from_payload(payload)
        st.state = LifecycleState.ORDERING
        save_state(card_request_id, st)

        provider_result = MastercardClient().order_virtual_card(
            shipment_id=card_request_id,
            request=req,
        )
        new_state, resp = transition_on_provider_result(
            st, cmd=cmd, provider_result=provider_result
        )
        save_state(card_request_id, new_state)
        return resp

    if cmd == "get_card_status":
        provider_result = MastercardClient().get_card_status(card_request_id)
        new_state, resp = transition_on_provider_result(
            st, cmd=cmd, provider_result=provider_result, is_read=True
        )
        save_state(card_request_id, new_state)
        return resp

    raise ValueError(f"Unknown cmd: {cmd}")
