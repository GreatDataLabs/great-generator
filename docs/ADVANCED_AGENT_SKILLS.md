# Advanced Agent Skills

**Unreleased source preview.** From a source checkout containing these skills,
install the library and any needed extras. The two metadata workflows and the
retail simulator are not in the v0.2.0 PyPI wheel.

```bash
python -m pip install -e ".[ai-testing,ontology]"
python skills/multimodel-consistency-tests/examples/retail_multimodel.py
python skills/ontology-shacl-test-data/examples/shacl_fixture.py --negative
python skills/agent-test-environment/examples/retail_refund.py
python skills/synthetic-metadata-catalog/examples/enterprise_catalog.py
python skills/metadata-agent-evaluation/examples/lineage_questions.py
```

The extras are only needed for JSON Schema fixture validation (`ai-testing`)
and RDF/SHACL (`ontology`). Choose a whole directory from the
[skill index](../skills/README.md) and follow the
[client-specific installation guide](AGENT_SKILLS.md#client-specific-locations-not-an-interoperability-certification).
Tools and destinations still need separate authorization. None of the examples
above requires an agent, model, database, credentials, or active network connection.

| What you want verified | Workflow | Evidence to inspect |
| --- | --- | --- |
| The same customer and order in SQL, MongoDB, Cassandra or Neo4j-compatible outputs | [Cross-model consistency](../skills/multimodel-consistency-tests/SKILL.md) | Identity and attribute agreement, entity and edge counts, every requested projection. RDF also available with the extra. |
| RDF customers satisfy a known shape; a missing value fails | [Ontology and SHACL](../skills/ontology-shacl-test-data/SKILL.md) | Target population and actual SHACL result, plus the exact negative violation. No full OWL reasoning. |
| A denied refund leaves state alone and retry does not double-write | [Agent test environment](../skills/agent-test-environment/SKILL.md) | Mock decisions, event sequence, state assertions, and nonexecuted counts. For schema-only tests see the tool contract example. |
| Assets in a fictional catalog, without questions or data rows | [Synthetic metadata catalog](../skills/synthetic-metadata-catalog/SKILL.md) | Namespace and table counts, owner labels and valid table/dashboard endpoints. |
| Reference answers and paths for evaluating a catalog assistant | [Metadata agent evaluation](../skills/metadata-agent-evaluation/SKILL.md) | Independently checked lookups, reachability and edge-removal evidence. No model judge or live-agent execution. |

### Where the boundary is

- **Single representation or supplied SQL?** Use `relational-test-fixtures` for
  keys in relational tables, or `query-test-data` for a supported supplied
  workload. Query witness data does not translate prose to SQL or certify
  equivalence between arbitrary candidate queries.
- **Metadata or data?** A fictional inventory is not a Unity Catalog connection,
  column lineage trace, measured profile, or schema history. For an explicitly
  authorized Unity Catalog metadata-first flow, see
  [Databricks](DATABRICKS_AGENT_SKILL.md).
- **Metadata QA or RAG?** There is no document/chunk/answer grounding oracle,
  so an evaluation skill for RAG is not included.
- **Retail or agent orchestration?** The retail simulator exercises one isolated
  workflow. There is no general handoff, concurrency, or shared-state oracle.

Return objects and small evidence summaries by default. Before exporting,
confirm the exact scratch target, use non-overwrite behavior where supported,
and record the version, configuration, fingerprint, seed, engine, runtime
dependencies, validated checks, skipped checks, and actual artifact paths.
See [the implementation audit](NEW_AGENT_SKILLS_IMPLEMENTATION_AUDIT.md),
[MCP mapping](AGENT_SKILLS_MCP_MAPPING.md), and
[evaluation protocol](AGENT_SKILLS_EVALUATION.md).
