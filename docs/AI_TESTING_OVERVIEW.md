# Synthetic AI and Agentic Test Environments

Generate offline fixtures from tool schemas, verify lineage questions against a
fictional catalog, or run a repeatable retail refund workflow. No LLM, API key,
GPU, or hosted testing service is needed.

| Start with | Use |
| --- | --- |
| [Tool-call fixtures](TOOL_CALL_TEST_DATA.md) | Test structured arguments and unavailable tool names |
| [Structured outputs](STRUCTURED_OUTPUT_TESTING.md) | Test JSON parsing and field constraints |
| [Metadata questions](METADATA_AGENT_EVALUATION.md) | Test ownership, data classification, lineage and edge-removal impact |
| [Retail environment](AGENT_TEST_ENVIRONMENTS.md) | Test permissions, refunds, retry, rollback and protected state |
| [Evaluation and evidence](AGENT_EVALUATION_REPORTS.md) | Distinguish generated fixtures, executed traces and verified outcomes |

```text
 Tool / output schema --> Witness planning --> Independent schema validation
 Metadata graph -------> Questions ---------> Independent graph verification
 Related retail rows --> Mock tool session -> Expected vs observed state
                                                    |
                                           JSONL, reports, manifests
```

From the source checkout use `pip install -e ".[ai-testing]"` for schema-based
fixtures. The metadata and retail workflows use the base package. See the
[security scope](AI_TESTING_SECURITY.md), [repo audit](AI_TESTING_GAP_ANALYSIS.md),
[implementation status](AI_TESTING_IMPLEMENTATION_STATUS.md), and
[prior art](../research/AI_AGENT_TESTING_PRIOR_ART.md).

**Implemented:** offline schema validation, catalog reasoning fixtures and the
single-threaded retail MVP. **Partial:** failure injection is a fixed retail
schedule, not a general failure simulator. **Planned:** multi-agent handoffs,
RAG/GraphRAG, reference SQL testsets, arbitrary environment contracts, hosted
evaluation adapters and AI-testing MCP tools. None of these are exposed through
existing MCP transports in this change.
