"""Deterministic fixture checks, not live-agent routing or cloud certification."""

from __future__ import annotations

import json
import re
import runpy
import shutil
import socket
from collections import Counter
from inspect import signature
from pathlib import Path

import pandas as pd
import pytest

from great_generator.mcp.server import tool_registry

ROOT = Path(__file__).resolve().parents[1]
BRANCH_SKILLS = {
    "agent-test-environment",
    "multimodel-consistency-tests",
    "ontology-shacl-test-data",
    "synthetic-metadata-catalog",
    "metadata-agent-evaluation",
}


@pytest.fixture
def copied_example(tmp_path, monkeypatch):
    """Run with only one copied skill visible and no outbound sockets."""

    def no_connection(*args, **kwargs):
        pytest.fail("Offline skill attempted to access the network")

    monkeypatch.setattr(socket, "create_connection", no_connection)
    monkeypatch.setattr(socket.socket, "connect", no_connection)
    monkeypatch.setattr(socket.socket, "connect_ex", no_connection)
    work = tmp_path / "run"
    work.mkdir()
    monkeypatch.chdir(work)

    def load(skill, script):
        source = ROOT / "skills" / skill
        copy = tmp_path / skill
        if not copy.exists():
            shutil.copytree(source, copy, ignore=shutil.ignore_patterns("__pycache__"))
        return runpy.run_path(str(copy / "examples" / script))

    yield load
    assert not list(work.iterdir()), "The default example should not write artifacts"


def test_multimodel_skill_is_repeatable_and_detects_a_broken_target(copied_example):
    run = copied_example("multimodel-consistency-tests", "retail_multimodel.py")["run_example"]
    first, report, _ = run()
    second, repeated, _ = run()
    assert report == repeated
    for name, frame in first.canonical.items():
        pd.testing.assert_frame_equal(frame, second.canonical[name])
    assert first.identity_registry.as_dict() == second.identity_registry.as_dict()
    first.projections["mongodb"]["Customer"][0]["customer_id"] = "unregistered-id"
    broken = first.validate_consistency()
    assert not broken["passed"] and not broken["projections"]["mongodb"]["passed"]
    assert broken["projections"]["relational"]["passed"]


def test_multimodel_skill_rdf_projection_is_independently_validated(copied_example):
    pytest.importorskip("rdflib")
    run = copied_example("multimodel-consistency-tests", "retail_multimodel.py")["run_example"]
    first, report, _ = run(targets=("relational", "rdf"))
    second, _, _ = run(targets=("relational", "rdf"))
    assert report["projections"]["rdf"]["passed"]
    assert set(first.projections["rdf"]) == set(second.projections["rdf"])
    first.projections["rdf"].remove(next(iter(first.projections["rdf"])))
    assert not first.validate_consistency()["projections"]["rdf"]["passed"]


def test_shacl_skill_passes_conforming_data_and_detects_requested_violation(copied_example):
    pytest.importorskip("pyshacl")
    run = copied_example("ontology-shacl-test-data", "shacl_fixture.py")["run_example"]
    first = run()
    assert first["negative"] is None
    assert first["conformance"]["validation"] == "shacl"
    negative = run(negative=True)
    assert negative["conformance"] == first["conformance"]
    assert negative["input_sha256"] == first["input_sha256"]
    assert negative["negative"]["passed"] is False
    assert negative["owl_logical_consistency"] == "not evaluated"


def test_catalog_skill_returns_only_metadata_with_valid_endpoints(copied_example):
    run = copied_example("synthetic-metadata-catalog", "enterprise_catalog.py")["run_example"]
    graph, report = run()
    repeated, same_report = run()
    assert report == same_report and report["tables"] == 12 and report["dashboards"] == 4
    assert "cases" not in report and report["synthetic"]
    pd.testing.assert_frame_equal(graph.nodes["Asset"], repeated.nodes["Asset"])
    pd.testing.assert_frame_equal(graph.relationships["FEEDS"], repeated.relationships["FEEDS"])
    graph.relationships["FEEDS"].loc[0, "_end_id"] = "missing.asset"
    assert not graph.validate()["passed"]


def test_metadata_skill_keeps_labels_separate_and_flags_bad_answers(copied_example, tmp_path):
    run = copied_example("metadata-agent-evaluation", "lineage_questions.py")["run_example"]
    result, inputs, report = run()
    replay, _, second_report = run()
    assert result.cases == replay.cases and report == second_report
    assert all(set(item) == {"scenario_id", "question", "asset_id"} for item in inputs)
    paths = result.export(tmp_path / "approved-export")
    exported = paths["cases.jsonl"]
    stored = [json.loads(line) for line in exported.read_text(encoding="utf-8").splitlines()]
    assert stored == list(result.cases)
    with pytest.raises(FileExistsError):
        result.export(tmp_path / "approved-export")
    assert stored == [
        json.loads(line) for line in exported.read_text(encoding="utf-8").splitlines()
    ]
    case = next(item for item in result.cases if item["scenario_type"] == "ownership")
    case["expected"] = "wrong-team"
    failed = result.validate_ground_truth()
    assert failed["failed_scenario_ids"] == [case["scenario_id"]]


