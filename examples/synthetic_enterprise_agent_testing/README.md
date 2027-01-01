# Synthetic enterprise agent testing: retail refunds

From the repo root, install `python -m pip install -e .` and run:

```bash
python examples/synthetic_enterprise_agent_testing/run_demo.py --output retail-fixtures
```

The script loads the fictional policy in `contracts/retail_environment.json`,
checks all 28 cases, detects a changed payment total in an observed trace, and
optionally exports the fixture bundle. Explore [the notebook](end_to_end_demo.ipynb)
to step through a timeout and retry, restore a snapshot and inspect coverage.
No real payment operation, model, API key, server, or cloud account is needed.
