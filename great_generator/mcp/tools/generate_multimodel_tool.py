"""Bounded local-artifact MCP tools for implemented multi-model adapters."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

from great_generator.graph import export_property_graph, generate_property_graph
from great_generator.mcp.config import MCPConfig
from great_generator.mcp.safety import (
    GreatGeneratorMCPError,
    resolve_input_path,
    resolve_output_dir,
    validate_row_count,
    validate_row_mapping,
)
from great_generator.multimodel import (
    export_multimodel,
    generate_multimodel,
    load_multimodel_contract,
)
from great_generator.nosql import (
    export_mongodb,
    generate_cassandra,
    generate_mongodb,
    parse_cql_schema,
    validate_cassandra,
    validate_mongodb_documents,
)


def generate_mongodb_documents_tool(
    schema: Mapping[str, Any] | str,
    documents: int,
    output_dir: str,
    *,
    seed: int | None = None,
    overwrite: bool = False,
    allow_large: bool = False,
    config: MCPConfig | None = None,
) -> dict[str, Any]:
    """Generate and validate MongoDB documents, then write local JSON Lines."""

    count = validate_row_count(
        documents,
        allow_large=allow_large,
        config=config,
        label="documents",
    )
    schema_value = _mapping_or_safe_path(schema, config)
    out_dir = resolve_output_dir(output_dir, config=config)
    path = out_dir / "documents.jsonl"
    generated = generate_mongodb(schema_value, documents=count, seed=seed)
    validation = validate_mongodb_documents(generated, schema_value)
    export_mongodb(generated, path, format="jsonl", overwrite=overwrite)
    return {
        "status": "completed",
        "tool": "generate_mongodb_documents",
        "synthetic": True,
        "records_generated": len(generated),
        "validation_status": "passed" if validation["passed"] else "failed",
        "validation": validation,
        "output_files": [str(path)],
        "warnings": [],
    }


def generate_cassandra_data_tool(
    cql: str,
    rows: int,
    output_dir: str,
    *,
    partition_profile: Mapping[str, Any] | None = None,
    seed: int | None = None,
    overwrite: bool = False,
    allow_large: bool = False,
    config: MCPConfig | None = None,
) -> dict[str, Any]:
    """Generate validated Cassandra rows and write a local CSV artifact."""

    count = validate_row_count(rows, allow_large=allow_large, config=config)
    cql_value = _cql_or_safe_path(cql, config)
    table = parse_cql_schema(cql_value)
    frame = generate_cassandra(
        table,
        rows=count,
        partition_profile=partition_profile,
        seed=seed,
    )
    validation = validate_cassandra(frame, table, partition_profile=partition_profile)
    out_dir = resolve_output_dir(output_dir, config=config)
    path = out_dir / f"{table.name}.csv"
    if path.exists() and not overwrite:
        raise GreatGeneratorMCPError(
            f"Output file already exists: {path}. Pass overwrite=True to replace it."
        )
    frame.to_csv(path, index=False)
    return {
        "status": "completed",
        "tool": "generate_cassandra_data",
        "synthetic": True,
        "records_generated": int(len(frame)),
        "validation_status": "passed" if validation["passed"] else "failed",
        "validation": validation,
        "output_files": [str(path)],
        "warnings": [],
    }


def generate_property_graph_tool(
    schema: Mapping[str, Any],
    nodes: Mapping[str, int],
    relationships: Mapping[str, int],
    output_dir: str,
    *,
    seed: int | None = None,
    overwrite: bool = False,
    allow_large: bool = False,
    config: MCPConfig | None = None,
) -> dict[str, Any]:
    """Generate, validate, and export a bounded property graph."""

    node_counts = validate_row_mapping(
        nodes,
        allow_large=allow_large,
        config=config,
    )
    relationship_counts = validate_row_mapping(
        relationships,
        allow_large=allow_large,
        config=config,
    )
    if not isinstance(node_counts, dict) or not isinstance(relationship_counts, dict):
        raise GreatGeneratorMCPError("nodes and relationships must be row-count mappings.")
    graph = generate_property_graph(schema, node_counts, relationship_counts, seed=seed)
    validation = graph.validate()
    out_dir = resolve_output_dir(output_dir, config=config)
    paths = export_property_graph(graph, out_dir, overwrite=overwrite)
    return {
        "status": "completed",
        "tool": "generate_property_graph",
        "synthetic": True,
        "records_generated": {
            "nodes": sum(len(frame) for frame in graph.nodes.values()),
            "relationships": sum(len(frame) for frame in graph.relationships.values()),
        },
        "validation_status": "passed" if validation["passed"] else "failed",
        "validation": validation,
        "output_files": list(paths.values()),
        "warnings": [],
    }


def generate_multimodel_dataset_tool(
    contract: Mapping[str, Any] | str,
    rows: Mapping[str, int] | int,
    output_dir: str,
    *,
    targets: list[str] | tuple[str, ...] = ("relational",),
    seed: int | None = None,
    overwrite: bool = False,
    allow_large: bool = False,
    config: MCPConfig | None = None,
) -> dict[str, Any]:
    """Generate consistent projections and return bounded local artifact metadata."""

    row_counts = validate_row_mapping(rows, allow_large=allow_large, config=config)
    if row_counts is None:
        raise GreatGeneratorMCPError("rows is required.")
    contract_value = _mapping_or_safe_path(contract, config)
    normalized = load_multimodel_contract(contract_value)
    result = generate_multimodel(
        normalized,
        rows=row_counts,
        targets=list(targets),
        seed=seed,
    )
    out_dir = resolve_output_dir(output_dir, config=config)
    paths = export_multimodel(result, out_dir, overwrite=overwrite)
    validation = result.validate_consistency()
    return {
        "status": "completed",
        "tool": "generate_multimodel_dataset",
        "synthetic": True,
        "records_generated": sum(len(frame) for frame in result.canonical.values()),
        "row_counts": {name: len(frame) for name, frame in result.canonical.items()},
        "targets": sorted(result.projections),
        "validation_status": "passed" if validation["passed"] else "failed",
        "validation": validation,
        "output_files": list(paths.values()),
        "warnings": validation["warnings"],
    }


def _mapping_or_safe_path(
    value: Mapping[str, Any] | str,
    config: MCPConfig | None,
) -> Mapping[str, Any] | Path:
    if isinstance(value, Mapping):
        return value
    return resolve_input_path(value, config=config)


def _cql_or_safe_path(value: str, config: MCPConfig | None) -> str | Path:
    if "CREATE TABLE" in value.upper():
        return value
    return resolve_input_path(value, config=config)
