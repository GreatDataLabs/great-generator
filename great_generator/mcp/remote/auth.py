"""OAuth resource-server token verification for remote MCP."""

from __future__ import annotations

import asyncio
from typing import Any

from .config import RemoteMCPConfig


class JWTTokenVerifier:
    """MCP TokenVerifier-compatible JWKS verifier with issuer/audience checks."""

    def __init__(self, config: RemoteMCPConfig) -> None:
        if not config.authentication_configured:
            raise ValueError("JWTTokenVerifier requires issuer, audience, and JWKS URL.")
        self.config = config
        try:
            import jwt
        except ImportError as exc:  # pragma: no cover - optional dependency
            raise RuntimeError(
                "Remote JWT verification requires PyJWT. Install with: "
                'pip install "great-generator[mcp-remote]"'
            ) from exc
        self._jwt = jwt
        self._jwk_client = jwt.PyJWKClient(str(config.jwks_url), cache_keys=True)

    async def verify_token(self, token: str) -> Any | None:
        try:
            signing_key = await asyncio.to_thread(self._jwk_client.get_signing_key_from_jwt, token)
            claims = self._jwt.decode(
                token,
                signing_key.key,
                algorithms=list(self.config.algorithms),
                issuer=self.config.issuer_url,
                audience=self.config.audience,
                options={"require": ["exp", "iss", "aud", "sub"]},
            )
        except Exception:
            return None
        try:
            from mcp.server.auth.provider import AccessToken
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError(
                "Secure remote MCP requires MCP Python SDK v2 or later on Python 3.11+."
            ) from exc
        return AccessToken(
            token=token,
            client_id=str(claims.get("client_id", claims["sub"])),
            scopes=_scopes(claims),
            expires_at=int(claims["exp"]),
            resource=str(self.config.audience),
            claims=dict(claims),
        )


def require_scope(scope: str) -> None:
    try:
        from mcp.server.auth.middleware.auth_context import get_access_token
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("Tool authorization requires MCP Python SDK v2 or later.") from exc
    token = get_access_token()
    if token is None:
        raise PermissionError("Authenticated remote MCP access is required.")
    if scope not in set(getattr(token, "scopes", ())):
        raise PermissionError(f"The access token is missing required scope: {scope}")


def _scopes(claims: dict[str, Any]) -> list[str]:
    raw = claims.get("scope", claims.get("scp", ()))
    if isinstance(raw, str):
        return [item for item in raw.split() if item]
    if isinstance(raw, list):
        return [str(item) for item in raw]
    return []
