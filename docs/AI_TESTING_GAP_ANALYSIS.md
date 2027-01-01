# AI testing: repository audit and design

Baseline: GreatDataLabs/great-generator main at `aa62053` (v0.2.0).
The status column refers to that baseline; the delivery gates below track new work.

| Baseline capability | Status | Reuse or boundary |
| --- | --- | --- |
| Schema, JSON Schema, dbt and dictionary ingestion; reusable advisor plans | Implemented and tested | `api.py`, `schema_inputs.py`, `planning/`; tabular ingestion is not a complete validator for nested JSON tool payloads. |
| Related Pandas/Spark tables, keys, query-aware data | Implemented and tested | `generate_relational`, `query_aware/`; use Pandas locally for small controlled worlds. |
| SQL workloads, predicate witnesses and test manifests | Implemented for a documented subset | `testing/compiler.py`, `testing/query_contract.py`; reuse for later text-to-SQL fixtures, not a general SQL equivalence oracle. |
| Catalog metadata and drift | Partially implemented for this initiative | `integrations/databricks/` provides metadata snapshots, relationships and drift; not a generic generated catalog with verified lineage questions. |
| Cross-model, MongoDB, Cassandra, property graphs and ontology | Implemented for documented subsets | `multimodel/`, `nosql/`, `graph/`, `ontology/`; reuse projections and identities rather than defining another generator. |
| CDC, SCD2 and anomalies | Implemented and tested | `cdc/`, `history.py`, `anomalies/`; row-level anomalies are not tool-failure schedules. |
| Offline planning, optional model advisors, Hugging Face | Implemented for documented providers | `advisors/` and `integrations/huggingface.py`; no model provides authoritative labels. |
| Local and remote MCP | Implemented locally; remote experimental | `mcp/registry.py`, `mcp/server.py`, `mcp/remote/`; do not expose new tools or change transports in the initial slice. Public tenancy remains gated. |
| Skills, examples, exports, coverage and provenance | Implemented and tested in existing domains | `skills/`, `io/manifest.py`, `exporters/`, query and contract coverage reports; extend with dedicated static artifacts. |
| Tool arguments and structured outputs | Missing | Add an opt-in contract witness planner and a separate standards-based validator with a bounded schema subset. |
| Stateful agent tools, fictional policies and outcome oracles | Missing | Reuse relational data; implement isolated state and independent expected outcomes for a single reviewed workflow first. |
| Metadata agents, RAG/GraphRAG, SQL question/result fixtures, multi-agent and native adapters | Planned | Each needs a verifiable oracle and its own tests before advertising support. |

## Delivery gates

1. **Audit:** inspect generation, exports, runtime and tests; record primary-source prior art.
2. **Offline fixtures:** normalize plain, function and MCP tool declarations; generate
   positive and deliberately invalid JSON witnesses; independently revalidate labels;
   publish supported keywords, coverage and unsupported scenarios. No callable imports.
3. **Metadata:** generate a small graph from existing synthetic data/graph infrastructure;
   verify expected answers and evidence paths before labeling them as ground truth.
4. **Retail MVP:** use existing relational generation; define cases, policies and a
   closed simulator separately from a declarative oracle; prove controlled failures
   and unexpected writes are detected. Run notebooks and measure a small local suite.
5. **Later gates:** multi-agent scheduling, RAG/text-to-SQL, optional adapters and
   MCP exposure only after separate verification. Do not change existing defaults.

## Contracts and public surface

```text
Data-only contract -> normalized bounded schema -> witness planner
                                               -> independent validator
                                               -> JSONL + validation/manifest

Existing relational generator -> fictional retail records -> isolated case state
Case definitions -> expected state projection       Simulator -> observed state
                                       Cross-check both -> coverage report
```

New APIs belong to `great_generator.ai_testing`. The generation package stays
unchanged for callers that do not opt in. No external requests, model execution,
production credentials, external service clients, or executable contract fields.
Input files and artifact directories are explicit local paths, not URLs. No
remote exposure, vendor endorsement, or production-readiness claim follows from
local test results.
