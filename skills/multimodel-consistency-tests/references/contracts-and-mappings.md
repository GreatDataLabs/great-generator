# Canonical contract and review

Minimal keys: `entities` maps entity names to `id_attribute` and `attributes`.
A `relationships` item names the `source_entity` and `source_attribute`
(child/FK), and `target_entity` and `target_attribute` (parent/key). Review the
expected shape before generation. A parent with referenced rows cannot be empty.

| Target | Fixture | Check |
| --- | --- | --- |
| `relational` | entity DataFrames | row counts, logical ID, FK membership |
| `mongodb` | records by entity | IDs and shared values, not server validators |
| `cassandra` | projected tables | shared values and counts, not execution of CQL |
| `neo4j` | nodes and edges | logical ID and endpoint validity, not Cypher execution |
| `rdf` | RDF graph | registered IRIs, shared statements and relationship counts |

Use `result.manifest()` and add the exact source contract (or a stable digest)
and dependency versions. An RDF projection missing its optional dependency
can appear as a warning rather than as an aggregate validation error; check
every requested projection explicitly. No equality claim across physical
backends follows from these local checks.

When authorized, the existing MCP tool `generate_multimodel_dataset` may
generate bounded artifacts under a configured root; it writes files. Inspect its
actual schema and check its returned `validation_status`. Python is the default
when the user has not requested an export; it permits an in-memory preview.
