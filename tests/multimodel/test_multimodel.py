from __future__ import annotations

import importlib.util

import pandas as pd
import pytest

from great_generator import export_multimodel, generate_multimodel, load_multimodel_contract

CONTRACT = {
    "name": "retail",
    "namespace": "https://example.org/retail/",
    "entities": {
        "Customer": {
            "id_attribute": "customer_id",
            "id_prefix": "C",
            "attributes": {
                "customer_id": "string",
                "customer_name": {"type": "string", "semantic_type": "customer_name"},
                "status": {"type": "string", "enum": ["ACTIVE", "INACTIVE"]},
            },
        },
        "Order": {
            "id_attribute": "order_id",
            "id_prefix": "O",
            "attributes": {
                "order_id": "string",
                "customer_id": "string",
                "amount": {"type": "double", "minimum": 0, "maximum": 1000},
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


def test_multimodel_shared_identities_and_relationships():
    result = generate_multimodel(
        CONTRACT,
        rows={"Customer": 10, "Order": 50},
        targets=["relational", "mongodb", "cassandra", "neo4j"],
        seed=42,
    )

    report = result.validate_consistency()
    assert report["passed"] is True
    customer_ids = set(result.canonical["Customer"]["customer_id"])
    assert set(result.canonical["Order"]["customer_id"]) <= customer_ids
    assert {
        record["customer_id"] for record in result.projections["mongodb"]["Customer"]
    } == customer_ids
    assert set(result.projections["neo4j"].nodes["Customer"]["_node_id"]) == customer_ids
    assert result.identity_registry.resolve("Customer", "C000001", "mongodb") == "C000001"


def test_multimodel_same_seed_reproducibility():
    left = generate_multimodel(CONTRACT, rows=15, targets=["relational"], seed=2026)
    right = generate_multimodel(CONTRACT, rows=15, targets=["relational"], seed=2026)

    for entity in CONTRACT["entities"]:
        pd.testing.assert_frame_equal(left.canonical[entity], right.canonical[entity])


def test_multimodel_validation_detects_cross_model_value_and_edge_drift():
    result = generate_multimodel(
        CONTRACT,
        rows={"Customer": 5, "Order": 10},
        targets=["mongodb", "neo4j"],
        seed=31,
    )
    result.projections["mongodb"]["Customer"][0]["status"] = "CORRUPTED"
    del result.projections["mongodb"]["Order"]
    result.projections["neo4j"].relationships["PLACED"].loc[0, "_end_id"] = "MISSING"

    report = result.validate_consistency()

    assert report["passed"] is False
    assert report["projections"]["mongodb"]["entities"]["Customer"]["passed"] is False
    assert report["projections"]["neo4j"]["graph_validation"]["passed"] is False
    assert any("mismatched values" in error for error in report["errors"])
    assert any("mongodb is missing entities: Order" in error for error in report["errors"])
    assert any("unknown end node" in error for error in report["errors"])


def test_load_multimodel_contract_from_json(tmp_path):
    path = tmp_path / "contract.json"
    import json

    path.write_text(json.dumps(CONTRACT), encoding="utf-8")
    contract = load_multimodel_contract(path)

    assert contract.name == "retail"
    assert set(contract.entities) == {"Customer", "Order"}


def test_export_multimodel_writes_model_appropriate_local_artifacts(tmp_path):
    result = generate_multimodel(
        CONTRACT,
        rows={"Customer": 3, "Order": 6},
        targets=["relational", "mongodb", "cassandra", "neo4j"],
        seed=3,
    )

    paths = export_multimodel(result, tmp_path / "output")

    assert (tmp_path / "output" / "manifest.json").exists()
    assert (tmp_path / "output" / "canonical" / "Customer.csv").exists()
    assert (tmp_path / "output" / "mongodb" / "Order.jsonl").exists()
    assert "neo4j.nodes_Customer" in paths


def test_export_multimodel_rejects_unsafe_entity_artifact_names(tmp_path):
    unsafe_contract = {
        "name": "unsafe",
        "entities": {
            "../Customer": {
                "id_attribute": "customer_id",
                "attributes": {"customer_id": "string"},
            }
        },
    }
    result = generate_multimodel(unsafe_contract, rows=1, targets=["relational"], seed=1)

    with pytest.raises(ValueError, match="Unsafe multi-model artifact name"):
        export_multimodel(result, tmp_path / "output")


@pytest.mark.skipif(
    importlib.util.find_spec("rdflib") is None,
    reason="RDFLib is an optional ontology dependency",
)
def test_rdf_projection_resolves_non_identity_relationship_target():
    contract = {
        "name": "alternate-key",
        "namespace": "https://example.org/alternate/",
        "entities": {
            "Customer": {
                "id_attribute": "customer_id",
                "attributes": {"customer_id": "string", "email": "string"},
            },
            "Order": {
                "id_attribute": "order_id",
                "attributes": {"order_id": "string", "customer_email": "string"},
            },
        },
        "relationships": [
            {
                "name": "PLACED_BY",
                "source_entity": "Order",
                "target_entity": "Customer",
                "source_attribute": "customer_email",
                "target_attribute": "email",
            }
        ],
    }
    result = generate_multimodel(contract, rows=5, targets=["rdf"], seed=5)

    graph = result.projections["rdf"]
    relationship_predicate = next(
        predicate for predicate in graph.predicates() if str(predicate).endswith("PLACED_BY")
    )
    assert len(list(graph.triples((None, relationship_predicate, None)))) == 5
    assert result.validate_consistency()["passed"] is True

    email_predicate = next(
        predicate for predicate in graph.predicates() if str(predicate).endswith("property/email")
    )
    graph.remove(next(graph.triples((None, email_predicate, None))))
    drift_report = result.validate_consistency()
    assert drift_report["passed"] is False
    assert drift_report["projections"]["rdf"]["missing_attribute_values"] == 1
