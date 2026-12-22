# Great Generator 0.2.0

**Release date:** 2026-12-22
**Package:** `great-generator`
**Import:** `great_generator`

Great Generator 0.2.0 expands the project from schema-first generation into
contract-driven and multi-model synthetic data workflows. Existing schema, domain,
relational, Pandas, and Spark APIs remain supported.

## Highlights

- Compile a documented SQL `SELECT` subset into deterministic predicate, boundary,
  NULL-semantics, and join-coverage datasets with explicit coverage reports.
- Generate datasets from Databricks Unity Catalog metadata using notebook Spark,
  Databricks SDK authentication, snapshots, or offline fixtures.
- Use optional workflow skills and validated examples for local Pandas, Databricks,
  Microsoft Fabric, Snowflake, and cloud-storage workflows.
- Convert generated Pandas and relational outputs to Hugging Face Dataset objects,
  create responsible dataset cards, and optionally use local Transformers models for
  design-time planning. Models do not generate rows.
- Generate nested MongoDB-style documents from supported `$jsonSchema` contracts,
  including common BSON-oriented types, references, anomalies, validation, JSONL,
  and Extended JSON export.
- Generate Cassandra-style tables from the documented CQL subset with composite
  partition keys, clustering columns, collections, partition profiles, and validation.
- Generate RDF instances from explicit RDF/OWL declarations, validate supported
  SHACL shapes, and create deterministic synthetic ontology structures through the
  optional `ontology` extra.
- Generate Neo4j-compatible property-graph node and relationship artifacts.
- Generate relational, document, wide-column, property-graph, and RDF projections
  from one canonical contract while preserving logical identities and shared values.
- Use an experimental Streamable HTTP MCP resource-server path with external
  OAuth/JWKS verification, audience/resource validation, exact Host/Origin allowlists,
  bounded requests, and per-tool authorization scopes.

## Installation

```bash
pip install --upgrade great-generator==0.2.0
```

Optional integrations remain separate from the base install:

```bash
pip install "great-generator[databricks]"
pip install "great-generator[cloud]"
pip install "great-generator[hf]"
pip install "great-generator[transformers]"
pip install "great-generator[mongodb]"
pip install "great-generator[cassandra]"
pip install "great-generator[ontology]"
pip install "great-generator[mcp-remote]"  # Python 3.11+
```

Property-graph generation and Neo4j-compatible artifacts are included in the base
package and do not require a Neo4j driver.

## Multi-model example

```python
from great_generator import generate_multimodel

result = generate_multimodel(
    contract={
        "entities": {
            "Customer": {
                "id_attribute": "customer_id",
                "attributes": {
                    "customer_id": "string",
                    "customer_name": "string",
                    "email": "string",
                },
            }
        }
    },
    rows={"Customer": 1000},
    targets=["relational", "mongodb", "cassandra", "neo4j"],
    seed=42,
)

assert result.validate_consistency()["passed"]
```

## Compatibility and safety

- New capabilities are additive; existing defaults remain unchanged.
- Database writes are opt-in and constrained to documented writer APIs.
- Remote MCP generation tools return bounded artifacts and do not expose database
  write operations.
- Great Generator creates synthetic data. It does not anonymize, mask, de-identify,
  or transform production records.
- Row counts and benchmark fixtures are not performance guarantees. Results depend on
  schema complexity, optional integrations, memory, storage, and compute resources.

## Explicitly deferred

- DynamoDB, Azure Cosmos DB, OpenSearch, and Redis adapters remain planned until each
  has complete generation, validation, examples, and tests.
- Public multi-tenant remote MCP deployment remains gated on durable jobs,
  tenant-aware artifact storage, quotas, identity-provider integration testing, and
  protocol conformance.
- Full OWL reasoning, unrestricted SQL/CQL/Cypher execution, and automatic production
  database administration are outside this release.

See [CHANGELOG.md](../CHANGELOG.md) for the complete list of additions and changes.
