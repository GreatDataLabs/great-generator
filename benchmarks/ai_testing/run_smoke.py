"""Measure a small, fixed set of trace mutations; not a model benchmark."""

from __future__ import annotations

import json
import platform
import tracemalloc
from copy import deepcopy
from time import perf_counter

import numpy as np
import pandas as pd

from great_generator import __version__
from great_generator.ai_testing import generate_agent_test_environment


def measure(seed: int = 42) -> dict:
    tracemalloc.start()
    try:
        start = perf_counter()
        environment = generate_agent_test_environment(seed=seed)
        duration = perf_counter() - start
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    reference = environment.validate()
    eligible = next(case for case in environment.cases if case["scenario_type"] == "eligible")
    key = eligible["scenario_id"]
    baseline = environment.run_reference(key)
    assert environment.evaluate({key: baseline})["passed"] == 1
    mutations = {
        name: deepcopy(baseline)
        for name in (
            "wrong_tool",
            "bad_amount",
            "wrong_outcome",
            "lost_write",
            "mutated_payment",
        )
    }
    mutations["wrong_tool"]["events"][0]["tool"] = "get_order"
    mutations["bad_amount"]["events"][0]["arguments"]["amount_cents"] += 1
    mutations["wrong_outcome"]["events"][0]["status"] = "not_found"
    mutations["lost_write"]["final_state"]["refunds"].clear()
    order = eligible["calls"][0]["arguments"]["order_id"]
    mutations["mutated_payment"]["final_state"]["payments"][order]["paid_cents"] += 1
    detected = {
        name: environment.evaluate({key: run})["failed"] == 1 for name, run in mutations.items()
    }
    return {
        "scope": "local reference fixture and trace mutations; no model runs or comparisons",
        "environment": {
            "python": platform.python_version(),
            "os": platform.system(),
            "machine": platform.machine(),
            "great_generator": __version__,
            "pandas": pd.__version__,
            "numpy": np.__version__,
        },
        "seed": seed,
        "fixture_fingerprint": environment.manifest()["scenario_fingerprint"],
        "generation_including_verification_seconds": duration,
        "peak_python_traced_bytes": peak,
        "generated": reference["scenarios"],
        "verified": reference["verified_oracles"],
        "executed_reference": reference["executed"],
        "scenario_family_counts": reference["passing_coverage"],
        "trace_mutations_detected": detected,
    }


if __name__ == "__main__":
    output = measure()
    print(json.dumps(output, indent=2, sort_keys=True))
    if (
        not all(output["trace_mutations_detected"].values())
        or output["generated"] != output["verified"]
    ):
        raise SystemExit(1)
