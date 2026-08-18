from state import LifecycleState, ShipmentState, transition_on_provider_result


def test_success_moves_to_provisioned():
    st = ShipmentState("s1", LifecycleState.ORDERING)
    result = {
        "outcome": "success",
        "provider_order_id": "prov-1",
        "virtual_card_reference": "vc-1",
        "masked_pan": "4111********1111",
    }
    new_st, resp = transition_on_provider_result(st, "order_virtual_card", result)
    assert new_st.state == LifecycleState.PROVISIONED
    assert new_st.virtual_card_reference == "vc-1"
    assert resp["state"] == "provisioned"


def test_timeout_is_unknown_not_failed():
    st = ShipmentState("s2", LifecycleState.ORDERING)
    result = {"outcome": "unknown", "error_message": "timeout"}
    new_st, resp = transition_on_provider_result(st, "order_virtual_card", result)
    assert new_st.state == LifecycleState.UNKNOWN
    assert resp["error_code"] == "UNKNOWN_PROVIDER_OUTCOME"


def test_explicit_rejection_is_failed():
    st = ShipmentState("s3", LifecycleState.ORDERING)
    result = {"outcome": "failed", "error_code": "400", "error_message": "bad request"}
    new_st, resp = transition_on_provider_result(st, "order_virtual_card", result)
    assert new_st.state == LifecycleState.FAILED


def test_status_read_never_regresses_provisioned():
    st = ShipmentState("s4", LifecycleState.PROVISIONED, virtual_card_reference="vc-1")
    result = {"ok": True, "status": "PENDING"}
    new_st, _ = transition_on_provider_result(st, "get_card_status", result, is_read=True)
    assert new_st.state == LifecycleState.PROVISIONED


def test_independent_status_can_verify_card():
    st = ShipmentState("s5", LifecycleState.UNKNOWN)
    result = {
        "ok": True,
        "status": "ACTIVE",
        "virtual_card_reference": "vc-5",
        "provider_order_id": "ord-5",
    }
    new_st, resp = transition_on_provider_result(st, "get_card_status", result, is_read=True)
    assert new_st.state == LifecycleState.VERIFIED
    assert resp["state"] == "verified"
