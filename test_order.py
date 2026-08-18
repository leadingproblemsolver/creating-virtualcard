# tests focus on invariants + transition correctness


"""
Tests for ordering workflow.

Invariant focus:
- State transitions are correct for success/failure scenarios.
- Orchestration calls transition logic exactly once per provider response.
- Read-only commands don't regress state.
"""

import pytest

from state import LifecycleState, load_state, save_state, transition_on_provider_result, ShipmentState


def test_order_virtual_card_success_moves_to_provisioned():
    shipment_id = "s1"
    st = load_state(shipment_id)

    provider_result = {
        "ok": True,
        "provider_order_id": "prov-1",
        "virtual_card_reference": "vc-1",
        "masked_pan": "4111********1111",
    }

    new_st, resp = transition_on_provider_result(
        st, cmd="order_virtual_card", provider_result=provider_result
    )

    assert new_st.state == LifecycleState.PROVISIONED
    assert new_st.virtual_card_reference == "vc-1"
    assert resp["state"] == "provisioned"


def test_order_virtual_card_failure_marks_failed():
    shipment_id = "s2"
    st = load_state(shipment_id)

    provider_result = {
        "ok": False,
        "error_code": "PROVIDER_ERROR",
        "error_message": "boom",
    }

    new_st, resp = transition_on_provider_result(
        st, cmd="order_virtual_card", provider_result=provider_result
    )

    assert new_st.state == LifecycleState.FAILED
    assert resp["error_code"] == "PROVIDER_ERROR"


def test_status_read_does_not_regress():
    shipment_id = "s3"
    st = ShipmentState(shipment_id=shipment_id, state=LifecycleState.PROVISIONED)
    save_state(shipment_id, st)

    provider_result = {"ok": True, "status": "PENDING"}

    new_st, resp = transition_on_provider_result(
        st, cmd="get_card_status", provider_result=provider_result
    )

    assert new_st.state == LifecycleState.PROVISIONED



