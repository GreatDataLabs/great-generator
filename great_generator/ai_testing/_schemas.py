"""Bounded JSON witness planning and independent Draft 2020-12 validation."""

from __future__ import annotations

import math
import re
from collections.abc import Iterator
from copy import deepcopy
from datetime import date, datetime, timedelta
from random import Random
from typing import Any

_COMMON = {"type", "title", "description", "enum", "default", "examples"}
_KEYWORDS = {
    "object": {"properties", "required", "additionalProperties"},
    "array": {"items", "minItems", "maxItems"},
    "string": {"minLength", "maxLength", "format"},
    "integer": {"minimum", "maximum"},
    "number": {"minimum", "maximum"},
    "boolean": set(),
    "null": set(),
}
_WRONG = {
    "object": [],
    "array": {},
    "string": 0,
    "integer": "not an integer",
    "number": "not a number",
    "boolean": 0,
    "null": False,
}
_DRAFT = "https://json-schema.org/draft/2020-12/schema"


def validator(schema: dict[str, Any]) -> Any:
    """Build a validator for reviewed data-only keywords; no reference resolution."""
    try:
        from jsonschema import Draft202012Validator, FormatChecker
        from jsonschema.exceptions import SchemaError
    except ImportError as error:
        raise ImportError(
            'Install offline fixture support: pip install "great-generator[ai-testing]"'
        ) from error

    if _check_subset(schema, "$", 0) > 256:
        raise ValueError("Schema $: maximum expanded payload is 256 nodes.")
    checker = FormatChecker(formats=[])
    checker.checks("date", (ValueError,))(_is_date)
    checker.checks("date-time", (ValueError,))(_is_datetime)
    try:
        Draft202012Validator.check_schema(schema)
    except SchemaError as error:
        path = ".".join(map(str, error.absolute_path)) or "$"
        raise ValueError(f"Invalid JSON Schema at {path}: {error.message}") from error
    return Draft202012Validator(schema, format_checker=checker)


def _check_subset(schema: Any, path: str, depth: int) -> int:
    if not isinstance(schema, dict) or depth > 6:
        raise ValueError(f"Schema {path}: expected a JSON object at depth <= 6.")
    kind = schema.get("type")
    if not isinstance(kind, str) or kind not in _KEYWORDS:
        raise ValueError(f"Schema {path}: expected one supported explicit type.")
    unknown = schema.keys() - _COMMON - _KEYWORDS[kind] - ({"$schema"} if depth == 0 else set())
    if unknown:
        raise ValueError(f"Schema {path}: unsupported keywords: {', '.join(sorted(unknown))}.")
    if "$schema" in schema and schema["$schema"] != _DRAFT:
        raise ValueError(f"Schema {path}: only Draft 2020-12 is supported.")
    if "enum" in schema:
        values = schema["enum"]
        if (
            kind in {"object", "array"}
            or not isinstance(values, list)
            or not 1 <= len(values) <= 64
        ):
            raise ValueError(f"Schema {path}: enum requires 1–64 scalar candidates.")
        for value in values:
            if isinstance(value, (dict, list)) or isinstance(value, str) and len(value) > 256:
                raise ValueError(f"Schema {path}: enum entries must be bounded scalar values.")
    if kind == "object":
        props = schema.get("properties", {})
        if not isinstance(props, dict) or len(props) > 24 or any(len(key) > 96 for key in props):
            raise ValueError(f"Schema {path}: properties must be an object with up to 24 keys.")
        required = schema.get("required", [])
        if not isinstance(required, list) or any(
            not isinstance(key, str) or key not in props for key in required
        ):
            raise ValueError(f"Schema {path}: required keys must be declared in properties.")
        if type(schema.get("additionalProperties", True)) is not bool:
            raise ValueError(f"Schema {path}: additionalProperties must be boolean.")
        return 1 + sum(
            _check_subset(item, f"{path}.{key}", depth + 1) for key, item in props.items()
        )
    if kind == "array":
        _, cap = _limits(schema, "minItems", "maxItems", 8, path)
        expanded = _check_subset(schema.get("items"), f"{path}[]", depth + 1)
        return 1 + cap * expanded
    if kind == "string":
        _limits(schema, "minLength", "maxLength", 256, path)
        if "format" in schema and schema["format"] not in ("date", "date-time"):
            raise ValueError(f"Schema {path}: only date and date-time formats are supported.")
    if kind in ("number", "integer"):
        for key in ("minimum", "maximum"):
            if key in schema:
                value = schema[key]
                if type(value) not in (int, float) or not -(10**12) <= value <= 10**12:
                    raise ValueError(f"Schema {path}: {key} must be numeric and within ±10^12.")
        if "minimum" in schema and "maximum" in schema and schema["minimum"] > schema["maximum"]:
            raise ValueError(f"Schema {path}: minimum is greater than maximum.")
    return 1


def _limits(
    schema: dict[str, Any], min_key: str, max_key: str, cap: int, path: str
) -> tuple[int, int]:
    low, high = schema.get(min_key, 0), schema.get(max_key, cap)
    if type(low) is not int or type(high) is not int or not 0 <= low <= high <= cap:
        raise ValueError(f"Schema {path}: expected 0 <= {min_key} <= {max_key} <= {cap}.")
    return low, high


