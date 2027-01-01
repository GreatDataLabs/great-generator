---
name: synthetic-metadata-catalog
description: Generate a fictional catalog asset inventory with table-level and dashboard lineage, owner labels, classifications and glossary terms for demos or graph tests. Use when the deliverable is metadata itself; not for generated table rows, live catalog access, column lineage, or evaluation Q&A.
compatibility: Python 3.9+ and a Great Generator source revision with great_generator.ai_testing metadata fixtures. No catalog service or optional extra needed.
license: MIT
metadata:
  author: Ravi Kiran Pagidi
  version: "1.0"
---

# Synthetic metadata catalog

1. Ask for catalog, schema and table counts and whether table-to-dashboard lineage
   is needed. Start small. Use [catalog available fields and limits](references/catalog-model.md)
   to identify requests the current producer cannot fulfill.
2. Run `generate_metadata_agent_tests` with `questions=1` and take only its
   `.graph`. The existing API constructs a catalog and requires at least one
   question; do not expose the unused case or invent a separate catalog API.
3. Inspect `graph.nodes["Asset"]` and `graph.relationships["FEEDS"]`. Verify
   expected namespace and per-schema counts, unique asset IDs, and edge endpoints
   with `graph.validate()`. Describe ownership and glossary as labels, not
   as separate validated registries.
4. Return the graph and counts. If a local export is explicitly requested, confirm
   the scratch target and use `export_property_graph` without overwrite. List
   unsupported checks and never present generated fields as measured profiles.

Use the [runnable inventory example](examples/enterprise_catalog.py). For questions
with verified answers, choose `metadata-agent-evaluation` instead.
