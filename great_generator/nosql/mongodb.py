"""BSON-aware deterministic MongoDB document generation."""

from __future__ import annotations

import base64
import hashlib
import json
import uuid
from collections.abc import Mapping, Sequence
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

import numpy as np
from faker import Faker


class MongoSchemaError(ValueError):
    """Raised for unsupported or invalid MongoDB schema metadata."""


def generate_mongodb(
    schema: Mapping[str, Any] | str | Path,
    documents: int = 100,
    seed: int | None = None,
    *,
    max_depth: int = 6,
    array_size: int | tuple[int, int] = (0, 3),
    reference_values: Mapping[str, Sequence[Any]] | None = None,
    anomalies: Mapping[str, float] | None = None,
) -> list[dict[str, Any]]:
    """Generate nested documents from MongoDB ``$jsonSchema`` or JSON Schema.

    ``reference_values`` maps dotted property paths to existing IDs and is the
    explicit bridge for cross-collection references.  No database is read.
    """

    count = int(documents)
    if count < 0:
        raise ValueError("documents must be zero or greater.")
    if max_depth < 1:
        raise ValueError("max_depth must be at least 1.")
    normalized = _load_schema(schema)
    if "$jsonSchema" in normalized:
        normalized = normalized["$jsonSchema"]
    normalized = _normalize_schema_mapping(normalized)
    if not isinstance(normalized, Mapping):
        raise MongoSchemaError("MongoDB schema must be a mapping.")
    rng = np.random.default_rng(0 if seed is None else int(seed))
    fake = Faker()
    fake.seed_instance(0 if seed is None else int(seed))
    array_bounds = _array_bounds(array_size)
    refs = {str(path): tuple(values) for path, values in (reference_values or {}).items()}
    generated = [
        _generate_value(
            normalized,
            rng=rng,
            fake=fake,
            path="",
            index=index,
            depth=0,
            max_depth=max_depth,
            array_bounds=array_bounds,
            references=refs,
            seed=seed,
        )
        for index in range(count)
    ]
    if any(not isinstance(item, dict) for item in generated):
        raise MongoSchemaError("The root MongoDB schema must describe an object.")
    documents_out = [dict(item) for item in generated]
    _apply_anomalies(documents_out, normalized, anomalies or {}, rng)
    return documents_out


def validate_mongodb_documents(
    documents: Sequence[Mapping[str, Any]],
    schema: Mapping[str, Any] | str | Path,
) -> dict[str, Any]:
    """Validate the supported MongoDB schema subset without requiring PyMongo."""

    normalized = _load_schema(schema)
    if "$jsonSchema" in normalized:
        normalized = normalized["$jsonSchema"]
    normalized = _normalize_schema_mapping(normalized)
    errors: list[dict[str, Any]] = []
    for index, document in enumerate(documents):
        _validate_value(document, normalized, path="$", errors=errors, document_index=index)
    identities = [document.get("_id") for document in documents if "_id" in document]
    identity_keys = [str(value) for value in identities]
    if len(identity_keys) != len(set(identity_keys)):
        errors.append({"document": None, "path": "$._id", "message": "duplicate _id values"})
    return {
        "passed": not errors,
        "document_count": len(documents),
        "errors": errors,
        "synthetic": True,
    }


