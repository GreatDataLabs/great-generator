# Multi-model gap analysis

Status reviewed against the repository on 2026-11-30. A capability is marked
implemented only when executable code and focused tests exist.

| Capability | Status | Evidence and remaining gap |
|---|---|---|
| Schema normalization | Implemented and tested | `great_generator/schema_inputs.py`, canonical SQL contracts, JSON Schema, dbt and data-dictionary tests. |
| SQL DDL generation | Implemented and tested | `parse_ddl(...)` and contract-driven Pandas/Spark generation. |
| Relational/query-aware generation | Implemented and tested | Existing Pandas relational engine, query profiles and coverage reports. Spark query-aware shaping remains limited. |
| CDC, anomalies and SCD2 | Implemented and tested | Existing APIs and domain tests. |
| Dimensional/Data Vault models | Implemented and tested | Existing public APIs; they remain relational projections rather than universal semantic models. |
| Cloud and Unity Catalog integration | Implemented and tested for documented paths | Optional cloud/Databricks dependencies; live service tests are not normal CI requirements. |
| Local MCP | Implemented and tested | Stdio transport, bounded rows, path isolation, overwrite protection, concise artifact responses and artifact-only MongoDB/Cassandra/graph/multi-model tools. |
| Shared multi-model contract | Implemented and tested in this update | `great_generator.multimodel` defines entities, attributes, semantic relationships and deterministic identity mappings. |
| MongoDB documents | Implemented for a documented subset | Nested objects/arrays, common BSON types, references, validation, JSONL/Extended JSON and opt-in insert-only writes. Collection-validator inspection and sample inference remain future work. |
| Cassandra wide-column generation | Implemented for a documented CQL subset | Composite partition keys, clustering keys/order, static columns, partition profiles, validation, parameterized insert templates and an explicit insert-only caller-session writer. Complete UDT fidelity and live integration tests remain future work. |
| RDF/OWL generation | Implemented but incomplete | Explicit class/property/domain/range declarations, RDF exports and SHACL validation through optional dependencies. This is not a complete OWL reasoner. |
| Synthetic ontology generation | Implemented for a structural subset | Deterministic classes, hierarchies, object/datatype properties and optional SHACL shapes. Complete OWL profile and logical consistency checking are not claimed. |
| Neo4j/property graph generation | Implemented for local artifacts | Nodes, directed relationships, skewed degree scenarios, validation and CSV/JSON exports. Live Neo4j writes are not enabled in this phase. |
| Cross-model identity consistency | Implemented and tested | Canonical data is generated once and projected to relational, document, Cassandra-style, Neo4j and optional RDF outputs. |
| Secure remote MCP | Implemented but gated | Streamable HTTP entry point, external OAuth/JWKS verification, per-tool scopes, exact Host/Origin allowlists, request/session limits and fail-closed configuration. Live identity-provider and protocol conformance testing is required before public exposure. |
| Remote jobs/artifact tenancy/quotas | Missing | Requires a durable worker and tenant-aware storage design; intentionally not emulated with an in-process background thread. |
| DynamoDB adapter | Planned | No public API is advertised yet. |
| Cosmos DB adapter | Planned | No public API is advertised yet. |
| OpenSearch adapter | Planned | No public API is advertised yet. |
| Redis adapter | Planned | No public API is advertised yet. |
| Multi-model benchmark evidence | Local smoke harness implemented | A repeatable local harness records actual wall time, peak Python memory, environment and validation. The checked-in smoke report is not a platform ranking or scalability claim. |

## Architectural dependencies

1. Cloud database writers need destination allowlists, explicit write scopes and
   sandbox integration tests.
2. Remote jobs need an external queue and tenant-aware artifact store before
   large generation requests can be safely exposed.
3. Production remote MCP needs a real OAuth provider, HTTPS ingress and protocol
   conformance tests. The library does not implement an authorization server.
4. Complete OWL consistency needs a selected reasoner and a precisely stated
   supported logic profile.

The implementation deliberately stops at these boundaries rather than exposing
placeholder APIs that imply broader support.
