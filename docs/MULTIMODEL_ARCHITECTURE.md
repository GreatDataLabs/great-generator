# Multi-model architecture

Great Generator generates canonical synthetic entities once, then projects the
same logical identities and shared values into database-specific representations.

```mermaid
flowchart TB
    A[SQL / JSON / CQL / RDF / semantic contracts] --> B[Canonical entity model]
    B --> C[Deterministic generation engine]
    C --> D[Identity registry]
    D --> R[Relational tables]
    D --> M[MongoDB documents]
    D --> W[Cassandra wide-column rows]
    D --> G[Property graph]
    D --> O[RDF graph]
    R --> V[Cross-model validator]
    M --> V
    W --> V
    G --> V
    O --> V
    V --> P[Manifest and consistency report]
    P --> API[Python / CLI]
    P --> LMCP[Local MCP: stdio]
    P --> RMCP[Remote MCP: Streamable HTTP]
```

## Design boundaries

- The canonical model stores logical identity, attributes, relationships,
  generation hints and provenance. It is not a universal database metamodel.
- Target adapters own physical differences. MongoDB may embed data; Cassandra may
  denormalize; RDF uses IRIs; graph output uses nodes and edges.
- Target adapters never regenerate shared values. This keeps one customer stable
  across every projection.
- Expected denormalization is reported separately from actual inconsistency.
- Existing Pandas, Spark and domain APIs are unchanged.

## Canonical contract

```python
from great_generator import generate_multimodel

contract = {
    "name": "retail",
    "entities": {
        "Customer": {
            "id_attribute": "customer_id",
            "id_prefix": "C",
            "attributes": {
                "customer_id": "string",
                "customer_name": {
                    "type": "string",
                    "semantic_type": "customer_name",
                },
            },
        },
        "Order": {
            "id_attribute": "order_id",
            "attributes": {
                "order_id": "string",
                "customer_id": "string",
                "amount": "double",
            },
        },
    },
    "relationships": [{
        "name": "PLACED",
        "source_entity": "Order",
        "target_entity": "Customer",
        "source_attribute": "customer_id",
        "target_attribute": "customer_id",
    }],
}

result = generate_multimodel(
    contract,
    rows={"Customer": 1_000, "Order": 10_000},
    targets=["relational", "mongodb", "cassandra", "neo4j"],
    seed=42,
)

assert result.validate_consistency()["passed"]
```

RDF projection additionally requires `pip install "great-generator[ontology]"`.

## Local artifact export and CLI

```python
from great_generator import export_multimodel

paths = export_multimodel(result, "./synthetic/retail")
```

```bash
great-generator multimodel contract.yaml \
  --rows '{"Customer": 1000, "Order": 10000}' \
  --targets relational,mongodb,cassandra,neo4j \
  --out ./synthetic/retail
```

The exporter writes canonical CSVs, projection artifacts and `manifest.json`.
Relational and Cassandra projections use CSV, MongoDB uses JSON Lines, Neo4j
nodes and edges use CSV, and RDF uses Turtle. It is a local artifact exporter,
not a database deployment command.

## Reproducibility boundary

The same package version, normalized contract, target configuration and seed are
intended to reproduce the same canonical data. Database driver behavior, server
generated identifiers and external service versions are outside that guarantee.
