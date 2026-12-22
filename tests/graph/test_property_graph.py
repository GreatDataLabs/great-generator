from __future__ import annotations

import pytest

from great_generator.graph import export_property_graph, generate_property_graph

SCHEMA = {
    "nodes": {
        "Customer": {
            "id": "customer_id",
            "id_prefix": "C",
            "properties": {"customer_id": "string", "customer_name": "string"},
        },
        "Order": {
            "id": "order_id",
            "id_prefix": "O",
            "properties": {"order_id": "string", "amount": "double"},
        },
    },
    "relationships": {
        "PLACED": {
            "from": "Customer",
            "to": "Order",
            "degree_distribution": "skewed",
            "properties": {"channel": "string"},
        }
    },
}


def test_generate_property_graph_and_validate_references():
    graph = generate_property_graph(
        SCHEMA,
        nodes={"Customer": 10, "Order": 50},
        relationships={"PLACED": 50},
        seed=42,
    )

    report = graph.validate()
    assert report["passed"] is True
    assert report["node_counts"] == {"Customer": 10, "Order": 50}
    assert report["relationship_counts"] == {"PLACED": 50}


def test_export_property_graph_creates_separate_node_and_edge_files(tmp_path):
    graph = generate_property_graph(
        SCHEMA,
        nodes={"Customer": 2, "Order": 3},
        relationships={"PLACED": 3},
        seed=3,
    )
    paths = export_property_graph(graph, tmp_path, overwrite=True)

    assert set(paths) == {"nodes_Customer", "nodes_Order", "relationships_PLACED"}
    assert all(tmp_path.joinpath(path.split("\\")[-1]).exists() for path in paths.values())


def test_export_property_graph_rejects_unsafe_artifact_names(tmp_path):
    graph = generate_property_graph(
        {
            "nodes": {"../Customer": {"properties": {"name": "string"}}},
            "relationships": {},
        },
        nodes={"../Customer": 1},
        relationships={},
        seed=1,
    )

    with pytest.raises(ValueError, match="Unsafe graph artifact name"):
        export_property_graph(graph, tmp_path)