def export_mongodb(
    documents: Sequence[Mapping[str, Any]],
    path: str | Path,
    *,
    format: str = "jsonl",
    overwrite: bool = False,
) -> Path:
    """Export documents as JSONL or MongoDB Extended JSON."""

    output = Path(path)
    if output.exists() and not overwrite:
        raise FileExistsError(f"Output already exists: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    normalized = format.lower().replace("_", "-")
    if normalized not in {"jsonl", "extended-json", "json"}:
        raise ValueError("MongoDB export format must be jsonl, json, or extended-json.")
    if normalized == "extended-json":
        try:
            from bson import json_util

            text = "\n".join(json_util.dumps(document) for document in documents)
        except ImportError:
            text = "\n".join(
                json.dumps(_extended_json_value(document), sort_keys=True) for document in documents
            )
    elif normalized == "json":
        text = json.dumps(list(documents), indent=2, default=_json_default)
    else:
        text = "\n".join(json.dumps(document, default=_json_default) for document in documents)
    output.write_text(text + ("\n" if text else ""), encoding="utf-8")
    return output


def write_mongodb(
    documents: Sequence[Mapping[str, Any]],
    collection: Any,
    *,
    allow_write: bool = False,
    batch_size: int = 1_000,
    ordered: bool = False,
) -> dict[str, Any]:
    """Insert into an explicitly supplied PyMongo collection.

    This helper never drops, replaces, updates, or deletes.  The caller owns
    authentication and must opt in with ``allow_write=True``.
    """

    if not allow_write:
        raise PermissionError("MongoDB writes require explicit allow_write=True.")
    if batch_size < 1:
        raise ValueError("batch_size must be at least 1.")
    if not hasattr(collection, "insert_many"):
        raise TypeError("collection must provide the PyMongo insert_many API.")
    inserted = 0
    failures: list[dict[str, Any]] = []
    for start in range(0, len(documents), batch_size):
        batch = [dict(item) for item in documents[start : start + batch_size]]
        try:
            result = collection.insert_many(batch, ordered=ordered)
            inserted += len(getattr(result, "inserted_ids", batch))
        except Exception as exc:  # database driver error types are optional
            failures.append(
                {"batch_start": start, "error": type(exc).__name__, "message": str(exc)}
            )
            if ordered:
                break
    return {
        "status": "completed" if not failures else "partial",
        "requested": len(documents),
        "inserted": inserted,
        "failures": failures,
        "destructive_operations": False,
    }


def _generate_value(
    spec: Mapping[str, Any],
    *,
    rng: np.random.Generator,
    fake: Faker,
    path: str,
    index: int,
    depth: int,
    max_depth: int,
    array_bounds: tuple[int, int],
    references: Mapping[str, tuple[Any, ...]],
    seed: int | None,
) -> Any:
    if depth > max_depth:
        raise MongoSchemaError(f"Schema nesting exceeds max_depth={max_depth} at {path or '$'}.")
    if path in references and references[path]:
        values = references[path]
        return values[index % len(values)]
    if "enum" in spec:
        values = tuple(spec.get("enum") or ())
        return values[index % len(values)] if values else None
    if "default" in spec:
        return spec["default"]
    bson_type = spec.get("bsonType", spec.get("type", "string"))
    if isinstance(bson_type, Sequence) and not isinstance(bson_type, str):
        choices = [item for item in bson_type if item != "null"]
        if "null" in bson_type and rng.random() < 0.1:
            return None
        bson_type = choices[0] if choices else "null"
    normalized_type = str(bson_type).lower()
    if normalized_type in {"object", "document"} or "properties" in spec:
        properties = spec.get("properties", {})
        if not isinstance(properties, Mapping):
            raise MongoSchemaError(f"properties must be a mapping at {path or '$'}.")
        required = set(spec.get("required", ()) or ())
        result: dict[str, Any] = {}
        for name, child in properties.items():
            if not isinstance(child, Mapping):
                raise MongoSchemaError(f"Property schema for {name!r} must be a mapping.")
            child_path = f"{path}.{name}" if path else str(name)
            if name not in required and rng.random() < float(child.get("omitRate", 0.08)):
                continue
            result[str(name)] = _generate_value(
                child,
                rng=rng,
                fake=fake,
                path=child_path,
                index=index,
                depth=depth + 1,
                max_depth=max_depth,
                array_bounds=array_bounds,
                references=references,
                seed=seed,
            )
        return result
    if normalized_type == "array":
        item_spec = spec.get("items", {})
        if not isinstance(item_spec, Mapping):
            raise MongoSchemaError(f"Array items must be a schema mapping at {path or '$'}.")
        minimum = int(spec.get("minItems", array_bounds[0]))
        maximum = int(spec.get("maxItems", array_bounds[1]))
        if maximum < minimum:
            raise MongoSchemaError(f"maxItems must be >= minItems at {path or '$'}.")
        size = int(rng.integers(minimum, maximum + 1))
        return [
            _generate_value(
                item_spec,
                rng=rng,
                fake=fake,
                path=f"{path}[]",
                index=index * max(size, 1) + offset,
                depth=depth + 1,
                max_depth=max_depth,
                array_bounds=array_bounds,
                references=references,
                seed=seed,
            )
            for offset in range(size)
        ]
    if normalized_type in {"int", "long", "integer"}:
        low = int(spec.get("minimum", spec.get("min", 0)))
        high = int(spec.get("maximum", spec.get("max", max(low + 1000, 1000))))
        return int(rng.integers(low, high + 1))
    if normalized_type in {"double", "decimal", "decimal128", "number"}:
        low = float(spec.get("minimum", spec.get("min", 0.0)))
        high = float(spec.get("maximum", spec.get("max", max(low + 1000.0, 1000.0))))
        value = float(rng.uniform(low, high))
        if normalized_type in {"decimal", "decimal128"}:
            try:
                from bson.decimal128 import Decimal128

                return Decimal128(str(round(value, 2)))
            except ImportError:
                return Decimal(str(round(value, 2)))
        return value
    if normalized_type in {"bool", "boolean"}:
        return bool(rng.integers(0, 2))
    if normalized_type in {"date", "timestamp"}:
        start = datetime(2020, 1, 1, tzinfo=timezone.utc)
        value = start + timedelta(seconds=int(rng.integers(0, 8 * 365 * 86_400)))
        return value
    if normalized_type == "objectid":
        hex_value = hashlib.sha256(f"{seed}:{path}:{index}".encode()).hexdigest()[:24]
        try:
            from bson import ObjectId

            return ObjectId(hex_value)
        except ImportError:
            return hex_value
    if normalized_type in {"binData".lower(), "binary"}:
        return bytes(rng.integers(0, 256, size=16, dtype=np.uint8))
    if normalized_type == "uuid" or spec.get("format") == "uuid":
        return uuid.UUID(bytes=hashlib.sha256(f"{seed}:{path}:{index}".encode()).digest()[:16])
    if normalized_type in {"null", "none"}:
        return None
    return _generate_string(spec, fake, rng, path, index)


def _generate_string(
    spec: Mapping[str, Any],
    fake: Faker,
    rng: np.random.Generator,
    path: str,
    index: int,
) -> str:
    format_name = str(spec.get("format", "")).lower()
    lowered = path.lower()
    if format_name == "email" or "email" in lowered:
        value = fake.email()
    elif format_name in {"date", "date-time"}:
        value = fake.iso8601()
    elif any(token in lowered for token in ("name", "customer", "member")):
        value = fake.name()
    elif "phone" in lowered:
        value = fake.phone_number()
    elif "address" in lowered:
        value = fake.street_address()
    else:
        value = f"{(path or 'value').replace('.', '_')}_{index + 1}"
    minimum = int(spec.get("minLength", 0))
    maximum = int(spec.get("maxLength", max(64, minimum)))
    if len(value) < minimum:
        value += "x" * (minimum - len(value))
    if len(value) > maximum:
        value = value[:maximum]
    if "pattern" in spec:
        # Regex synthesis is deliberately not guessed in v1.
        raise MongoSchemaError(
            f"String pattern generation is not supported for {path or '$'}; use enum or a rule."
        )
    return value


def _validate_value(
    value: Any,
    spec: Mapping[str, Any],
    *,
    path: str,
    errors: list[dict[str, Any]],
    document_index: int,
) -> None:
    bson_type = spec.get("bsonType", spec.get("type", "object" if "properties" in spec else None))
    allowed = (
        {str(item).lower() for item in bson_type}
        if isinstance(bson_type, list)
        else {str(bson_type).lower()}
    )
    if value is None:
        if "null" not in allowed:
            errors.append(
                {"document": document_index, "path": path, "message": "null is not allowed"}
            )
        return
    if bson_type is not None and not _matches_bson_type(value, allowed, spec):
        errors.append(
            {
                "document": document_index,
                "path": path,
                "message": f"value does not match declared type(s): {', '.join(sorted(allowed))}",
            }
        )
        return
    if "enum" in spec and value not in spec["enum"]:
        errors.append({"document": document_index, "path": path, "message": "value is not in enum"})
    if isinstance(value, Mapping):
        required = set(spec.get("required", ()) or ())
        for name in sorted(required - set(value)):
            errors.append(
                {
                    "document": document_index,
                    "path": f"{path}.{name}",
                    "message": "required field missing",
                }
            )
        for name, child_value in value.items():
            child_spec = spec.get("properties", {}).get(name)
            if isinstance(child_spec, Mapping):
                _validate_value(
                    child_value,
                    child_spec,
                    path=f"{path}.{name}",
                    errors=errors,
                    document_index=document_index,
                )
        return
    if isinstance(value, list):
        minimum = int(spec.get("minItems", 0))
        maximum = spec.get("maxItems")
        if len(value) < minimum or (maximum is not None and len(value) > int(maximum)):
            errors.append(
                {"document": document_index, "path": path, "message": "array size out of bounds"}
            )
        item_spec = spec.get("items")
        if isinstance(item_spec, Mapping):
            for offset, child in enumerate(value):
                _validate_value(
                    child,
                    item_spec,
                    path=f"{path}[{offset}]",
                    errors=errors,
                    document_index=document_index,
                )
        return
    if isinstance(value, (int, float, Decimal)) and not isinstance(value, bool):
        numeric = float(value.to_decimal()) if hasattr(value, "to_decimal") else float(value)
        if spec.get("minimum") is not None and numeric < float(spec["minimum"]):
            errors.append({"document": document_index, "path": path, "message": "below minimum"})
        if spec.get("maximum") is not None and numeric > float(spec["maximum"]):
            errors.append({"document": document_index, "path": path, "message": "above maximum"})
    if isinstance(value, str):
        if spec.get("minLength") is not None and len(value) < int(spec["minLength"]):
            errors.append({"document": document_index, "path": path, "message": "below minLength"})
        if spec.get("maxLength") is not None and len(value) > int(spec["maxLength"]):
            errors.append({"document": document_index, "path": path, "message": "above maxLength"})


def _matches_bson_type(value: Any, allowed: set[str], spec: Mapping[str, Any]) -> bool:
    if ({"object", "document"} & allowed) and isinstance(value, Mapping):
        return True
    if "array" in allowed and isinstance(value, list):
        return True
    if ({"string", "javascript", "symbol"} & allowed) and isinstance(value, str):
        return True
    if (
        ({"int", "long", "integer"} & allowed)
        and isinstance(value, int)
        and not isinstance(value, bool)
    ):
        return True
    if (
        ({"double", "number", "decimal", "decimal128"} & allowed)
        and isinstance(value, (int, float, Decimal))
        and not isinstance(value, bool)
    ):
        return True
    if ({"decimal", "decimal128"} & allowed) and hasattr(value, "to_decimal"):
        return True
    if ({"bool", "boolean"} & allowed) and isinstance(value, bool):
        return True
    if ({"date", "timestamp"} & allowed) and isinstance(value, (date, datetime)):
        return True
    if "objectid" in allowed:
        return type(value).__name__ == "ObjectId" or (
            isinstance(value, str)
            and len(value) == 24
            and all(character in "0123456789abcdefABCDEF" for character in value)
        )
    if ({"bindata", "binary"} & allowed) and isinstance(value, (bytes, bytearray)):
        return True
    if "uuid" in allowed and isinstance(value, uuid.UUID):
        return True
    if "string" in allowed and spec.get("format") in {"date", "date-time"}:
        return isinstance(value, str)
    return False


def _apply_anomalies(
    documents: list[dict[str, Any]],
    schema: Mapping[str, Any],
    anomalies: Mapping[str, float],
    rng: np.random.Generator,
) -> None:
    null_rate = float(anomalies.get("null_rate", 0.0))
    invalid_type_rate = float(anomalies.get("invalid_type_rate", 0.0))
    duplicate_rate = float(anomalies.get("duplicate_rate", 0.0))
    properties = list((schema.get("properties") or {}).keys())
    for document in documents:
        if properties and null_rate and rng.random() < null_rate:
            document[str(rng.choice(properties))] = None
        if properties and invalid_type_rate and rng.random() < invalid_type_rate:
            document[str(rng.choice(properties))] = {"invalid": "type"}
    duplicate_count = min(len(documents), int(round(len(documents) * duplicate_rate)))
    for index in range(duplicate_count):
        documents[-(index + 1)] = dict(documents[index])


def _load_schema(value: Mapping[str, Any] | str | Path) -> Mapping[str, Any]:
    if isinstance(value, Mapping):
        return value
    path = Path(value)
    if not path.exists():
        raise FileNotFoundError(f"MongoDB schema was not found: {path}")
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, Mapping):
        raise MongoSchemaError("MongoDB schema root must be a JSON object.")
    return payload


