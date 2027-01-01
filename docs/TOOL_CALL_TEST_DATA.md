# Offline tool-call test data

Install the opt-in schema validator: `pip install "great-generator[ai-testing]"`
(install from the current checkout until released).

```python
from great_generator.ai_testing import generate_tool_call_tests

fixtures = generate_tool_call_tests(
    [
        {
            "name": "get_order",
            "inputSchema": {
                "type": "object",
                "properties": {"order_id": {"type": "integer", "minimum": 1}},
                "required": ["order_id"],
                "additionalProperties": False,
            },
        }
    ],
    cases=12,
    seed=7,
)
assert fixtures.validate()["passed"]
fixtures.export("tool-test-fixtures")
```

Input accepts plain `schema`, MCP `inputSchema`, OpenAI-style
`function.parameters`, a `tools` wrapper, or an explicit local JSON file.
There is no function introspection, callback, endpoint, or tool execution.
An accepted fixture is a valid payload for a declared tool. It is **not** a
claim that free-form user language has a uniquely correct tool or argument.

Fixture rows include the submitted tool and arguments, expected outcome,
optional expected validator keyword, and the expected tool/arguments for valid
calls. Unavailable-tool cases are negative lookup tests. JSONL, schema,
provenance and coverage files are exported together and are not overwritten by
default. A low case count can leave eligible variants unsampled; repeated
witnesses are possible and do not constitute statistical diversity.

See [structured-output testing](STRUCTURED_OUTPUT_TESTING.md) for supported schema
keywords, resource limits and how labels are verified. Business permission and
tool behavior require a stateful simulator rather than schema validity alone.
