# AI testing implementation status

This branch delivers an offline MVP, not the entire agent-testing roadmap.
The package name and released version are unchanged.

| Phase | Status | Evidence |
| --- | --- | --- |
| 0. Audit and prior art | Implemented | [Repository audit](AI_TESTING_GAP_ANALYSIS.md), [primary-source review](../research/AI_AGENT_TESTING_PRIOR_ART.md) |
| 1. Tool calls and structured outputs | Implemented for a bounded subset | `generate_tool_call_tests`, `generate_structured_output_tests`, schema validator, JSONL and coverage |
| 2. Synthetic metadata evaluation | Implemented for a small fictional catalog | `generate_metadata_agent_tests`, path and answer verification, counterfactual edge removal |
| 3. Stateful environment | Implemented for retail refunds | `generate_agent_test_environment`, 28 default reference cases across 14 families, local results |
| 4. Failure injection and multi-agent | Partial | Offline timeout/retry, staged-write rollback and idempotency in retail. No general scheduler, handoffs or concurrency. |
| 5. RAG, GraphRAG and text-to-SQL | Planned | Reuse the property graph and SQL contract compiler, but verify separate evidence and results before release. |
| 6. Integrations | Partial | Agent Skill and static artifact export. Native evaluation adapters, Hugging Face-specific helpers and new MCP tools remain planned. |
| 7. Research and documentation | Partial | Local trace-mutation smoke script, two executable notebook demos and preview documentation. No comparative experiment or release. |

## Reproduce locally

```bash
python -m pip install -e ".[dev,ai-testing]"
python -m pytest tests/ai_testing tests/test_agent_skills.py
python scripts/validate_examples.py
python scripts/validate_skills.py
python examples/synthetic_enterprise_agent_testing/run_demo.py
python benchmarks/ai_testing/run_smoke.py
```

The only new optional dependency is `jsonschema` for the schema fixtures.
The simulator reuses `generate_relational` and the generation manifest;
metadata uses the existing `PropertyGraph` representation and structural
validation. The simulated runtime and the expected outcomes are separate.

For the next phase, define a deterministic, framework-independent handoff
contract and scheduler and verify failures using held-out mutations. Do not
expose the new simulation tools over MCP until authorization, quotas, artifact
ownership and appropriate isolation have an independently tested design.
