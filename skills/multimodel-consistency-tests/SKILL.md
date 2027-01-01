---
name: multimodel-consistency-tests
description: Generate and validate matching synthetic identities, values and relationships across relational tables, MongoDB documents, Cassandra rows, Neo4j-compatible graphs or RDF using a Great Generator canonical contract. Use for cross-model fixtures, not SQL-only PK/FK checks or database synchronization.
license: MIT
compatibility: Python 3.9+ with Great Generator multimodel support. RDF requires the ontology extra; the other local projections need no database driver.
metadata:
  author: Ravi Kiran Pagidi
  version: "1.0"
---

# Multi-model consistency tests

## Use and prerequisites

Use when at least two representations must share logical identities. For
single-engine table joins use relational fixture generation instead. This workflow
does not connect to or reconcile live databases. Inspect the installed API before use.

## Inputs and workflow

1. Review [the contract and mapping checklist](references/contracts-and-mappings.md):
   logical entities, identity attributes, source FK and target key, expected counts,
   targets and seed. Ask for missing identity or relationship mappings; do not infer
   joins from similar field names.
2. Use `great_generator.generate_multimodel` once with a bounded preview size.
   Inspect `canonical`, `projections` and `identity_registry`. Do not generate
   independent targets and join on coincidental names.
3. Run `validate_consistency()`. Check **all requested projections** and canonical row
   counts, not just the aggregate pass flag. Compare by logical identity, not order.
4. Return the projections, per-target findings and manifest. Include contract
   fingerprint, skill and library versions, seed, counts, targets, local Pandas
   runtime and dependency versions. Mark omitted/unavailable checks as not run.

## Failure handling and safety

Stop on lost targets, bad keys, mapping discrepancies or optional-dependency
errors. Do not downgrade an unmet target to success. Compare graph edges and
shared values rather than expecting identical physical shapes. Export only to a
requested local destination, using `export_multimodel(..., overwrite=False)`
after validation. A clean report does not prove serialization or live-backend
behavior.

[Runnable retail example](examples/retail_multimodel.py) covers SQL-style tables,
documents, wide-column rows and a graph. Add `rdf` only with the optional runtime.
