"""Build and run a fail-closed Streamable HTTP MCP resource server."""

from __future__ import annotations

from functools import wraps
from typing import Any

from great_generator.mcp.registry import MCPToolRegistry

from .auth import JWTTokenVerifier, require_scope
from .config import RemoteMCPConfig


def build_remote_server(config: RemoteMCPConfig, registry: MCPToolRegistry | None = None) -> Any:
    config.validate()
    try:
        from mcp.server.auth.settings import AuthSettings
        from mcp.server.mcpserver import MCPServer
    except ImportError as exc:  # pragma: no cover - optional dependency
        raise RuntimeError(
            "Remote MCP requires MCP Python SDK v2 and Python 3.11+. Install with: "
            'pip install "great-generator[mcp-remote]"'
        ) from exc
    from great_generator.mcp.server import tool_registry

    active_registry = registry or tool_registry()
    kwargs: dict[str, Any] = {}
    if not config.development_unauthenticated:
        kwargs["token_verifier"] = JWTTokenVerifier(config)
        kwargs["auth"] = AuthSettings(
            issuer_url=config.issuer_url,
            resource_server_url=config.public_url,
            required_scopes=[],
            validate_token_resource=True,
        )
    server = MCPServer(
        "great-generator",
        title="Great Generator",
        description="Secure remote access to bounded synthetic data generation tools.",
        **kwargs,
    )
    for spec in active_registry.available():
        handler = spec.handler
        if not config.development_unauthenticated:
            handler = _scope_guard(handler, spec.required_scope)
        server.tool(name=spec.name, description=spec.description)(handler)
    return server


def run_remote_server(config: RemoteMCPConfig, registry: MCPToolRegistry | None = None) -> None:
    server = build_remote_server(config, registry)
    try:
        from mcp.server.transport_security import TransportSecuritySettings
    except ImportError as exc:  # pragma: no cover - optional dependency
        raise RuntimeError(
            "Remote MCP transport security requires MCP Python SDK 2.1 or later."
        ) from exc
    transport_security = TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=list(config.transport_allowed_hosts),
        allowed_origins=list(config.transport_allowed_origins),
    )
    server.run(
        transport="streamable-http",
        host=config.host,
        port=config.port,
        streamable_http_path=config.path,
        max_request_body_size=config.max_request_body_size,
        max_sessions=config.max_sessions,
        transport_security=transport_security,
    )


def _scope_guard(handler: Any, scope: str) -> Any:
    @wraps(handler)
    def guarded(*args: Any, **kwargs: Any) -> Any:
        require_scope(scope)
        return handler(*args, **kwargs)

    return guarded
