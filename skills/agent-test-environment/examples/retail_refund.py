"""Generate and verify an offline refund retry without writing files."""

import json
from importlib.metadata import version

from great_generator import __version__
from great_generator.ai_testing import generate_agent_test_environment


def run_example(seed: int = 7) -> dict:
    environment = generate_agent_test_environment(seed=seed)
    case = next(case for case in environment.cases if case["scenario_type"] == "timeout_retry")
    case_id = case["scenario_id"]
    result = environment.run_reference(case_id)
    assert [event["status"] for event in result["events"]] == ["timeout", "refunded"]
    report = environment.evaluate({case_id: result})
    assert report["passed"] == 1 and report["not_executed"] == 27
    return report


def run_permission_example(seed: int = 7) -> dict:
    environment = generate_agent_test_environment(seed=seed)
    case = next(case for case in environment.cases if case["scenario_type"] == "permission_denied")
    session = environment.session(case["scenario_id"])
    before = session.get_state()
    snapshot = session.snapshot()
    for call in case["calls"]:
        session.call(call["tool"], call["arguments"])
    assert [event["status"] for event in session.events()] == ["permission_denied"]
    assert before == session.get_state()
    report = environment.evaluate(
        {case["scenario_id"]: {"events": session.events(), "final_state": session.get_state()}}
    )
    assert report["passed"] == 1 and report["failed"] == 0
    session.restore(snapshot)
    assert session.events() == [] and session.get_state() == before
    rollback = next(
        case for case in environment.cases if case["scenario_type"] == "tool_error_rollback"
    )
    rollback_id = rollback["scenario_id"]
    attempted = environment.run_reference(rollback_id)
    assert [event["status"] for event in attempted["events"]] == ["tool_error"]
    assert attempted["final_state"] == environment.session(rollback_id).get_state()
    assert environment.evaluate({rollback_id: attempted})["passed"] == 1
    return {
        **environment.manifest(),
        "great_generator_version": __version__,
        "skill_version": "1.1",
        "engine": "offline-retail",
        "dependencies": {"pandas": version("pandas"), "numpy": version("numpy")},
        "artifact_paths": [],
        "validation": {
            "scenario_id": case["scenario_id"],
            "security_boundary": "permission_denied",
            "state_unchanged": True,
            "snapshot_restored": True,
            "fault_rollback_scenario_id": rollback_id,
            "fault_rollback_state_unchanged": True,
            "not_executed": report["not_executed"],
        },
    }


if __name__ == "__main__":
    retry = run_example()
    print(
        json.dumps({"timeout_retry_passed": retry["passed"], **run_permission_example()}, indent=2)
    )
