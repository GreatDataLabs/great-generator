from __future__ import annotations

import json

import pandas as pd
import pytest

from great_generator.mcp.config import MCPConfig
from great_generator.mcp.safety import GreatGeneratorMCPError
from great_generator.mcp.tools.export_dataset_tool import export_dataset_tool
from great_generator.mcp.tools.generate_from_schema_tool import generate_from_schema_tool
from great_generator.mcp.tools.generate_multimodel_tool import (
    generate_cassandra_data_tool,
    generate_mongodb_documents_tool,
    generate_multimodel_dataset_tool,
    generate_property_graph_tool,
)
from great_generator.mcp.tools.generate_relational_tool import generate_relational_tool
from great_generator.mcp.tools.parse_ddl_tool import parse_ddl_tool
from great_generator.mcp.tools.validate_query_coverage_tool import validate_query_coverage_tool


def test_generate_from_schema_writes_output_manifest_and_preview(tmp_path):
    config = MCPConfig(allowed_root=tmp_path)

    result = generate_from_schema_tool(
        "customer_id int, customer_name string, account_status string",
        20,
        "customers",
        seed=42,
        required_values={"account_status": ["Active"]},
        overwrite=False,
        config=config,
    )

    output_path = tmp_path / "customers" / "dataset.csv"
    manifest_path = tmp_path / "customers" / "manifest.json"
    coverage_path = tmp_path / "customers" / "query_coverage.json"

    assert result["status"] == "ok"
    assert result["row_count"] == 20
    assert result["output_files"] == [str(output_path)]
    assert output_path.exists()
    assert manifest_path.exists()
    assert coverage_path.exists()
    assert len(result["preview"]) <= 5
    assert "account_status" in result["columns"]

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["generated_by"] == "Great Generator MCP"
    assert "not production data" in manifest["synthetic_data_notice"]


def test_generate_from_schema_is_deterministic_with_seed(tmp_path):
    config = MCPConfig(allowed_root=tmp_path)
    first = generate_from_schema_tool(
        "customer_id int, customer_name string, email string",
        10,
        "first",
        seed=123,
        config=config,
    )
    second = generate_from_schema_tool(
        "customer_id int, customer_name string, email string",
        10,
        "second",
        seed=123,
        config=config,
    )

    first_frame = pd.read_csv(first["output_files"][0])
    second_frame = pd.read_csv(second["output_files"][0])

    pd.testing.assert_frame_equal(first_frame, second_frame)


def test_generate_from_schema_rejects_overwrite_by_default(tmp_path):
    config = MCPConfig(allowed_root=tmp_path)
    generate_from_schema_tool("id int, name string", 3, "data", config=config)

    with pytest.raises(GreatGeneratorMCPError, match="overwrite=True"):
        generate_from_schema_tool("id int, name string", 3, "data", config=config)

    result = generate_from_schema_tool(
        "id int, name string", 3, "data", overwrite=True, config=config
    )
    assert result["row_count"] == 3


def test_generate_relational_writes_one_file_per_table(tmp_path):
    config = MCPConfig(allowed_root=tmp_path)
    result = generate_relational_tool(
        schemas={
            "customers": "customer_id int primary key, customer_name string",
            "orders": "order_id int primary key, customer_id int references customers.customer_id, order_amount double",
        },
        rows={"customers": 5, "orders": 12},
        output_dir="relational",
        relationships=["orders.customer_id -> customers.customer_id"],
        seed=7,
        config=config,
    )

    assert result["row_counts"] == {"customers": 5, "orders": 12}
    assert len(result["output_files"]) == 2
    assert all(
        (tmp_path / "relational" / name).exists() for name in ["customers.csv", "orders.csv"]
    )
    assert set(result["preview"]) == {"customers", "orders"}


def test_parse_ddl_returns_contract_summary():
    result = parse_ddl_tool(
        "CREATE TABLE sales.customers (customer_id BIGINT PRIMARY KEY, customer_name STRING)",
        dialect="databricks",
    )

    assert result["status"] == "ok"
    assert result["contract"]["table_count"] == 1
    assert result["contract"]["fingerprint"].startswith("sha256:")
    assert "sales.customers" in result["contract"]["tables"]


