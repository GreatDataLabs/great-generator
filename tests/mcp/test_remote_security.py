from __future__ import annotations

import asyncio
import sys
import types

import pytest

from great_generator.mcp.remote.auth import JWTTokenVerifier, require_scope
from great_generator.mcp.remote.config import RemoteMCPConfig


def _authenticated_config() -> RemoteMCPConfig:
    return RemoteMCPConfig(
        public_url="https://mcp.example.com/mcp",
        issuer_url="https://identity.example.com/",
        audience="https://mcp.example.com/mcp",
        jwks_url="https://identity.example.com/.well-known/jwks.json",
    )


def test_jwt_verifier_rejects_invalid_token_without_network(monkeypatch):
    class RejectingJWKClient:
        def get_signing_key_from_jwt(self, _token):
            raise ValueError("invalid token")

    verifier = JWTTokenVerifier.__new__(JWTTokenVerifier)
    verifier.config = _authenticated_config()
    verifier._jwk_client = RejectingJWKClient()
    verifier._jwt = object()

    async def immediate_to_thread(function, *args, **kwargs):
        return function(*args, **kwargs)

    monkeypatch.setattr(asyncio, "to_thread", immediate_to_thread)

    coroutine = verifier.verify_token("not-a-jwt")
    with pytest.raises(StopIteration) as completed:
        coroutine.send(None)
    assert completed.value.value is None


def test_require_scope_allows_matching_tool_scope(monkeypatch):
    module_name = "mcp.server.auth.middleware.auth_context"
    auth_context = types.ModuleType(module_name)
    auth_context.get_access_token = lambda: types.SimpleNamespace(
        scopes=["schema:read", "generate:execute"]
    )
    monkeypatch.setitem(sys.modules, module_name, auth_context)

    require_scope("generate:execute")


def test_require_scope_denies_missing_tool_scope(monkeypatch):
    module_name = "mcp.server.auth.middleware.auth_context"
    auth_context = types.ModuleType(module_name)
    auth_context.get_access_token = lambda: types.SimpleNamespace(scopes=["schema:read"])
    monkeypatch.setitem(sys.modules, module_name, auth_context)

    with pytest.raises(PermissionError, match="missing required scope"):
        require_scope("artifact:write")
