"""Build only the asset inventory from the offline metadata fixture API."""

import hashlib
import json
from importlib.metadata import version
from itertools import product

from great_generator import __version__
from great_generator.ai_testing import generate_metadata_agent_tests

CONFIG = {"catalogs": 2, "schemas_per_catalog": 2, "tables_per_schema": 3, "include_lineage": True}


def run_example(seed=7):
    result = generate_metadata_agent_tests(**CONFIG, questions=1, seed=seed)
    graph = result.graph
    assets, links = graph.nodes["Asset"], graph.relationships["FEEDS"]
    namespaces = {
        (f"catalog_{c + 1}", f"zone_{s + 1}")
        for c, s in product(range(CONFIG["catalogs"]), range(CONFIG["schemas_per_catalog"]))
    }
    table_counts = assets[assets["kind"].eq("table")].groupby(["catalog", "schema"]).size()
    dashboard_counts = assets[assets["kind"].eq("dashboard")].groupby(["catalog", "schema"]).size()
    check = graph.validate()
    assert check["passed"], check
    assert table_counts.to_dict() == dict.fromkeys(namespaces, CONFIG["tables_per_schema"])
    assert dashboard_counts.to_dict() == dict.fromkeys(namespaces, 1)
    assert len(assets) == table_counts.sum() + dashboard_counts.sum()
    location = assets.set_index("_node_id")[["catalog", "schema"]].apply(tuple, axis=1).to_dict()
    assert all(
        location[start] == location[end] for start, end in zip(links._start_id, links._end_id)
    )
    config_hash = hashlib.sha256(json.dumps(CONFIG, sort_keys=True).encode("utf-8")).hexdigest()
    return graph, {
        "great_generator_version": __version__,
        "skill_version": "1.0",
        "engine": "pandas-property-graph",
        "dependencies": {"pandas": version("pandas")},
        "configuration": CONFIG,
        "configuration_sha256": config_hash,
        "seed": seed,
        "tables": int(table_counts.sum()),
        "dashboards": int(dashboard_counts.sum()),
        "links": len(links),
        "synthetic": True,
        "validation": check,
        "not_evaluated": ["column_lineage", "measured_profiles", "metadata_history"],
        "artifact_paths": [],
    }


if __name__ == "__main__":
    _, manifest = run_example()
    print(json.dumps(manifest, indent=2))
