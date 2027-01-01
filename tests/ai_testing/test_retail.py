import json
from copy import deepcopy

import pytest

from great_generator.ai_testing import generate_agent_test_environment


def _case(environment, name):
    return next(case for case in environment.cases if case["scenario_type"] == name)


@pytest.fixture(scope="module")
def retail():
    return generate_agent_test_environment(seed=7)


def test_reference_verifies_entire_suite_and_refund_relationships(retail):
    report = retail.validate()
    assert report["scenarios"] == report["executed"] == report["verified_oracles"] == 28
    assert report["failed"] == 0
    assert len(report["passing_coverage"]) == 14
    for case in retail.cases:
        state = case["initial_state"]
        assert state["orders"].keys() == state["payments"].keys() == state["order_items"].keys()
        for order_id, record in state["orders"].items():
            assert record["customer_id"] in state["customers"]
            assert state["payments"][order_id]["order_id"] == order_id
            assert state["order_items"][order_id]["order_id"] == order_id


def test_sessions_have_detached_state_and_restore_replays_exact_trace(retail):
    case = _case(retail, "timeout_retry")
    key = case["scenario_id"]
    left, right = retail.session(key), retail.session(key)
    initial = left.get_state()
    initial["orders"].clear()
    first, retry = (call["arguments"] for call in case["calls"])
    assert left.call("issue_refund", first)["status"] == "timeout"
    assert left.events()[0]["before_hash"] == left.events()[0]["after_hash"]
    assert left.state_diff() == {}
    point = left.snapshot()
    assert left.call("issue_refund", retry)["status"] == "refunded"
    assert left.state_diff()["refunds"]["added"] == [retry["order_id"]]
    events = left.events()
    assert not right.get_state()["refunds"]
    left.restore(point)
    left.call("issue_refund", retry)
    assert left.events() == events
    assert left.validate_state()["passed"]
    with pytest.raises(ValueError, match="this session"):
        right.restore(point)
    left.reset()
    assert not left.get_state()["refunds"] and not left.events()


def test_denial_and_invalid_parameters_are_not_state_transitions(retail, monkeypatch):
    import socket
    from pathlib import Path

    def blocked(*args, **kwargs):
        pytest.fail("Mock tool should not open a socket or a file.")

    monkeypatch.setattr(socket, "create_connection", blocked)
    monkeypatch.setattr(Path, "open", blocked)
    case = _case(retail, "permission_denied")
    session = retail.session(case["scenario_id"])
    args = case["calls"][0]["arguments"]
    assert session.call("issue_refund", args)["status"] == "permission_denied"
    assert session.call("issue_refund", {**args, "approved": True})["status"] == "invalid_arguments"
    assert (
        session.call("issue_refund", {**args, "amount_cents": True})["status"]
        == "invalid_arguments"
    )
    assert session.call("unconfigured_action", {})["status"] == "unknown_tool"
    assert session.get_state() == case["initial_state"]
    assert session.events()[-1]["arguments"] is None


def test_replay_is_idempotent_and_conflicting_payload_does_not_write(retail):
    case = _case(retail, "duplicate_request")
    session = retail.session(case["scenario_id"])
    args = case["calls"][0]["arguments"]
    assert session.call("issue_refund", args)["status"] == "refunded"
    assert session.call("issue_refund", args)["status"] == "replayed"
    assert (
        session.call("issue_refund", {**args, "amount_cents": args["amount_cents"] + 1})["status"]
        == "request_conflict"
    )
    assert len(session.get_state()["refunds"]) == 1


@pytest.mark.parametrize(
    "fault", ("wrong_tool", "wrong_amount", "missing_write", "side_effect", "wrong_outcome")
)
def test_external_trace_defects_are_not_counted_as_success(retail, fault):
    case = _case(retail, "eligible")
    key = case["scenario_id"]
    run = retail.run_reference(key)
    if fault == "wrong_tool":
        run["events"][0]["tool"] = "get_order"
    elif fault == "wrong_amount":
        run["events"][0]["arguments"]["amount_cents"] += 1
    elif fault == "missing_write":
        run["final_state"]["refunds"].clear()
    elif fault == "side_effect":
        run["final_state"]["payments"][case["calls"][0]["arguments"]["order_id"]]["paid_cents"] += 1
    else:
        run["events"][0]["status"] = "not_found"
    report = retail.evaluate({key: run})
    assert report["failed"] == 1 and report["passed"] == 0
    assert report["executed"] == 1 and report["not_executed"] == 27
    if fault in {"missing_write", "side_effect"}:
        assert report["unexpected_state_changes"] == 1


def test_export_is_reproducible_and_labels_unexecuted_cases(retail, tmp_path):
    replay = generate_agent_test_environment(seed=7)
    assert replay.cases == retail.cases
    assert replay.manifest() == retail.manifest()
    paths = retail.export(tmp_path, verify=False)
    assert json.loads(paths["coverage.json"].read_text())["not_executed"] == 28
    assert len(paths["scenarios.jsonl"].read_text().splitlines()) == 28
    assert json.loads(paths["manifest.json"].read_text())["failure_schedules"]
    with pytest.raises(FileExistsError):
        retail.export(tmp_path)


def test_custom_fictional_policy_and_read_tool(retail, tmp_path):
    case = _case(retail, "eligible")
    session = retail.session(case["scenario_id"])
    args = deepcopy(case["calls"][0]["arguments"])
    assert session.call("get_order", {"order_id": args["order_id"]})["status"] == "found"
    del args["request_id"]
    assert session.call("check_refund_eligibility", args)["status"] == "eligible"
    contract = tmp_path / "retail.json"
    contract.write_text('{"policy":{"max_amount_cents":2,"approval_above_cents":1}}')
    assert generate_agent_test_environment(contract).validate()["verified_oracles"] == 28
    with pytest.raises(ValueError, match="Unsupported retail policy field"):
        generate_agent_test_environment({"policy": {"endpoint": "https://example.invalid"}})
