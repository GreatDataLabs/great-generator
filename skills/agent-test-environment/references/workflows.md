# API routing

| Intent | API | Evidence |
| --- | --- | --- |
| MCP or function schema, missing and wrong arguments | `generate_tool_call_tests` | `validate()` checks lookup and schema labels |
| Correct and malformed structured JSON | `generate_structured_output_tests` | `validate()` checks parsing and constraints |
| Downstream tables or dashboards in a fictional catalog | `generate_metadata_agent_tests` | `validate_ground_truth()` checks answers and paths |
| Offline order refund with permissions, retry or rollback | `generate_agent_test_environment` | `session()`, `validate()`, `evaluate()` |

Import from `great_generator.ai_testing`. Schema-based fixtures accept the bounded
documented JSON Schema subset, not free-form business logic. Retail supports one
workflow; no generic agent runtime, RAG, text-to-SQL or multi-agent execution.
