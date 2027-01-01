# Offline AI fixture smoke measurement

```bash
python -m pip install -e .
python benchmarks/ai_testing/run_smoke.py
```

The fixed-seed script executes the retail reference fixtures and measures
wall-clock time for environment generation **including oracle verification**.
The Python allocation peak from tracemalloc is not process RSS, native memory,
or a performance guarantee. Five deliberately mutated observations test wrong
tool, bad arguments, invalid status, a missing write and a protected-state
change. The baseline must pass before mutations are evaluated. The output
includes measured values and per-mutation findings, including any misses.

This is a reproducible check, not comparative evidence. To compare manual,
random and contract-selected fixtures, use the same supported mock workflow,
execution budget, held-out implementation fault set, and fixed seed schedule.
Record the preparation effort, actual executed count, correct baseline count,
detected and missed faults, and repeat-run variability before interpreting
results. Do not use these known trace mutations as the held-out fault set.
