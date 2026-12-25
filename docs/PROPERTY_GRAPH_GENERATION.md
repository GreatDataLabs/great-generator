# Property graph generation

Property graphs are generated independently of RDF serialization.

```python
from great_generator.graph import generate_property_graph

graph = generate_property_graph(
    schema={
        "nodes": {
            "Customer": {
                "id": "customer_id",
                "properties": {"customer_id": "string", "name": "string"},
            },
            "Order": {
                "id": "order_id",
                "properties": {"order_id": "string", "amount": "double"},
            },
        },
        "relationships": {
            "PLACED": {
                "from": "Customer",
                "to": "Order",
                "degree_distribution": "skewed",
            }
        },
    },
    nodes={"Customer": 1_000, "Order": 10_000},
    relationships={"PLACED": 10_000},
    seed=42,
)

assert graph.validate()["passed"]
```

The local artifact model supports labels, properties, directed relationships,
relationship properties and uniform or skewed degree scenarios. CSV and JSON
exports are available through `export_property_graph(...)`.

Live Neo4j writes and unrestricted Cypher execution are intentionally not enabled
in this phase.
