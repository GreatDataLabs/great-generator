# API routing

| Intent | API | Evidence |
| --- | --- | --- |
| MCP or function schema, missing and wrong arguments | `generate_tool_call_tests` | `validate()` checks lookup and schema labels |
| Correct and malformed structured JSON | `generate_structured_output_tests` | `validate()` checks parsing and constraints |
| Offline order refund with permissions, retry or rollback | `generate_agent_test_environment` | `session()`, `validate()`, `evaluate()` |

Import from `great_generator.ai_testing`. Schema-based fixtures accept the bounded
documented JSON Schema subset, not free-form business logic. Retail supports one
workflow; no generic agent runtime, RAG, text-to-SQL or multi-agent execution.
For metadata questions and answer evidence choose `metadata-agent-evaluation`,
not this skill. If only a tool or output schema is known, ask for the required
fields, acceptance conditions and permitted invocations rather than inventing
business-state semantics. Retail inputs are a reference date and a bounded
policy override, not executable tool implementations.
