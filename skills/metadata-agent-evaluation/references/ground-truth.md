# Ground truth and evaluation format

Use `great_generator.ai_testing.generate_metadata_agent_tests` for a bounded
fictional asset graph. It supports owner, classification and glossary lookups,
direct outgoing table/dashboard edges, downstream reachability, and lost
reachability after one edge is removed. The edge-removal case is counterfactual;
it is not schema history. Paths for lost targets are **prior** routes, not
proof that a route still exists. Lookups cite an asset ID and have no path.

Each case has `scenario_id`, `scenario_type`, `question`, `asset_id`, `expected`,
`paths` and `removed_edge`. No difficulty score is provided. Graph verification
recomputes record lookups and shortest-path distances and checks answer-set
completeness independently of fixture path construction. It does not compare
natural-language agent responses. More requested cases than the available pool
can repeat a question under different scenario IDs; do not treat those as
independent coverage.

For explicit local writes `.export(..., overwrite=False)` writes `cases.jsonl`,
`metadata.json`, `coverage.json` and `manifest.json`. Give the agent the
question and approved graph access only; keep `expected` and reference `paths`
in the grading dataset. Graph-aware catalog search, column lineage, schema
history, RAG retrieval, and a production governance oracle are not implemented.
