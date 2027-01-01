"""Compile and independently verify offline tool and structured-output fixtures."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Mapping, Sequence
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from random import Random
from typing import Any

from ._artifacts import (
    MAX_ARTIFACT_BYTES,
    bounded_count,
    fingerprint,
    json_text,
    jsonl,
    parse_json,
    read_contract,
    write_artifacts,
)
from ._schemas import mutations, validator, witness

_UNAVAILABLE = "__unavailable_fixture_tool__"
_VALID = {"valid", "optional_omitted", "at_minimum", "at_maximum"}


def _tool_contracts(tools: Sequence[Any] | Mapping[str, Any] | str | Path) -> dict[str, Any]:
    value = read_contract(tools)
    if isinstance(value, dict):
        value = value.get("tools") if "tools" in value else [value]
    if not isinstance(value, list) or not 1 <= len(value) <= 24:
        raise ValueError("Pass 1–24 tool objects, a tools array, or a local JSON file.")
    contracts: dict[str, Any] = {}
    for entry in value:
        if not isinstance(entry, dict):
            raise ValueError("Each tool declaration must be a JSON object.")
        if "function" in entry:
            if entry.get("type") != "function" or not isinstance(entry["function"], dict):
                raise ValueError("Expected an OpenAI-style function declaration.")
            entry = entry["function"]
        name = entry.get("name")
        if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]{0,63}", name):
            raise ValueError("Tool names must be identifiers of 1–64 ASCII characters.")
        if name in contracts or name == _UNAVAILABLE:
            raise ValueError(f"Duplicate or reserved tool name: {name!r}.")
        supplied = [key for key in ("inputSchema", "parameters", "schema") if key in entry]
        if len(supplied) != 1:
            raise ValueError(f"Tool {name!r} needs exactly one inputSchema, parameters, or schema.")
        schema = entry[supplied[0]]
        if not isinstance(schema, dict) or schema.get("type") != "object":
            raise ValueError(f"Tool {name!r} requires an object input schema.")
        contracts[name] = schema
    return contracts


@dataclass
class FixtureSet:
    """Data-only scenarios. No agent or tool is executed by validation."""

    kind: str
    cases: tuple[dict[str, Any], ...]
    schemas: dict[str, Any]
    seed: int
    eligible: tuple[str, ...]
    unavailable_variants: tuple[str, ...]

    def validate(self) -> dict[str, Any]:
        """Recompute every label with JSON parsing, tool lookup and Draft 2020-12."""
        checks = {name: validator(schema) for name, schema in self.schemas.items()}
        failures = []
        counts: Counter[str] = Counter()
        seen: set[str] = set()
        for case in self.cases:
            scenario_id, variant = case["scenario_id"], case["scenario_type"]
            actual, keywords = self._observed(case, checks)
            expected = (
                "unknown_tool"
                if variant == "unknown_tool"
                else "malformed_json"
                if variant == "malformed_json"
                else "valid"
                if variant in _VALID
                else "invalid"
            )
            keyword = case.get("expected_keyword")
            metadata_ok = True
            if self.kind == "tool_calls":
                metadata_ok = (
                    case["source_tool"] in checks
                    and case["available_tools"] == sorted(checks)
                    and case["expected_tool"]
                    == (case["tool_name"] if expected == "valid" else None)
                    and json_text(case["expected_arguments"])
                    == json_text(case["arguments"] if expected == "valid" else None)
                )
            if (
                actual != expected
                or actual != case["expected_outcome"]
                or (keyword is not None and keyword not in keywords)
                or scenario_id in seen
                or not metadata_ok
            ):
                failures.append(scenario_id)
            else:
                key = variant
                if self.kind == "tool_calls":
                    key = f"{case['source_tool']}:{variant}"
                counts[key] += 1
            seen.add(scenario_id)
        return {
            "passed": not failures,
            "scenarios": len(self.cases),
            "verified": len(self.cases) - len(failures),
            "failed_scenario_ids": failures,
            "executed_tools": 0,
            "coverage": dict(sorted(counts.items())),
            "not_sampled": sorted(set(self.eligible) - counts.keys()),
            "unavailable_variants": list(self.unavailable_variants),
        }

    def _observed(self, case: dict[str, Any], checks: dict[str, Any]) -> tuple[str, set[str]]:
        if self.kind == "tool_calls":
            check = checks.get(case["tool_name"])
            if check is None:
                return "unknown_tool", set()
            payload = case["arguments"]
        else:
            try:
                payload = parse_json(case["output_text"])
            except (ValueError, RecursionError):
                return "malformed_json", set()
            check = checks["output"]
        errors = {error.validator for error in check.iter_errors(payload)}
        return ("invalid" if errors else "valid"), errors

    def manifest(self) -> dict[str, Any]:
        from great_generator import __version__

        return {
            "kind": self.kind,
            "format_version": 1,
            "great_generator_version": __version__,
            "seed": self.seed,
            "schema_fingerprint": fingerprint(self.schemas),
            "fixture_fingerprint": fingerprint(self.cases),
            "synthetic": True,
            "verified_with": "Draft 2020-12 schema, JSON parsing, and declared tool lookup",
        }

    def export(self, path: str | Path, *, overwrite: bool = False) -> dict[str, Path]:
        report = self.validate()
        if not report["passed"]:
            raise ValueError("Cannot export fixtures that fail label validation.")
        return write_artifacts(
            path,
            {
                "cases.jsonl": jsonl(self.cases),
                "schemas.json": json_text(self.schemas) + "\n",
                "manifest.json": json_text(self.manifest()) + "\n",
                "coverage.json": json_text(report) + "\n",
            },
            overwrite=overwrite,
        )


def _compile(
    kind: str,
    schemas: dict[str, Any],
    *,
    cases: int,
    include_valid: bool,
    include_invalid: bool,
    include_edge_cases: bool,
    seed: int,
) -> FixtureSet:
    count = bounded_count(cases, "cases", 1000)
    if type(seed) is not int:
        raise ValueError("seed must be an integer.")
    rng = Random(seed)
    options: dict[str, list[tuple[str, Any, str | None]]] = {}
    unavailable = set()
    for name in sorted(schemas):
        schema = schemas[name]
        check = validator(schema)
        payload = witness(schema, check, rng)
        candidates = {"valid": (payload, None)} if include_valid else {}
        attempted = set()
        for label, candidate, keyword in mutations(schema, payload):
            if not (include_invalid if keyword is not None else include_edge_cases):
                continue
            attempted.add(label)
            if label in candidates:
                continue
            errors = {error.validator for error in check.iter_errors(candidate)}
            if (keyword is None and not errors) or keyword in errors:
                candidates[label] = candidate, keyword
        if include_invalid:
            label = "unknown_tool" if kind == "tool_calls" else "malformed_json"
            candidates[label] = payload, None
        unavailable.update(f"{name}:{label}" for label in attempted - candidates.keys())
        options[name] = [(label, data, keyword) for label, (data, keyword) in candidates.items()]

    # Interleave contracts so a short request exercises different tools first.
    eligible = [
        (name, variant, payload, keyword)
        for index in range(max(map(len, options.values())))
        for name, candidates in options.items()
        for variant, payload, keyword in candidates[index : index + 1]
    ]
    if not eligible:
        raise ValueError("No applicable scenarios for the requested options.")
    rows: list[dict[str, Any]] = []
    size = 0
    for index in range(count):
        name, variant, payload, keyword = eligible[index % len(eligible)]
        outcome = (
            variant
            if variant in ("unknown_tool", "malformed_json")
            else "invalid"
            if keyword is not None
            else "valid"
        )
        item: dict[str, Any] = {
            "scenario_id": f"{'TC' if kind == 'tool_calls' else 'SO'}-{index + 1:04d}",
            "scenario_type": variant,
            "expected_outcome": outcome,
            "expected_keyword": keyword,
        }
        if kind == "tool_calls":
            item.update(
                source_tool=name,
                user_request=f"Submit a fixture call for {name}.",
                available_tools=sorted(schemas),
                tool_name=_UNAVAILABLE if variant == "unknown_tool" else name,
                arguments=deepcopy(payload),
                expected_tool=name if outcome == "valid" else None,
                expected_arguments=deepcopy(payload) if outcome == "valid" else None,
            )
        else:
            item["output_text"] = (
                '{"fixture": ' if variant == "malformed_json" else json_text(payload)
            )
        size += len(json_text(item)) + 1
        if size > MAX_ARTIFACT_BYTES:
            raise ValueError("Fixture output exceeds 8 MiB; request fewer cases.")
        rows.append(item)
    keys = tuple(
        f"{name}:{variant}" if kind == "tool_calls" else variant for name, variant, _, _ in eligible
    )
    bundle = FixtureSet(kind, tuple(rows), schemas, seed, keys, tuple(sorted(unavailable)))
    if not bundle.validate()["passed"]:
        raise RuntimeError("Internal fixture verification failed.")
    return bundle


def generate_tool_call_tests(
    tools: Sequence[Any] | Mapping[str, Any] | str | Path,
    cases: int = 24,
    *,
    include_valid: bool = True,
    include_invalid: bool = True,
    include_edge_cases: bool = True,
    seed: int = 0,
) -> FixtureSet:
    """Generate fixture calls from plain, MCP or OpenAI-style tool declarations."""
    return _compile(
        "tool_calls",
        _tool_contracts(tools),
        cases=cases,
        include_valid=include_valid,
        include_invalid=include_invalid,
        include_edge_cases=include_edge_cases,
        seed=seed,
    )


def generate_structured_output_tests(
    schema: Mapping[str, Any] | str | Path,
    cases: int = 24,
    *,
    include_valid: bool = True,
    include_invalid: bool = True,
    include_edge_cases: bool = True,
    seed: int = 0,
) -> FixtureSet:
    """Generate valid JSON texts and verified schema or parse failures."""
    contract = read_contract(schema)
    if not isinstance(contract, dict):
        raise ValueError("Structured-output schema must be a JSON object.")
    return _compile(
        "structured_output",
        {"output": contract},
        cases=cases,
        include_valid=include_valid,
        include_invalid=include_invalid,
        include_edge_cases=include_edge_cases,
        seed=seed,
    )
