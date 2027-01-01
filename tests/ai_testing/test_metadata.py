import pytest

from great_generator.ai_testing import generate_metadata_agent_tests


def test_catalog_answers_are_verified_and_reproducible(tmp_path):
    left = generate_metadata_agent_tests(questions=30, seed=11)
    right = generate_metadata_agent_tests(questions=30, seed=11)
    assert left.cases == right.cases
    report = left.validate_ground_truth()
    assert report["verified"] == 30
    assert report["coverage"].keys() >= {
        "direct_lineage",
        "downstream_impact",
        "removed_edge_impact",
        "ownership",
        "classification",
        "glossary",
    }
    assert any(len(path) > 2 for case in left.cases for path in case["paths"].values())
    assert left.export(tmp_path)["metadata.json"].is_file()
    with pytest.raises(FileExistsError):
        left.export(tmp_path)


def test_mutated_metadata_and_false_evidence_are_detected():
    dataset = generate_metadata_agent_tests()
    case = next(case for case in dataset.cases if case["paths"])
    path = next(iter(case["paths"].values()))
    path[-1] = "not_in_catalog"
    assert case["scenario_id"] in dataset.validate_ground_truth()["failed_scenario_ids"]
    dataset.graph.relationships["FEEDS"].loc[0, "_end_id"] = "not_in_catalog"
    assert not dataset.validate_ground_truth()["passed"]


def test_metadata_can_generate_lookups_without_lineage():
    dataset = generate_metadata_agent_tests(include_lineage=False, questions=3)
    assert dataset.validate_ground_truth()["coverage"] == {
        "classification": 1,
        "glossary": 1,
        "ownership": 1,
    }
    with pytest.raises(ValueError, match="200 total assets"):
        generate_metadata_agent_tests(catalogs=2, schemas_per_catalog=12, tables_per_schema=16)
