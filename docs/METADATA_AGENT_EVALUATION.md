# Synthetic metadata-agent questions

```python
from great_generator.ai_testing import generate_metadata_agent_tests

data = generate_metadata_agent_tests(questions=24, seed=7)
assert data.validate_ground_truth()["verified"] == 24
data.export("catalog-test-fixtures")
```

Creates fictional catalogs, schemas, tables and dashboards as a Great Generator
property graph. Questions cover direct dependencies, transitive lineage,
ownership, classifications, glossary lookup, and assets that lose all paths
after a specified lineage edge is removed. Paths for removal questions are
evidence from **before** the change. A separate edge-relaxation check verifies
closure and shortest distances before a fixture is exported.

This is bounded offline metadata, not live Unity Catalog or a governance service.
Column-level lineage, versioned schema migrations, and live metadata ingestion
or AI scoring are outside this fixture generator. Repeated questions are possible
when the requested count exceeds the catalog's unique templates.
