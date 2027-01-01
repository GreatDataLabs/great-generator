"""Prepare deterministic fixtures for a supplied reference SELECT."""

import json

from great_generator import compile_test_dataset

SCHEMA = {"customers": {"schema": "customer_id int primary key, region string", "rows": 12}}
QUERY = "SELECT customer_id FROM customers WHERE region = 'EAST'"


def run_example(seed=7):
    compiled = compile_test_dataset(SCHEMA, QUERY, seed=seed)
    assert compiled.validation_report["passed"], compiled.validation_report
    assert {result["expected"] for result in compiled.expected_results} >= {"TRUE", "FALSE"}
    assert all(result["verified"] for result in compiled.expected_results)
    return compiled


if __name__ == "__main__":
    result = run_example()
    print(json.dumps({"verified_assertions": len(result.expected_results), "passed": True}))
