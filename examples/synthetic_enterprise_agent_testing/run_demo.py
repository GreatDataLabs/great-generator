"""Run all retail witnesses locally and demonstrate a failed integrity assertion."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from great_generator.ai_testing import generate_agent_test_environment


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Optional local artifact folder.")
    args = parser.parse_args()
    policy = Path(__file__).with_name("contracts") / "retail_environment.json"
    environment = generate_agent_test_environment(policy, seed=7)
    reference = environment.validate()
    assert reference["verified_oracles"] == 28
    case = next(case for case in environment.cases if case["scenario_type"] == "eligible")
    case_id = case["scenario_id"]
    run = environment.run_reference(case_id)
    order_id = case["calls"][0]["arguments"]["order_id"]
    run["final_state"]["payments"][order_id]["paid_cents"] += 1
    assert environment.evaluate({case_id: run})["failed"] == 1
    if args.output:
        environment.export(args.output)
    print(
        json.dumps(
            {
                "verified_oracles": reference["verified_oracles"],
                "coverage": reference["passing_coverage"],
                "payment_mutation_detected": True,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
