"""Check mock tool arguments and structured responses without calling a tool."""

import json
from importlib.metadata import version

from great_generator.ai_testing import generate_structured_output_tests, generate_tool_call_tests

SCHEMA = {
    "type": "object",
    "properties": {"decision": {"type": "string", "enum": ["review", "allow"]}},
    "required": ["decision"],
    "additionalProperties": False,
}


def run_example(seed=7):
    fixtures = {
        "tool_arguments": generate_tool_call_tests(
            [{"name": "mock_decision", "parameters": SCHEMA}], cases=12, seed=seed
        ),
        "structured_output": generate_structured_output_tests(SCHEMA, cases=12, seed=seed),
    }
    reports = {name: fixture.validate() for name, fixture in fixtures.items()}
    assert all(report["passed"] and report["verified"] == 12 for report in reports.values())
    return {
        "validation": reports,
        "manifests": {name: fixture.manifest() for name, fixture in fixtures.items()},
        "skill_version": "1.1",
        "engine": "offline-schema-validation",
        "dependencies": {"jsonschema": version("jsonschema")},
        "artifact_paths": [],
    }


if __name__ == "__main__":
    print(json.dumps(run_example(), indent=2))
