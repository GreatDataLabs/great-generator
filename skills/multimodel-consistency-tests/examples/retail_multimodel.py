"""Run a no-write identity and relationship check across local representations."""

from __future__ import annotations

import json
from hashlib import sha256
from importlib.metadata import version

from great_generator import __version__, generate_multimodel

CONTRACT = {
    "name": "fictional_skill_retail",
    "entities": {
        "Customer": {
            "id_attribute": "customer_id",
            "attributes": {"customer_id": "string", "customer_name": "string"},
        },
        "Order": {
            "id_attribute": "order_id",
            "attributes": {"order_id": "string", "customer_id": "string", "amount": "double"},
        },
    },
    "relationships": [
        {
            "name": "PLACED",
            "source_entity": "Order",
            "source_attribute": "customer_id",
            "target_entity": "Customer",
            "target_attribute": "customer_id",
        }
    ],
}
ROWS = {"Customer": 4, "Order": 12}
TARGETS = ("relational", "mongodb", "cassandra", "neo4j")


def run_example(seed=7, targets=TARGETS):
    result = generate_multimodel(CONTRACT, rows=ROWS, targets=targets, seed=seed)
    report = result.validate_consistency()
    assert report["passed"], report["errors"]
    assert set(report["projections"]) == set(targets)
    assert all(part["passed"] for part in report["projections"].values()), report
    assert {name: data["rows"] for name, data in report["entities"].items()} == ROWS
    assert report["relationships"]["PLACED"]["source_rows"] == ROWS["Order"]
    assert report["relationships"]["PLACED"]["orphan_count"] == 0
    dependencies = {"pandas": version("pandas"), "numpy": version("numpy")}
    if "rdf" in targets:
        dependencies["rdflib"] = version("rdflib")
    manifest = {
        **result.manifest(),
        "great_generator_version": __version__,
        "skill_version": "1.0",
        "engine": "pandas",
        "dependencies": dependencies,
        "input_contract": CONTRACT,
        "contract_sha256": sha256(json.dumps(CONTRACT, sort_keys=True).encode("utf-8")).hexdigest(),
        "artifact_paths": [],
    }
    return result, report, manifest


if __name__ == "__main__":
    _, report, _ = run_example()
    print(json.dumps(report, indent=2))
