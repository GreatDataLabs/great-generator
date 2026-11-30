# Cross-model consistency

The differentiator is not a list of database connectors. It is one generated
entity system projected into several physical models.

```text
Logical Customer C000001
  relational -> customer_id = C000001
  MongoDB     -> customer_id = C000001
  Cassandra   -> customer_id = C000001
  Neo4j       -> Customer._node_id = C000001
  RDF         -> .../Customer/C000001
```

`generate_multimodel(...)` first creates canonical Pandas frames, repairs declared
relationships, and registers each logical identity. Projection adapters receive
copies of those values. `validate_consistency()` checks:

- logical-ID uniqueness and registry completeness;
- shared row counts;
- shared attribute values keyed by logical identity across tabular, document,
  property-graph and RDF projections;
- relationship reference resolution;
- property-graph node references;
- projection presence and serialization boundaries.

Expected physical differences—embedding, denormalization, IRIs or database-native
IDs—belong in explicit mappings. They are not treated as failures unless a declared
logical invariant is broken.

The manifest records row counts, targets, seed, registry mappings and validation
status. It contains synthetic-data provenance and does not claim privacy
transformation of production records.
