# Great Generator Agent Skills

Reusable workflow instructions, small deterministic helpers and executable examples.
These are optional source-distributed resources, not a second generation engine.
Start with [installation and usage](../docs/AGENT_SKILLS.md).

| Skill | Developer request | Entry point |
|---|---|---|
| Schema test data | "Generate fixtures from this contract" | [schema-test-data](schema-test-data/SKILL.md) |
| Query test data | "Make this SQL test hit its filters and joins" | [query-test-data](query-test-data/SKILL.md) |
| Relational fixtures | "Keep these tables' PK/FKs consistent" | [relational-test-fixtures](relational-test-fixtures/SKILL.md) |
| Pipeline test pack | "Give me happy, boundary, CDC and history cases" | [data-pipeline-test-pack](data-pipeline-test-pack/SKILL.md) |
| Schema regression | "What fixtures change with this schema?" | [schema-change-regression](schema-change-regression/SKILL.md) |
| Databricks test data | "Create Spark fixtures for a disposable Delta target" | [databricks-test-data](databricks-test-data/SKILL.md) |

The six original offline examples are fixture-tested. Databricks Spark/Delta
execution needs a compatible runtime; live clients have not been evaluated.

## Advanced workflows — unreleased source preview

Use a checkout with these resources. The v0.2.0 wheel does not include the new
retail and metadata APIs. The examples have offline fixture tests; live-client
discovery and routing are not tested.

| Skill | Example request | Optional dependency / offline checks |
| --- | --- | --- |
| [Agent test environment](agent-test-environment/SKILL.md) | "Show that a denied refund leaves state unchanged" | `ai-testing` for schema fixtures only; mock state, retry, permission and payload checks |
| [Multi-model consistency](multimodel-consistency-tests/SKILL.md) | "Put these customer IDs in SQL and MongoDB" | `ontology` for RDF only; identity, attributes, target counts and endpoints |
| [Ontology and SHACL](ontology-shacl-test-data/SKILL.md) | "Verify RDF customers, then make a deliberate minCount violation" | `ontology`; target population, conformance and expected rejection |
| [Synthetic metadata catalog](synthetic-metadata-catalog/SKILL.md) | "Create a fictional inventory with dashboard lineage" | None; asset counts, namespaces and graph references |
| [Metadata agent evaluation](metadata-agent-evaluation/SKILL.md) | "Give me impact questions and evidence paths" | None; verified answers, question coverage and separate oracle labels |

Copy an entire selected skill directory, including its references/examples/scripts,
into your agent's supported skill location. Sibling skills are optional; routing
never assumes they are installed. The top-level `evaluations` folder is a maintainer
test resource, not an installable skill. No skills are installed by `pip install` alone.

Run the source-checkout checks:

```bash
python scripts/validate_skills.py
pytest tests/test_agent_skills.py tests/test_advanced_agent_skills.py
```

See [evaluations](evaluations/README.md), [advanced workflows](../docs/ADVANCED_AGENT_SKILLS.md),
[current MCP mapping](../docs/AGENT_SKILLS_MCP_MAPPING.md), and the
[Databricks guide](../docs/DATABRICKS_AGENT_SKILL.md). The repository MIT license
applies to these resources. Review helpers before execution; skill discovery does
not authorize writes, database access, uploads or destructive operations.
