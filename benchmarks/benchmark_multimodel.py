"""Repeatable local benchmark for the canonical multi-model projection path."""

from __future__ import annotations

import argparse
import importlib
import json
import platform
import sys
import time
import tracemalloc
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

_great_generator = importlib.import_module("great_generator")
__version__ = _great_generator.__version__
generate_multimodel = _great_generator.generate_multimodel


CONTRACT = {
    "name": "benchmark_retail",
    "entities": {
        "Customer": {
            "id_attribute": "customer_id",
            "attributes": {
                "customer_id": "string",
                "customer_name": "string",
                "status": {"type": "string", "enum": ["ACTIVE", "INACTIVE"]},
            },
        },
        "Order": {
            "id_attribute": "order_id",
            "attributes": {
                "order_id": "string",
                "customer_id": "string",
                "amount": "double",
            },
        },
    },
    "relationships": [
        {
            "name": "PLACED",
            "source_entity": "Order",
            "target_entity": "Customer",
            "source_attribute": "customer_id",
            "target_attribute": "customer_id",
        }
    ],
}


def run(customer_rows: int, order_rows: int, repeats: int, seed: int) -> dict:
    measurements = []
    for repeat in range(repeats):
        tracemalloc.start()
        started = time.perf_counter()
        result = generate_multimodel(
            CONTRACT,
            rows={"Customer": customer_rows, "Order": order_rows},
            targets=["relational", "mongodb", "neo4j"],
            seed=seed,
        )
        duration = time.perf_counter() - started
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        validation = result.validate_consistency()
        measurements.append(
            {
                "repeat": repeat + 1,
                "duration_seconds": duration,
                "peak_memory_bytes": peak,
                "validation_passed": validation["passed"],
                "errors": validation["errors"],
            }
        )
    return {
        "benchmark": "canonical_multimodel_projection",
        "great_generator_version": __version__,
        "python": sys.version,
        "platform": platform.platform(),
        "seed": seed,
        "row_counts": {"Customer": customer_rows, "Order": order_rows},
        "targets": ["relational", "mongodb", "neo4j"],
        "repeats": repeats,
        "measurements": measurements,
        "synthetic": True,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--customers", type=int, default=1_000)
    parser.add_argument("--orders", type=int, default=10_000)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = run(args.customers, args.orders, args.repeats, args.seed)
    text = json.dumps(report, indent=2, sort_keys=True)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text + "\n", encoding="utf-8")
    else:
        print(text)
    return 0 if all(item["validation_passed"] for item in report["measurements"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
