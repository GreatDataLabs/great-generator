# Agent fixture evaluation and evidence

**Schema fixtures** are verified using JSON parsing, declared tool lookup and a
separate schema validator. This tests contract conformance, not semantic task
solving. **Metadata fixtures** verify answer completeness and shortest evidence paths
with a separate graph computation. **Retail fixtures** declare expected status
sequences and expected writes without invoking the simulator to obtain labels.

The retail evaluator compares provided traces with the expected writes, state hash
chain, protected tables and exact final state. Optional read-only calls may be
present provided they have no side effects; the write sequence is prescribed in
the current demo. Provide only traces captured by trusted local test code, not
model-supplied claims about what ran. A hash is an integrity check inside this
report, not a signature or attestation of a remote system.

`validate()` executes reference fixtures and reports verified oracles.
`evaluate({scenario_id: {"events": ..., "final_state": ...}})` does not execute
anything: it checks runs supplied by the caller. Missing cases are counted as
not executed. Artifacts use JSON and JSONL; there is no LLM judge.

The [local smoke benchmark](../benchmarks/ai_testing/README.md) checks that a
small fixed collection of trace and state faults changes a passing report to
a failed one. It does not compare agent frameworks, conclude model accuracy,
or claim that the case corpus covers every possible bug.
