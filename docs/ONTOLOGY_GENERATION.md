# Ontology-constrained generation

Install optional semantic-web dependencies:

```bash
pip install "great-generator[ontology]"
```

```python
from great_generator.ontology import generate_from_ontology

result = generate_from_ontology(
    ontology="retail.ttl",
    shapes="retail-shapes.ttl",
    entities={"Customer": 1_000, "Order": 5_000},
    outputs=["rdf", "pandas"],
    seed=42,
)

report = result.validate()
result.export("outputs/retail.jsonld")
```

The documented subset uses explicit OWL classes, datatype properties, object
properties, domain declarations and range declarations. Stable IRIs are generated
for each entity. When SHACL shapes are supplied, the generated graph is validated
independently with pySHACL.

OWL declarations are open-world semantics; SHACL validation is constraint driven.
Great Generator does not infer that an OWL ontology contains every closed-world
generation rule, and it does not claim complete OWL reasoning. Unsupported union,
intersection, complement and property-chain constructs are reported.
