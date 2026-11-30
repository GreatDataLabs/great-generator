"""Local stdio and optional secure Streamable HTTP MCP entry point."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Mapping
from typing import Any

from great_generator.mcp.registry import MCPToolRegistry, MCPToolSpec
from great_generator.mcp.tools import (
    export_dataset_tool,
    generate_cassandra_data_tool,
    generate_from_schema_tool,
    generate_mongodb_documents_tool,
    generate_multimodel_dataset_tool,
    generate_property_graph_tool,
    generate_relational_tool,
    parse_ddl_tool,
    validate_query_coverage_tool,
)


def generate_from_schema(
    schema: Any,
    rows: int,
    output_dir: str,
    seed: int | None = None,
    format: str = "csv",
    required_values: Mapping[str, Any] | None = None,
    partition_by: Mapping[str, Any] | None = None,
    target_selectivity: Mapping[str, Mapping[str, float]] | None = None,
    overwrite: bool = False,
    preview_rows: int = 5,
    allow_large: bool = False,
) -> dict[str, Any]:
    """Generate synthetic data from a schema and write it to local files."""

    return generate_from_schema_tool(
        schema=schema,
        rows=rows,
        output_dir=output_dir,
        seed=seed,
        format=format,
        required_values=required_values,
        partition_by=partition_by,
        target_selectivity=target_selectivity,
        overwrite=overwrite,
        preview_rows=preview_rows,
        allow_large=allow_large,
    )


def parse_ddl(
    ddl: str,
    dialect: str = "ansi",
    include_diagnostics: bool = False,
) -> dict[str, Any]:
    """Parse SQL CREATE TABLE DDL and return a schema contract summary."""

    return parse_ddl_tool(
        ddl=ddl,
        dialect=dialect,
        include_diagnostics=include_diagnostics,
    )


def generate_relational(
    schemas: Mapping[str, Any],
    rows: Mapping[str, int] | int | None,
    output_dir: str,
    relationships: list[str | Mapping[str, str]] | None = None,
    seed: int | None = None,
    format: str = "csv",
    required_values: Mapping[str, Any] | None = None,
    partition_by: Mapping[str, Any] | None = None,
    ensure_join_coverage: bool = False,
    overwrite: bool = False,
    preview_rows: int = 5,
    allow_large: bool = False,
) -> dict[str, Any]:
    """Generate related synthetic tables and write one local file per table."""

    return generate_relational_tool(
        schemas=schemas,
        rows=rows,
        output_dir=output_dir,
        relationships=relationships,
        seed=seed,
        format=format,
        required_values=required_values,
        partition_by=partition_by,
        ensure_join_coverage=ensure_join_coverage,
        overwrite=overwrite,
        preview_rows=preview_rows,
        allow_large=allow_large,
    )


def validate_query_coverage(
    data_path: str,
    required_values: Mapping[str, Any] | None = None,
    partition_by: Mapping[str, Any] | None = None,
    target_selectivity: Mapping[str, Mapping[str, float]] | None = None,
    relationships: list[str | Mapping[str, str]] | None = None,
    ensure_join_coverage: bool = False,
) -> dict[str, Any]:
    """Validate query-aware coverage for a supported local generated dataset."""

    return validate_query_coverage_tool(
        data_path=data_path,
        required_values=required_values,
        partition_by=partition_by,
        target_selectivity=target_selectivity,
        relationships=relationships,
        ensure_join_coverage=ensure_join_coverage,
    )


def export_dataset(
    input_path: str,
    output_dir: str,
    format: str = "csv",
    overwrite: bool = False,
) -> dict[str, Any]:
    """Export a supported local generated dataset to another local file format."""

    return export_dataset_tool(
        input_path=input_path,
        output_dir=output_dir,
        format=format,
        overwrite=overwrite,
    )


def generate_mongodb_documents(
    schema: Mapping[str, Any] | str,
    documents: int,
    output_dir: str,
    seed: int | None = None,
    overwrite: bool = False,
    allow_large: bool = False,
) -> dict[str, Any]:
    """Generate validated MongoDB-compatible documents as local JSON Lines."""

    return generate_mongodb_documents_tool(
        schema,
        documents,
        output_dir,
        seed=seed,
        overwrite=overwrite,
        allow_large=allow_large,
    )


def generate_cassandra_data(
    cql: str,
    rows: int,
    output_dir: str,
    partition_profile: Mapping[str, Any] | None = None,
    seed: int | None = None,
    overwrite: bool = False,
    allow_large: bool = False,
) -> dict[str, Any]:
    """Generate partition-aware Cassandra rows as a local CSV artifact."""

    return generate_cassandra_data_tool(
        cql,
        rows,
        output_dir,
        partition_profile=partition_profile,
        seed=seed,
        overwrite=overwrite,
        allow_large=allow_large,
    )


def generate_property_graph_dataset(
    schema: Mapping[str, Any],
    nodes: Mapping[str, int],
    relationships: Mapping[str, int],
    output_dir: str,
    seed: int | None = None,
    overwrite: bool = False,
    allow_large: bool = False,
) -> dict[str, Any]:
    """Generate a validated property graph as local node and edge files."""

    return generate_property_graph_tool(
        schema,
        nodes,
        relationships,
        output_dir,
        seed=seed,
        overwrite=overwrite,
        allow_large=allow_large,
    )


def generate_multimodel_dataset(
    contract: Mapping[str, Any] | str,
    rows: Mapping[str, int] | int,
    output_dir: str,
    targets: list[str] | tuple[str, ...] = ("relational",),
    seed: int | None = None,
    overwrite: bool = False,
    allow_large: bool = False,
) -> dict[str, Any]:
    """Generate canonical entities and consistent model-specific artifacts."""

    return generate_multimodel_dataset_tool(
        contract,
        rows,
        output_dir,
        targets=targets,
        seed=seed,
        overwrite=overwrite,
        allow_large=allow_large,
    )


TOOL_SPECS: tuple[MCPToolSpec, ...] = (
    MCPToolSpec(
        name="generate_from_schema",
        description=(
            "Generate synthetic data from a schema, write a local CSV, JSONL, or Parquet "
            "file, and return row counts, columns, a small preview, warnings, and a manifest path."
        ),
        handler=generate_from_schema,
        required_scope="generate:execute",
    ),
    MCPToolSpec(
        name="parse_ddl",
        description=(
            "Parse documented SQL CREATE TABLE DDL into a Great Generator contract summary. "
            "This tool does not generate data."
        ),
        handler=parse_ddl,
        required_scope="schema:read",
    ),
    MCPToolSpec(
        name="generate_relational",
        description=(
            "Generate related synthetic tables with primary-key and foreign-key behavior, write "
            "one local output file per table, and return summaries and previews."
        ),
        handler=generate_relational,
        required_scope="generate:execute",
    ),
    MCPToolSpec(
        name="validate_query_coverage",
        description=(
            "Validate a supported local generated dataset for required values, partition dates, "
            "selectivity targets, and optional join coverage."
        ),
        handler=validate_query_coverage,
        required_scope="validate:execute",
    ),
    MCPToolSpec(
        name="export_dataset",
        description=(
            "Export a supported local generated dataset to CSV, JSONL, or Parquet under the "
            "configured allowed root."
        ),
        handler=export_dataset,
        required_scope="artifact:write",
    ),
    MCPToolSpec(
        name="generate_mongodb_documents",
        description=(
            "Generate bounded, validated MongoDB-compatible synthetic documents and write "
            "a local JSON Lines artifact. This tool never connects to MongoDB."
        ),
        handler=generate_mongodb_documents,
        required_scope="generate:execute",
    ),
    MCPToolSpec(
        name="generate_cassandra_data",
        description=(
            "Generate bounded Cassandra rows from supported CQL and write a local CSV artifact. "
            "This tool never connects to Cassandra."
        ),
        handler=generate_cassandra_data,
        required_scope="generate:execute",
    ),
    MCPToolSpec(
        name="generate_property_graph",
        description=(
            "Generate bounded property-graph nodes and relationships and write local CSV files. "
            "This tool never executes Cypher or connects to Neo4j."
        ),
        handler=generate_property_graph_dataset,
        required_scope="generate:execute",
    ),
    MCPToolSpec(
        name="generate_multimodel_dataset",
        description=(
            "Generate canonical entities and consistent relational, document, wide-column, "
            "property-graph, and optional RDF artifacts under the configured allowed root."
        ),
        handler=generate_multimodel_dataset,
        required_scope="generate:execute",
    ),
)


def list_registered_tools() -> list[str]:
    """Return the names of MCP tools exposed by this package."""

    return [tool.name for tool in TOOL_SPECS]


def tool_registry() -> MCPToolRegistry:
    """Return the transport-independent registry used by local and remote MCP."""

    return MCPToolRegistry(TOOL_SPECS)


def create_server() -> Any:
    """Create and configure the stdio MCP server."""

    server_class = _load_mcp_server_class()
    try:
        server = server_class(
            "great-generator",
            title="Great Generator",
            description="Optional local MCP server for Great Generator synthetic data tools.",
        )
    except TypeError:
        server = server_class("great-generator")
    for tool in tool_registry().available():
        server.tool(name=tool.name, description=tool.description)(tool.handler)
    return server


def _load_mcp_server_class() -> Any:
    try:
        from mcp.server.fastmcp import FastMCP

        return FastMCP
    except ImportError:
        pass
    try:
        from mcp.server.mcpserver import MCPServer

        return MCPServer
    except ImportError as exc:
        raise RuntimeError(
            "MCP support requires optional dependencies. Install with: "
            'pip install "great-generator[mcp]"'
        ) from exc


def main(argv: list[str] | None = None) -> int:
    """Run local stdio by default or explicitly configured Streamable HTTP."""

    parser = argparse.ArgumentParser(prog="great-generator-mcp")
    parser.add_argument(
        "--transport",
        choices=("stdio", "streamable-http"),
        default="stdio",
        help="stdio is local-first; Streamable HTTP requires explicit secure configuration.",
    )
    parser.add_argument("--host", default=None)
    parser.add_argument("--port", type=int, default=None)
    parser.add_argument("--path", default=None)
    parser.add_argument(
        "--dev-unauthenticated",
        action="store_true",
        help="Permit unauthenticated Streamable HTTP only on a loopback host.",
    )
    args = parser.parse_args(argv)
    if args.transport == "streamable-http":
        try:
            from great_generator.mcp.remote import load_remote_config, run_remote_server

            overrides = {
                key: value
                for key, value in {
                    "host": args.host,
                    "port": args.port,
                    "path": args.path,
                    "development_unauthenticated": args.dev_unauthenticated,
                }.items()
                if value is not None and (key != "development_unauthenticated" or value)
            }
            config = load_remote_config(**overrides)
            run_remote_server(config, tool_registry())
            return 0
        except (RuntimeError, ValueError) as exc:
            print(str(exc), file=sys.stderr)
            return 2

    try:
        server = create_server()
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    try:
        server.run(transport="stdio")
    except TypeError:
        server.run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