def _is_date(value: Any) -> bool:
    if not isinstance(value, str):
        return True
    return re.fullmatch(r"\d{4}-\d{2}-\d{2}", value) is not None and bool(date.fromisoformat(value))


def _is_datetime(value: Any) -> bool:
    if not isinstance(value, str):
        return True
    match = re.fullmatch(
        r"\d{4}-\d{2}-\d{2}[Tt]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:[Zz]|[+-](?:[01]\d|2[0-3]):[0-5]\d)",
        value,
    )
    return match is not None and bool(datetime.fromisoformat(value.upper().replace("Z", "+00:00")))


def _numeric_bounds(schema: dict[str, Any]) -> tuple[Any, Any]:
    low, high = schema.get("minimum"), schema.get("maximum")
    if low is None:
        low = min(0, high - 9) if high is not None else 0
    if high is None:
        high = max(9, low + 9)
    if schema["type"] == "integer":
        return math.ceil(low), math.floor(high)
    return low, high


def witness(schema: dict[str, Any], check: Any, rng: Random) -> Any:
    """Construct one compact valid witness; validation, not construction, labels it."""
    if "enum" in schema:
        choices = [item for item in schema["enum"] if check.is_valid(item)]
        if choices:
            return rng.choice(choices)
        raise ValueError("No enum candidate satisfies its declared schema.")
    kind = schema["type"]
    if kind == "object":
        value = {
            key: witness(spec, check.evolve(schema=spec), rng)
            for key, spec in sorted(schema.get("properties", {}).items())
        }
    elif kind == "array":
        low, high = _limits(schema, "minItems", "maxItems", 8, "$")
        item = schema["items"]
        value = [
            witness(item, check.evolve(schema=item), rng) for _ in range(max(low, min(high, 1)))
        ]
    elif kind in ("number", "integer"):
        low, high = _numeric_bounds(schema)
        if low > high:
            raise ValueError("Numeric bounds have no supported witness.")
        value = rng.randint(low, high) if kind == "integer" else rng.uniform(low, high)
    elif kind == "string":
        low, high = _limits(schema, "minLength", "maxLength", 256, "$")
        calendar = date(2025, 1, 1) + timedelta(days=rng.randrange(365))
        if schema.get("format") in ("date", "date-time"):
            value = calendar.isoformat()
            if schema["format"] == "date-time":
                if low == 25:
                    value += "T12:00:00+00:00"
                else:
                    suffix = "." + "0" * max(1, low - 21) if low > 20 else ""
                    value += "T12:00:00" + suffix + "Z"
        else:
            value = "".join(
                rng.choice("abcdefghijklmnopqrstuvwxyz") for _ in range(max(low, min(high, 8)))
            )
    elif kind == "boolean":
        value = bool(rng.randrange(2))
    else:
        value = None
    if not check.is_valid(value):
        raise ValueError(f"No supported {kind} witness satisfies its declared constraints.")
    return value


def mutations(schema: dict[str, Any], value: Any) -> Iterator[tuple[str, Any, str | None]]:
    """Yield one-site candidates: label, payload and expected failing keyword, if any."""
    kind = schema["type"]
    yield "wrong_type", _WRONG[kind], "type"
    if "enum" in schema:
        alternatives = {
            "string": ["", "not-in-enum", *(str(i) for i in range(65))],
            "integer": list(range(-1, 66)),
            "number": list(range(-1, 66)),
            "boolean": [True, False],
            "null": [None],
        }
        for alternate in alternatives[kind]:
            if alternate not in schema["enum"]:
                yield "invalid_enum", alternate, "enum"
                break
    if kind == "object":
        for key in sorted(schema.get("required", [])):
            altered = dict(value)
            del altered[key]
            yield "missing_required", altered, "required"
        extra = "__fixture_extra__"
        while extra in value:
            extra += "_"
        if schema.get("additionalProperties") is False:
            yield "extra_property", {**value, extra: True}, "additionalProperties"
        required = set(schema.get("required", []))
        if set(value) - required:
            yield (
                "optional_omitted",
                {key: item for key, item in value.items() if key in required},
                None,
            )
        for key, item in sorted(value.items()):
            for label, changed, keyword in mutations(schema["properties"][key], item):
                yield label, {**value, key: changed}, keyword
    elif kind == "array":
        if schema.get("minItems", 0):
            yield "too_few_items", value[: schema["minItems"] - 1], "minItems"
        if "maxItems" in schema:
            yield (
                "too_many_items",
                [deepcopy(value[0]) if value else None] * (schema["maxItems"] + 1),
                "maxItems",
            )
        if value:
            for label, changed, keyword in mutations(schema["items"], value[0]):
                yield label, [changed, *value[1:]], keyword
    elif kind in ("number", "integer"):
        low, high = _numeric_bounds(schema)
        for keyword, boundary, direction in (("minimum", low, -1), ("maximum", high, 1)):
            if keyword in schema:
                yield f"at_{keyword}", boundary, None
                outside = (
                    boundary + direction
                    if kind == "integer"
                    else math.nextafter(boundary, direction * math.inf)
                )
                yield f"outside_{keyword}", outside, keyword
    elif kind == "string":
        if schema.get("minLength", 0):
            yield "too_short", "a" * (schema["minLength"] - 1), "minLength"
        if "maxLength" in schema:
            yield "too_long", "a" * (schema["maxLength"] + 1), "maxLength"
        if "format" in schema:
            yield "bad_format", "x" * len(value), "format"