def test_validate_query_coverage_loads_local_file(tmp_path):
    config = MCPConfig(allowed_root=tmp_path)
    generated = generate_from_schema_tool(
        "account_id int, account_status string",
        12,
        "accounts",
        required_values={"account_status": ["Active"]},
        seed=8,
        config=config,
    )

    result = validate_query_coverage_tool(
        generated["output_files"][0],
        required_values={"account_status": ["Active"]},
        config=config,
    )

    assert result["status"] == "ok"
    assert result["report"]["passed"] is True


def test_export_dataset_writes_requested_format(tmp_path):
    config = MCPConfig(allowed_root=tmp_path)
    generated = generate_from_schema_tool("id int, name string", 4, "source", seed=9, config=config)

    result = export_dataset_tool(
        generated["output_files"][0],
        "exported",
        format="jsonl",
        config=config,
    )

    output_path = tmp_path / "exported" / "dataset.jsonl"
    assert result["status"] == "ok"
    assert result["output_files"] == [str(output_path)]
    assert output_path.exists()
    assert result["row_counts"] == 4


def test_generate_mongodb_tool_writes_validated_jsonl(tmp_path):
    config = MCPConfig(allowed_root=tmp_path)
    result = generate_mongodb_documents_tool(
        {
            "bsonType": "object",
            "required": ["_id", "email"],
            "properties": {
                "_id": {"bsonType": "objectId"},
                "email": {"bsonType": "string", "format": "email"},
            },
        },
        5,
        "mongodb",
        seed=42,
        config=config,
    )

    assert result["validation_status"] == "passed"
    assert result["records_generated"] == 5
    assert (tmp_path / "mongodb" / "documents.jsonl").exists()


def test_generate_cassandra_tool_writes_partition_validated_csv(tmp_path):
    config = MCPConfig(allowed_root=tmp_path)
    result = generate_cassandra_data_tool(
        """
        CREATE TABLE demo.events (
            tenant_id text,
            event_time timestamp,
            event_id timeuuid,
            value double,
            PRIMARY KEY (tenant_id, event_time, event_id)
        );
        """,
        12,
        "cassandra",
        partition_profile={"target_partitions": 3},
        seed=42,
        config=config,
    )

    assert result["validation_status"] == "passed"
    assert result["records_generated"] == 12
    assert (tmp_path / "cassandra" / "events.csv").exists()


def test_generate_property_graph_tool_is_bounded_and_validated(tmp_path):
    config = MCPConfig(allowed_root=tmp_path)
    schema = {
        "nodes": {
            "Customer": {"id": "customer_id", "properties": {"name": "string"}},
            "Order": {"id": "order_id", "properties": {"amount": "double"}},
        },
        "relationships": {"PLACED": {"from": "Customer", "to": "Order"}},
    }
    result = generate_property_graph_tool(
        schema,
        {"Customer": 3, "Order": 6},
        {"PLACED": 6},
        "graph",
        seed=42,
        config=config,
    )

    assert result["validation_status"] == "passed"
    assert result["records_generated"] == {"nodes": 9, "relationships": 6}
    assert (tmp_path / "graph" / "nodes_Customer.csv").exists()


def test_generate_multimodel_tool_preserves_consistency_and_manifest(tmp_path):
    config = MCPConfig(allowed_root=tmp_path)
    contract = {
        "name": "mcp-retail",
        "entities": {
            "Customer": {
                "id_attribute": "customer_id",
                "attributes": {"customer_id": "string", "name": "string"},
            },
            "Order": {
                "id_attribute": "order_id",
                "attributes": {"order_id": "string", "customer_id": "string"},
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
    result = generate_multimodel_dataset_tool(
        contract,
        {"Customer": 3, "Order": 9},
        "multimodel",
        targets=["relational", "mongodb", "neo4j"],
        seed=42,
        config=config,
    )

    assert result["validation_status"] == "passed"
    assert result["row_counts"] == {"Customer": 3, "Order": 9}
    assert (tmp_path / "multimodel" / "manifest.json").exists()