def _normalize_schema_mapping(schema: Mapping[str, Any]) -> Mapping[str, Any]:
    schema_keywords = {
        "type",
        "bsonType",
        "properties",
        "required",
        "items",
        "enum",
        "allOf",
        "anyOf",
        "oneOf",
        "$ref",
    }
    if schema_keywords & set(schema):
        return schema
    properties: dict[str, Any] = {}
    for name, value in schema.items():
        if isinstance(value, str):
            properties[str(name)] = {"type": value}
        elif isinstance(value, Mapping):
            normalized = dict(value)
            if "dtype" in normalized and "type" not in normalized and "bsonType" not in normalized:
                normalized["type"] = normalized.pop("dtype")
            properties[str(name)] = normalized
        else:
            raise MongoSchemaError(
                f"Compact schema field {name!r} must be a type string or mapping."
            )
    return {"type": "object", "required": list(properties), "properties": properties}


def _array_bounds(value: int | tuple[int, int]) -> tuple[int, int]:
    bounds = (value, value) if isinstance(value, int) else (int(value[0]), int(value[1]))
    if bounds[0] < 0 or bounds[1] < bounds[0]:
        raise ValueError("array_size must be non-negative with maximum >= minimum.")
    return bounds


def _json_default(value: Any) -> Any:
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, bytes):
        return base64.b64encode(value).decode("ascii")
    return str(value)


def _extended_json_value(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {str(key): _extended_json_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_extended_json_value(item) for item in value]
    if isinstance(value, datetime):
        return {"$date": value.isoformat().replace("+00:00", "Z")}
    if isinstance(value, date):
        return {"$date": value.isoformat()}
    if isinstance(value, Decimal):
        return {"$numberDecimal": str(value)}
    if isinstance(value, uuid.UUID):
        return {"$uuid": str(value)}
    if isinstance(value, bytes):
        return {"$binary": {"base64": base64.b64encode(value).decode("ascii"), "subType": "00"}}
    return value
