# Agent Skills: optional MCP mapping

Prefer Python for in-memory previews. The table is based on the shared registry
in `great_generator.mcp.server.tool_registry()`. Most generation tools materialize
local artifacts; their scope does not mean the caller authorized a destination.
Review the real schema and limits exposed by the configured server. Do not
assume remote transport, credentials, or permission to write.

| Registered tool | Remote scope | Use in a skill |
| --- | --- | --- |
| `generate_from_schema` | `generate:execute` | Schema fixtures or an individual, supported pipeline input; not a pipeline execution tool |
| `parse_ddl` | `schema:read` | Schema, relational or regression workflow's DDL parsing only |
| `generate_relational` | `generate:execute` | Related tables before Python verification; not Spark/Delta or an entire workflow pack |
| `validate_query_coverage` | `validate:execute` | Coverage on supported existing inputs; not a SQL workload compiler |
| `export_dataset` | `artifact:write` | Only an explicitly requested and approved export |
| `generate_mongodb_documents` | `generate:execute` | Standalone document artifacts; not a shared canonical identity oracle |
| `generate_cassandra_data` | `generate:execute` | Standalone wide-column artifacts; not a shared canonical identity oracle |
| `generate_property_graph` | `generate:execute` | Generic nodes/edges; not an ontology loader, metadata inventory generator, or answer oracle |
| `generate_multimodel_dataset` | `generate:execute` | Multi-model projections from one canonical contract |

`generate_multimodel_dataset` takes `contract`, `rows`, an approved
`output_dir`, and optional `targets`, `seed`, `overwrite` and `allow_large`.
Keep `overwrite=False` and `allow_large=False` by default. Report the returned
`validation_status`, check requested projection results, and return a bounded
summary with permitted artifact paths rather than full datasets. The server's
configured allowed root and row limits still apply.

No registered tool implements retail sessions, AI tool/response fixture
compilers, SHACL/ontology testing, synthetic metadata catalogs, metadata QA,
RAG evaluation, or multi-agent reliability. Use their documented Python
APIs where present; missing API workflows remain unsupported. Databricks
metadata and Spark operations require their own reviewed execution environment.
