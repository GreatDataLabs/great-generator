# Offline structured-output fixtures

```python
from great_generator.ai_testing import generate_structured_output_tests

fixtures = generate_structured_output_tests(
    {"type": "object", "properties": {"status": {"type": "string", "enum": ["OPEN"]}},
     "required": ["status"], "additionalProperties": False},
    cases=12,
)
assert fixtures.validate()["verified"] == 12
```

The planner constructs a valid witness, makes local changes, and checks the labels
using an independent Draft 2020-12 validator. The raw `output_text` exercises JSON
parsing as well as schema validation. No model text is used to label expected output.

| Supported | Scope |
| --- | --- |
| Types | One explicit type per node: object, array, string, integer, number, boolean or null |
| Objects | Properties, declared required fields, boolean additionalProperties |
| Arrays | Homogeneous items and bounded item counts |
| Strings | Length bounds, calendar dates and timezone-bearing date-times (no leap seconds) |
| Scalars | Bounded enums and inclusive numeric minimum/maximum |
| Cases | Valid output, omitted required or optional fields, extra fields, type/enum/format errors, bounds, malformed JSON |

Local JSON files and in-memory schemas are supported. References (including
local refs), regex/patterns, combinators, tuple arrays, custom formats and
general Pydantic schemas are not. Simple schemas exported from a Pydantic
model may work if they fit the subset. Unsupported keywords fail explicitly.
Contracts are limited to 128 KiB, six levels of nesting, 24 properties per
object, eight array items, 256 characters per generated string, and 256 expanded
schema nodes. At most 1,000 scenarios and 8 MiB of fixture payload may be
generated per call. These are offline fixture limits, not an isolation sandbox
for arbitrary Python callers.

`validate()` reports independently verified cases, missing coverage and
unavailable mutation variants. It does not execute or grade an agent.
