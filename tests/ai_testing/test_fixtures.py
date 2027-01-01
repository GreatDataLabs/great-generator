import json

import pytest

from great_generator.ai_testing import generate_structured_output_tests, generate_tool_call_tests

pytest.importorskip("jsonschema")

SCHEMA = {
    "type": "object",
    "properties": {
        "status": {"type": "string", "enum": ["OPEN", "CLOSED"]},
        "request": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "minimum": 1, "maximum": 4},
                "days": {
                    "type": "array",
                    "items": {"type": "string", "format": "date"},
                    "minItems": 1,
                    "maxItems": 2,
                },
                "note": {"type": "string", "minLength": 2, "maxLength": 5},
            },
            "required": ["limit", "days"],
            "additionalProperties": False,
        },
    },
    "required": ["status", "request"],
    "additionalProperties": False,
}


def test_nested_structured_outputs_cover_valid_invalid_and_boundary_cases(tmp_path):
    result = generate_structured_output_tests(SCHEMA, cases=36, seed=8)
    report = result.validate()
    assert report["passed"] and report["verified"] == 36
    assert report["coverage"].keys() >= {
        "valid",
        "missing_required",
        "wrong_type",
        "invalid_enum",
        "extra_property",
        "at_minimum",
        "at_maximum",
        "outside_minimum",
        "outside_maximum",
        "bad_format",
        "too_few_items",
        "too_many_items",
        "optional_omitted",
        "malformed_json",
        "too_short",
        "too_long",
    }
    assert not report["not_sampled"]
    paths = result.export(tmp_path)
    assert len(paths["cases.jsonl"].read_text().splitlines()) == 36
    assert json.loads(paths["manifest.json"].read_text()) == result.manifest()
    with pytest.raises(FileExistsError):
        result.export(tmp_path)
    assert result.export(tmp_path, overwrite=True) == paths


def test_tool_adapters_and_seed_repeatability(tmp_path):
    tools = [
        {"name": "lookup_mcp", "inputSchema": SCHEMA},
        {"type": "function", "function": {"name": "lookup_openai", "parameters": SCHEMA}},
        {"name": "lookup_plain", "schema": SCHEMA},
    ]
    path = tmp_path / "tools.json"
    path.write_text(json.dumps({"tools": tools}), encoding="utf-8")
    result = generate_tool_call_tests(path, cases=60, seed=42)
    repeat = generate_tool_call_tests(list(reversed(tools)), cases=60, seed=42)
    other = generate_tool_call_tests(tools, cases=60, seed=43)
    assert result.cases == repeat.cases
    assert result.manifest() == repeat.manifest()
    assert result.manifest()["fixture_fingerprint"] != other.manifest()["fixture_fingerprint"]
    assert "lookup_mcp:unknown_tool" in result.validate()["coverage"]
    assert result.validate()["executed_tools"] == 0
    for case in result.cases:
        if case["expected_outcome"] == "valid":
            assert case["expected_tool"] == case["tool_name"]
            assert case["expected_arguments"] == case["arguments"]
    result.cases[0]["expected_arguments"] = {}
    assert not result.validate()["passed"]
    with pytest.raises(ValueError, match="fail label validation"):
        result.export(tmp_path / "invalid")


@pytest.mark.parametrize(
    ("schema", "message"),
    [
        ({"type": "string", "$ref": "https://example.invalid/remote"}, "unsupported keywords"),
        ({"type": "string", "pattern": ".*"}, "unsupported keywords"),
        ({"type": "string", "maximum": 5}, "unsupported keywords"),
        ({"type": "array"}, "expected a JSON object"),
        ({"type": "array", "items": {"type": "number"}, "maxItems": 100}, "minItems"),
        ({"type": "object", "required": ["absent"]}, "required keys"),
        ({"type": "integer", "minimum": 0.1, "maximum": 0.8}, "no supported witness"),
        ({"type": "string", "enum": [4]}, "No enum candidate"),
        ({"type": "number", "minimum": 10, "maximum": 0}, "minimum is greater"),
    ],
)
def test_unsupported_or_unsatisfiable_contracts_fail_closed(schema, message):
    with pytest.raises(ValueError, match=message):
        generate_structured_output_tests(schema)


def test_reports_unsampled_variants_and_supports_valid_only():
    result = generate_structured_output_tests(
        {"type": "integer", "minimum": 2, "maximum": 3},
        cases=1,
        include_invalid=False,
    )
    assert result.validate()["not_sampled"] == ["at_maximum", "at_minimum"]
    assert result.cases[0]["expected_outcome"] == "valid"


def test_general_and_format_validation_without_network(monkeypatch):
    import socket

    from great_generator.ai_testing._schemas import validator

    def blocked(*args, **kwargs):
        pytest.fail("An offline fixture must not open a network connection.")

    monkeypatch.setattr(socket, "create_connection", blocked)
    result = generate_structured_output_tests({"type": "string", "format": "date-time"})
    assert result.validate()["passed"]
    check = validator({"type": "string", "format": "date-time"})
    assert not check.is_valid("2025-01-01T12:00:00+00:60")
    assert not check.is_valid("2025-02-30T12:00:00Z")
    assert check.is_valid("2025-02-28T12:00:00Z")


def test_limits_and_no_remote_file_resolution(tmp_path):
    with pytest.raises(ValueError, match="cases must be"):
        generate_structured_output_tests(SCHEMA, cases=1001)
    with pytest.raises(ValueError, match="not a URL"):
        generate_tool_call_tests("https://example.invalid/tools.json")
    duplicated = tmp_path / "duplicate.json"
    duplicated.write_text('{"type":"integer","type":"string"}', encoding="utf-8")
    with pytest.raises(ValueError, match="Duplicate JSON member"):
        generate_structured_output_tests(duplicated)