def test_agent_skill_verifies_permissions_rollback_and_tool_schemas(copied_example):
    retail = copied_example("agent-test-environment", "retail_refund.py")
    permission = retail["run_permission_example"]
    manifest = permission()
    assert manifest == permission()
    assert manifest["validation"]["state_unchanged"] and manifest["validation"]["snapshot_restored"]
    assert manifest["validation"]["fault_rollback_state_unchanged"]
    assert manifest["validation"]["not_executed"] == 27
    pytest.importorskip("jsonschema")
    tools = copied_example("agent-test-environment", "tool_contracts.py")["run_example"]
    reports = tools()
    assert reports == tools()
    calls = reports["validation"]["tool_arguments"]
    replies = reports["validation"]["structured_output"]
    assert calls["executed_tools"] == replies["executed_tools"] == 0
    assert any("missing_required" in variant for variant in calls["coverage"])
    assert any("malformed_json" in variant for variant in replies["coverage"])


def test_query_skill_uses_supported_reference_sql_not_model_generated_sql(copied_example):
    run = copied_example("query-test-data", "sql_contract.py")["run_example"]
    first, second = run(), run()
    assert first.expected_results == second.expected_results
    assert all(item["verified"] for item in first.expected_results)
    pd.testing.assert_frame_equal(first.datasets["customers"], second.datasets["customers"])


def test_routing_corpus_keeps_complete_cases_and_never_routes_to_blocked_skills():
    corpus = ROOT / "skills/evaluations/advanced_routing_cases.json"
    cases = json.loads(corpus.read_text(encoding="utf-8"))
    available = {entry.parent.name for entry in (ROOT / "skills").glob("*/SKILL.md")}
    blocked = {"rag-evaluation-data", "multiagent-reliability-testing"}
    assert available.isdisjoint(blocked)
    assert len({case["id"] for case in cases}) == len(cases)
    for case in cases:
        assert case["skill"] in BRANCH_SKILLS | blocked and case["prompt"] and case["check"]
        assert case["expected_route"] is None or case["expected_route"] in available
        if case["kind"] == "positive":
            assert case["expected_route"] == case["skill"]
        elif case["kind"] == "overlap":
            assert case["exclude_route"] in available and case["expected_route"] in available
            assert case["exclude_route"] != case["expected_route"]
        elif case["kind"] == "negative":
            assert case["expected_route"] != case["skill"]
        elif case["kind"] == "unsupported":
            assert case["expected_route"] is None
    required = Counter(positive=3, negative=3, overlap=2, incomplete=1, unsupported=1)
    for skill in BRANCH_SKILLS:
        assert Counter(case["kind"] for case in cases if case["skill"] == skill) == required
    assert {case["skill"] for case in cases if case["skill"] in blocked} == blocked


def test_skill_validator_rejects_unsafe_example_and_nonportable_resource(tmp_path):
    validator = runpy.run_path(str(ROOT / "scripts/validate_skills.py"))
    name = "agent-test-environment"
    target = tmp_path / "skills" / name
    shutil.copytree(ROOT / "skills" / name, target)
    outside = target.parent / "outside.md"
    outside.write_text("Not part of this skill.", encoding="utf-8")
    document = target / "references/workflows.md"
    with document.open("a", encoding="utf-8") as stream:
        stream.write("\n[Wrong location](../../outside.md)\n")
    (target / "examples/unsafe.py").write_text(
        'from great_generator import missing_fixture_api\nTARGET = "s3://production/data"\n',
        encoding="utf-8",
    )
    errors = validator["validate"](tmp_path)
    assert any("missing/non-portable resource link" in error for error in errors)
    assert any("unsafe credential or destination literal" in error for error in errors)
    assert any("nonexistent API great_generator.missing_fixture_api" in error for error in errors)


def test_mcp_document_matches_registry_and_multimodel_call_shape():
    description = (ROOT / "docs/AGENT_SKILLS_MCP_MAPPING.md").read_text(encoding="utf-8")
    documented = dict(re.findall(r"^\| `(\w+)` \| `([\w:]+)` \|", description, re.M))
    registry = tool_registry()
    assert documented == {entry.name: entry.required_scope for entry in registry.available()}
    assert tuple(signature(registry.get("generate_multimodel_dataset").handler).parameters) == (
        "contract",
        "rows",
        "output_dir",
        "targets",
        "seed",
        "overwrite",
        "allow_large",
    )
