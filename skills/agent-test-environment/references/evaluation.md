# Evidence

Verify the schema or graph invariants before export. For a stateful task, compare
initial and final state and check that a timeout/denied step cannot write. Report
reference-run verification separately from runs supplied by the caller. A
not-executed case is not passing. Log case IDs and hashes, not secrets or real
records. Do not infer model accuracy from a deterministic mock run.
