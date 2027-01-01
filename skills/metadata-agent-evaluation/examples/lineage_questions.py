"""Build locally verified questions; keep reference answers out of agent inputs."""

import hashlib
import json
from importlib.metadata import version

from great_generator import __version__
from great_generator.ai_testing import generate_metadata_agent_tests

CONFIG = {"catalogs": 1, "schemas_per_catalog": 1, "tables_per_schema": 4, "questions": 12}
FAMILIES = {
    "ownership",
    "classification",
    "glossary",
    "direct_lineage",
    "downstream_impact",
    "removed_edge_impact",
}


def run_example(seed=7):
    result = generate_metadata_agent_tests(**CONFIG, seed=seed)
    report = result.validate_ground_truth()
    assert report["passed"] and report["verified"] == CONFIG["questions"], report
    assert set(report["coverage"]) == FAMILIES
    inputs = [
        {key: case[key] for key in ("scenario_id", "question", "asset_id")} for case in result.cases
    ]
    manifest = {
        "great_generator_version": __version__,
        "skill_version": "1.0",
        "engine": "pandas-property-graph",
        "dependencies": {"pandas": version("pandas")},
        "configuration": CONFIG,
        "configuration_sha256": hashlib.sha256(
            json.dumps(CONFIG, sort_keys=True).encode("utf-8")
        ).hexdigest(),
        "seed": seed,
        "validation": report,
        "not_evaluated": ["live_agent_accuracy", "column_lineage", "metadata_history"],
        "artifact_paths": [],
    }
    return result, inputs, manifest


if __name__ == "__main__":
    _, _, manifest = run_example()
    print(json.dumps(manifest, indent=2))
