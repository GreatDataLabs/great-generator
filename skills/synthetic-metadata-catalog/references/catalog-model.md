# Catalog fixture model

| Representation | Fields / check |
| --- | --- |
| Catalog / schema | `catalog` and `schema` namespace strings on each asset, not standalone entities |
| Table / dashboard | Unique fully qualified `_node_id`; `kind` is `table` or `dashboard` |
| Ownership and governance | Fictional `owner`, `classification`, `glossary_term` labels; no identity or policy lookup |
| Lineage | Directed `FEEDS` between existing assets; the bundled model stays within a schema |

The offline API limits catalogs to 8, schemas per catalog to 12, tables per
schema to 16, and uses a conservative 200-asset budget including one possible
dashboard per schema. Do not satisfy a larger request by silently truncating it.
No physical columns, types, column-level lineage, PK/FK metadata, stewardship,
standalone data products, or historical/evolution events are generated here.
Do not generate profiles or claim measured statistics from the inventory.

For explicitly authorized local exports use
`great_generator.graph.export_property_graph(graph, "scratch/run-01")` after
checks; the bundled example returns in-memory objects by default. There is no
Unity Catalog or other live system access in this workflow.
