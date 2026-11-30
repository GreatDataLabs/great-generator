"""Fail-closed configuration for remote MCP deployments."""

from __future__ import annotations

import ipaddress
import os
from collections.abc import Mapping
from dataclasses import dataclass
from urllib.parse import urlsplit


@dataclass(frozen=True)
class RemoteMCPConfig:
    host: str = "127.0.0.1"
    port: int = 8000
    path: str = "/mcp"
    public_url: str = "http://127.0.0.1:8000/mcp"
    issuer_url: str | None = None
    audience: str | None = None
    jwks_url: str | None = None
    algorithms: tuple[str, ...] = ("RS256", "ES256")
    max_request_body_size: int = 1_048_576
    max_sessions: int = 100
    development_unauthenticated: bool = False
    allowed_hosts: tuple[str, ...] = ()
    allowed_origins: tuple[str, ...] = ()

    @property
    def loopback(self) -> bool:
        if self.host.lower() == "localhost":
            return True
        try:
            return ipaddress.ip_address(self.host).is_loopback
        except ValueError:
            return False

    @property
    def authentication_configured(self) -> bool:
        return bool(self.issuer_url and self.audience and self.jwks_url)

    @property
    def transport_allowed_hosts(self) -> tuple[str, ...]:
        if self.allowed_hosts:
            return tuple(item.lower() for item in self.allowed_hosts)
        if self.loopback:
            return (
                "127.0.0.1",
                f"127.0.0.1:{self.port}",
                "localhost",
                f"localhost:{self.port}",
                "[::1]",
                f"[::1]:{self.port}",
            )
        parsed = urlsplit(self.public_url)
        if not parsed.hostname:
            return ()
        hostname = parsed.hostname.lower()
        values = [hostname]
        if parsed.port is not None:
            values.append(f"{hostname}:{parsed.port}")
        return tuple(values)

    @property
    def transport_allowed_origins(self) -> tuple[str, ...]:
        if self.allowed_origins:
            return self.allowed_origins
        if self.loopback:
            return (
                f"http://127.0.0.1:{self.port}",
                f"http://localhost:{self.port}",
                f"http://[::1]:{self.port}",
            )
        parsed = urlsplit(self.public_url)
        if not parsed.scheme or not parsed.netloc:
            return ()
        return (f"{parsed.scheme.lower()}://{parsed.netloc.lower()}",)

    def validate(self) -> None:
        if not 1 <= self.port <= 65_535:
            raise ValueError("Remote MCP port must be between 1 and 65535.")
        if not self.path.startswith("/") or ".." in self.path:
            raise ValueError("Remote MCP path must be an absolute safe URL path.")
        if self.max_request_body_size < 1:
            raise ValueError("max_request_body_size must be positive.")
        if self.max_sessions < 1:
            raise ValueError("max_sessions must be positive.")
        if self.development_unauthenticated and not self.loopback:
            raise ValueError("Unauthenticated remote MCP is permitted only on a loopback host.")
        if not self.development_unauthenticated and not self.authentication_configured:
            raise ValueError(
                "Remote MCP requires an external OAuth issuer, audience, and JWKS URL. "
                "For local development only, bind to loopback and explicitly set "
                "GREAT_GENERATOR_MCP_DEV_UNAUTHENTICATED=true."
            )
        if not self.loopback and not self.public_url.lower().startswith("https://"):
            raise ValueError("Non-loopback remote MCP deployments require an HTTPS public URL.")
        if (
            not self.development_unauthenticated
            and self.authentication_configured
            and self.audience != self.public_url
        ):
            raise ValueError(
                "Remote MCP OAuth audience must exactly match the public MCP resource URL."
            )
        parsed_public_url = urlsplit(self.public_url)
        if parsed_public_url.username or parsed_public_url.password:
            raise ValueError("Remote MCP public_url must not contain credentials.")
        if not self.transport_allowed_hosts:
            raise ValueError("Remote MCP requires at least one allowed Host header value.")


def load_remote_config(
    env: Mapping[str, str] | None = None,
    **overrides: object,
) -> RemoteMCPConfig:
    values = env if env is not None else os.environ
    host = str(overrides.get("host") or values.get("GREAT_GENERATOR_MCP_HOST", "127.0.0.1"))
    port = int(overrides.get("port") or values.get("GREAT_GENERATOR_MCP_PORT", "8000"))
    path = str(overrides.get("path") or values.get("GREAT_GENERATOR_MCP_PATH", "/mcp"))
    config = RemoteMCPConfig(
        host=host,
        port=port,
        path=path,
        public_url=str(
            overrides.get("public_url")
            or values.get("GREAT_GENERATOR_MCP_PUBLIC_URL", f"http://{host}:{port}{path}")
        ),
        issuer_url=_optional(
            overrides.get("issuer_url") or values.get("GREAT_GENERATOR_MCP_OAUTH_ISSUER")
        ),
        audience=_optional(
            overrides.get("audience") or values.get("GREAT_GENERATOR_MCP_OAUTH_AUDIENCE")
        ),
        jwks_url=_optional(
            overrides.get("jwks_url") or values.get("GREAT_GENERATOR_MCP_OAUTH_JWKS_URL")
        ),
        algorithms=tuple(
            item.strip()
            for item in str(values.get("GREAT_GENERATOR_MCP_JWT_ALGORITHMS", "RS256,ES256")).split(
                ","
            )
            if item.strip()
        ),
        max_request_body_size=int(values.get("GREAT_GENERATOR_MCP_MAX_REQUEST_BYTES", "1048576")),
        max_sessions=int(values.get("GREAT_GENERATOR_MCP_MAX_SESSIONS", "100")),
        development_unauthenticated=_boolean(
            overrides.get("development_unauthenticated")
            if "development_unauthenticated" in overrides
            else values.get("GREAT_GENERATOR_MCP_DEV_UNAUTHENTICATED", "false")
        ),
        allowed_hosts=_csv_values(values.get("GREAT_GENERATOR_MCP_ALLOWED_HOSTS")),
        allowed_origins=_csv_values(values.get("GREAT_GENERATOR_MCP_ALLOWED_ORIGINS")),
    )
    config.validate()
    return config


def _optional(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _boolean(value: object) -> bool:
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def _csv_values(value: str | None) -> tuple[str, ...]:
    if not value:
        return ()
    return tuple(item.strip() for item in value.split(",") if item.strip())
