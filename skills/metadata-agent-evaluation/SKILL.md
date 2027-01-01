---
name: metadata-agent-evaluation
description: Create offline benchmark questions and independently verified expected answers about a fictional catalog's ownership, classifications, glossary, table lineage and downstream impact. Use when the deliverable is evaluation cases with graph evidence; not for inventory-only generation, RAG corpora, or live-agent execution.
compatibility: Python 3.9+ and a Great Generator source revision with great_generator.ai_testing metadata fixtures. No live metadata service or model needed.
license: MIT
metadata:
  author: Ravi Kiran Pagidi
  version: "1.0"
---

# Metadata agent evaluation

1. Ask what question families and evidence the test needs. Determine whether
   a fictional, table-level graph is sufficient. If only the asset inventory
   is requested, route to `synthetic-metadata-catalog` instead.
2. Generate a small fixture with `generate_metadata_agent_tests`. Read
   [supported question families and format](references/ground-truth.md).
3. Run `.validate_ground_truth()`; require every case to verify and check that
   the requested families appear in coverage. Return stable scenario IDs and
   supporting assets and paths where relevant.
4. Keep model inputs and reference labels separate before any caller-run
   evaluation. Never use a model's answer as ground truth or claim agent
   accuracy from a fixture check. Label missing families and unevaluated cases.
5. Return in-memory cases or, only when requested, write a validated JSONL
   bundle to an approved local folder with `.export(..., overwrite=False)`.

Run the [example](examples/lineage_questions.py) for six supported question
families, including a counterfactual edge-removal question.
