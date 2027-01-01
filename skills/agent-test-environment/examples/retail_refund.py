"""Generate and verify an offline refund retry without writing files."""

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
