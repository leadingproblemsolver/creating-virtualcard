# orchestrates commands; keeps invariants centralized


"""
Canonical truth:
What exact evidence proves the virtual card exists?

The right validated I/Os passed through tests with the API, DB systems behind the virtual card system
The right invariants like verifiable provider-id
Invariant:
What must never happen twice?

Transactions (payments), entering your details unless request was explicitly rejected or returned by provider

UNKNOWN:
What event creates an ambiguous outcome?
Unknown provider-id from API calls, unknwon trnsaction_id

Verification:
What independent Mastercard-side observation would move ORDERED/UNKNOWN → VERIFIED?
presence of authorization, user_id, device_id, transaction_id, valid payments, presence of the right invariant safeguard structure.

"""





"""
Entry points / command handlers.

Invariant focus:
- Validate inputs ASAP
- Translate successfully the "cmd" + local idenitifiers into provider calls with the right safeguards embedded in pipeline
- Update local lifecycle state edxactly once / provider-response -- no repeat
- Return consistent, aligned response shape
"""

from typing import Dict
from models import OrderRequest, OrderResponse
from state import (
    LifecycleState,
    load_state,
    save_state,
    transition_on_provider_result,
)
from mastercard_client import MastercardClient


def handle_cmd(shipment_id: str, cmd: str, payload: dict | None = None) -> Dict:
    # 1) Load current state (so commands are idempotent / safe)
    st = load_state(shipment_id)

    # 2) Route by cmd
    if cmd == "order_virtual_card":
        # Build a typed request from raw payload
        req = OrderRequest.from_payload(payload)

        # Optional: enforce state invariants (e.g., can't order twice)
        # Example:
        if st.state not in {LifecycleState.INITIATED, LifecycleState.RETRYABLE}: 
            raise ValueError(...)

        client = MastercardClient()
        provider_result = client.order_virtual_card(
            shipment_id=shipment_id,
            request=req,
        )

        # 3) Transition local state based on provider result
        new_state, resp = transition_on_provider_result(
            st, cmd=cmd, provider_result=provider_result
        )

        # 4) Persist and return consistent response
        save_state(shipment_id, new_state)
        return resp

    elif cmd == "get_card_status":
        # Invariant: never mutate state on a pure "read"
        client = MastercardClient()
        provider_result = client.get_card_status(shipment_id)

        # Optionally: transition state if provider reports progress
        new_state, resp = transition_on_provider_result(
            st, cmd=cmd, provider_result=provider_result, is_read=True
        )
        save_state(shipment_id, new_state)
        return resp

    else:
        raise ValueError(f"Unknown cmd: {cmd}")
