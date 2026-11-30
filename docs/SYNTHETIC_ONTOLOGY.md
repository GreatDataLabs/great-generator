# Synthetic ontology generation

Synthetic ontology generation creates artificial semantic structures for testing
editors, serializers, validators and graph-processing software. It is distinct
from generating data instances from an existing ontology.

```python
from great_generator.ontology import generate_synthetic_ontology

ontology = generate_synthetic_ontology(
    classes=100,
    object_properties=150,
    datatype_properties=200,
    hierarchy_depth=5,
    relationship_density="medium",
    consistency_profile="satisfiable",
    seed=42,
)

ontology.export("outputs/synthetic-ontology.ttl")
print(ontology.validate())
```

Profiles distinguish four separate ideas:

1. RDF syntax validity.
2. The documented OWL declaration subset.
3. Logical consistency, which requires an appropriate reasoner for strong claims.
4. SHACL validation of instance data.

`controlled-inconsistency` adds a deterministic conflicting class pattern for
negative tests. `satisfiable` means the emitted structural subset avoids known
contradictions; it is not a claim of complete reasoning over arbitrary OWL.
