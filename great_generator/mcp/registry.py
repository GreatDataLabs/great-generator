"""Shared MCP tool registry used by local and remote transports."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class MCPToolSpec:
    """Stable MCP tool metadata independent of the transport implementation."""

    name: str
    description: str
    handler: Callable[..., dict[str, Any]]
    required_scope: str


class MCPToolRegistry:
    """Ordered registry that rejects accidental duplicate tool names."""

    def __init__(self, tools: Iterable[MCPToolSpec] = ()) -> None:
        self._tools: dict[str, MCPToolSpec] = {}
        for tool in tools:
            self.register(tool)

    def register(self, tool: MCPToolSpec) -> None:
        if tool.name in self._tools:
            raise ValueError(f"MCP tool {tool.name!r} is already registered.")
        self._tools[tool.name] = tool

    def available(self) -> tuple[MCPToolSpec, ...]:
        return tuple(self._tools.values())

    def names(self) -> list[str]:
        return list(self._tools)

    def get(self, name: str) -> MCPToolSpec:
        try:
            return self._tools[name]
        except KeyError as exc:
            raise KeyError(f"Unknown MCP tool: {name}") from exc
