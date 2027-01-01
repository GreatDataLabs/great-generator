# Advanced Agent Skills implementation audit

Repository audit: fetched `origin/main` at `aa62053` and compared the AI-testing
working baseline `d01d14c` (local, not in v0.2.0). Reviewed the six existing
skills, their evaluation corpus and checks, Python exports and signatures,
MCP registry and handler inputs, packaging and CI. The advanced skills build on
those APIs; they do not introduce or rename a public generation API.

| Proposed skill | Verified API / result | Execution and validation | Boundary |
| --- | --- | --- | --- |
| `agent-test-environment` | `great_generator.ai_testing.generate_agent_test_environment` → `RetailTestEnvironment`; `generate_tool_call_tests` / `generate_structured_output_tests` → `FixtureSet` | Local retail mock state via `session`, `validate`, `evaluate`; JSON fixture validation uses the `ai-testing` extra | Already on the working branch; enhanced in place. One retail workflow, not a real API or general agent framework. |
| `multimodel-consistency-tests` | `great_generator.generate_multimodel(contract, rows, targets=…, seed=…)` → `MultiModelResult`; `export_multimodel` | Base install for relational, MongoDB, Cassandra, Neo4j-compatible projections; `ontology` extra for RDF. Check `validate_consistency` and each requested projection. | Projections and local artifacts only. No live database, backend equivalence or arbitrary custom mappings. |
| `ontology-shacl-test-data` | `great_generator.ontology.generate_from_ontology(ontology, entities, *, shapes=…, outputs=…, seed=…)` → `OntologyGenerationResult`; `generate_synthetic_ontology` → `SyntheticOntology` | `ontology` extra; validate supplied shapes separately or report structural-only checks. Negative fixture changes a copy. | Explicit declarations, not a general SHACL constraint solver or OWL reasoner. |
| `synthetic-metadata-catalog` | `great_generator.ai_testing.generate_metadata_agent_tests` → `MetadataTestSet.graph`; `great_generator.graph.export_property_graph` | Base install; validate node IDs, catalog/schema namespace and graph references; emit the inventory, not questions. | Bounded to 200 table/dashboard assets, no columns, steward registry, version history or real catalog access. |
| `metadata-agent-evaluation` | `great_generator.ai_testing.generate_metadata_agent_tests` → `MetadataTestSet.cases`; `validate_ground_truth` / `export` | Base install; lookup, graph closure, shortest path and edge-removal verification. Optional lineage, governance and glossary question families. | No live agent, real catalog ingestion, column-level lineage or general schema-change oracle. |
| `rag-evaluation-data` | **Blocked:** no fact-to-document/chunk compiler or citation/answer oracle | Generic JSON fixtures and Hugging Face conversion do not supply grounding evidence. | No discoverable skill. Revisit once positive and unanswerable cases have independent checks. |
| `multiagent-reliability-testing` | **Blocked:** retail `RetailSession` is single-threaded and single-role per case | Timeout, rollback and retry are usable only within `agent-test-environment`. | No discoverable skill. Handoff contracts, shared-state schedules and recovery assertions are missing. |

The metadata API takes keyword-only counts, toggles, `questions` and `seed`;
the entity limit still applies when governance and glossary are disabled. Its
edge removal changes analysis, not a live schema or catalog. The policy executor
accepts data-only local JSON or a mapping; the tool-schema fixture API accepts a
documented JSON Schema subset, not executable functions.

Routing boundaries: relational checks one set of database-shaped tables;
multimodel matches identities across projections. Catalog generation returns
assets; metadata evaluation returns questions and oracle evidence. Retail
simulation tests an isolated workflow; pipeline skills test batch/CDC/SCD2 data.
Existing Contract-to-Test compiles a supported **supplied SQL workload**; it
does not translate natural language or verify arbitrary SQL equivalence.

The Python APIs required by the two metadata skills and the retail skill are
not in the published 0.2.0 wheel. Skills are packaged as source resources,
not registered by pip, and MCP remains optional. See the
[registry mapping](AGENT_SKILLS_MCP_MAPPING.md) and
[evaluation methodology](AGENT_SKILLS_EVALUATION.md) for exact verification scope.
