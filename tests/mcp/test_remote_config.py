from __future__ import annotations

import pytest

from great_generator.mcp.remote.config import RemoteMCPConfig, load_remote_config


def test_remote_mcp_fails_closed_without_oauth():
    with pytest.raises(ValueError, match="external OAuth"):
        RemoteMCPConfig().validate()


def test_remote_mcp_allows_explicit_loopback_development():
    config = load_remote_config(
        {},
        host="127.0.0.1",
        development_unauthenticated=True,
    )

    assert config.loopback is True
    assert config.path == "/mcp"


def test_remote_mcp_rejects_unauthenticated_network_bind():
    with pytest.raises(ValueError, match="loopback"):
        load_remote_config(
            {},
            host="0.0.0.0",
            public_url="https://mcp.example.com/mcp",
            development_unauthenticated=True,
        )


def test_remote_mcp_requires_https_for_non_loopback_oauth():
    with pytest.raises(ValueError, match="HTTPS"):
        load_remote_config(
            {},
            host="0.0.0.0",
            public_url="http://mcp.example.com/mcp",
            issuer_url="https://idp.example.com/",
            audience="https://mcp.example.com/mcp",
            jwks_url="https://idp.example.com/.well-known/jwks.json",
        )


def test_remote_mcp_rejects_audience_resource_mismatch():
    with pytest.raises(ValueError, match="audience must exactly match"):
        load_remote_config(
            {},
            host="0.0.0.0",
            public_url="https://mcp.example.com/mcp",
            issuer_url="https://idp.example.com/",
            audience="api://different-resource",
            jwks_url="https://idp.example.com/.well-known/jwks.json",
        )


def test_remote_mcp_derives_strict_host_and_origin_allowlists():
    config = load_remote_config(
        {},
        host="0.0.0.0",
        public_url="https://mcp.example.com/mcp",
        issuer_url="https://idp.example.com/",
        audience="https://mcp.example.com/mcp",
        jwks_url="https://idp.example.com/.well-known/jwks.json",
    )

    assert config.transport_allowed_hosts == ("mcp.example.com",)
    assert config.transport_allowed_origins == ("https://mcp.example.com",)


def test_remote_mcp_accepts_explicit_host_and_origin_allowlists():
    config = load_remote_config(
        {
            "GREAT_GENERATOR_MCP_ALLOWED_HOSTS": "mcp.example.com,mcp.example.com:443",
            "GREAT_GENERATOR_MCP_ALLOWED_ORIGINS": "https://console.example.com",
        },
        host="0.0.0.0",
        public_url="https://mcp.example.com/mcp",
        issuer_url="https://idp.example.com/",
        audience="https://mcp.example.com/mcp",
        jwks_url="https://idp.example.com/.well-known/jwks.json",
    )

    assert config.transport_allowed_hosts == (
        "mcp.example.com",
        "mcp.example.com:443",
    )
    assert config.transport_allowed_origins == ("https://console.example.com",)


def test_remote_run_passes_limits_and_transport_allowlists(monkeypatch):
    try:
        from mcp.server.transport_security import TransportSecuritySettings  # noqa: F401
    except ImportError:
        pytest.skip("MCP Python SDK v2 is an optional dependency")

    from great_generator.mcp.remote import app

    captured = {}

    class FakeServer:
        def run(self, **kwargs):
            captured.update(kwargs)

    monkeypatch.setattr(app, "build_remote_server", lambda config, registry=None: FakeServer())
    config = load_remote_config(
        {},
        host="127.0.0.1",
        port=8123,
        development_unauthenticated=True,
    )

    app.run_remote_server(config)

    assert captured["transport"] == "streamable-http"
    assert captured["max_request_body_size"] == config.max_request_body_size
    assert captured["max_sessions"] == config.max_sessions
    assert captured["transport_security"].enable_dns_rebinding_protection is True
    assert "127.0.0.1:8123" in captured["transport_security"].allowed_hosts


def test_authenticated_remote_server_enables_token_resource_binding():
    try:
        from mcp.server.mcpserver import MCPServer  # noqa: F401
    except ImportError:
        pytest.skip("MCP Python SDK v2 is an optional dependency")

    from great_generator.mcp.remote.app import build_remote_server

    config = load_remote_config(
        {},
        host="0.0.0.0",
        public_url="https://mcp.example.com/mcp",
        issuer_url="https://idp.example.com/",
        audience="https://mcp.example.com/mcp",
        jwks_url="https://idp.example.com/.well-known/jwks.json",
    )
    server = build_remote_server(config)

    assert server.settings.auth.validate_token_resource is True
    assert len(server._tool_manager.list_tools()) == 9
