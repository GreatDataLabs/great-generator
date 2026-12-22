"""CQL parsing and partition-aware synthetic Cassandra data generation."""

from __future__ import annotations

import re
import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from great_generator.api import generate_from_schema


class CQLSchemaError(ValueError):
    """Raised when CQL is invalid or outside the documented parser subset."""


@dataclass(frozen=True)
class CassandraTableSchema:
    """Cassandra table metadata relevant to generation and validation."""

    keyspace: str | None
    name: str
    columns: Mapping[str, str]
    partition_keys: tuple[str, ...]
    clustering_keys: tuple[str, ...] = ()
    clustering_order: Mapping[str, str] = field(default_factory=dict)
    static_columns: tuple[str, ...] = ()

    @property
    def qualified_name(self) -> str:
        return f"{self.keyspace}.{self.name}" if self.keyspace else self.name

    @property
    def primary_key(self) -> tuple[str, ...]:
        return self.partition_keys + self.clustering_keys


_CREATE_PREFIX_RE = re.compile(
    r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?(?P<name>[\w\".]+)\s*\(",
    re.IGNORECASE,
)


def parse_cql_schema(cql: str | Path) -> CassandraTableSchema:
    """Parse a documented ``CREATE TABLE`` CQL subset with explicit diagnostics."""

    text = _read_cql(cql)
    stripped_text = text.strip()
    match = _CREATE_PREFIX_RE.search(stripped_text)
    if not match:
        raise CQLSchemaError("Expected one Cassandra CREATE TABLE statement.")
    qualified = match.group("name").replace('"', "")
    if "." in qualified:
        keyspace, table_name = qualified.rsplit(".", 1)
    else:
        keyspace, table_name = None, qualified
    opening = match.end() - 1
    closing = _matching_paren(stripped_text, opening)
    body = stripped_text[opening + 1 : closing]
    trailing = stripped_text[closing + 1 :].strip().rstrip(";").strip()
    if trailing and not trailing.upper().startswith("WITH "):
        raise CQLSchemaError(f"Unsupported CQL after CREATE TABLE: {trailing!r}.")
    parts = _split_top_level(body)
    columns: dict[str, str] = {}
    static_columns: list[str] = []
    primary_clause: str | None = None
    inline_primary: str | None = None
    for part in parts:
        stripped = part.strip()
        if re.match(r"^PRIMARY\s+KEY", stripped, re.IGNORECASE):
            if primary_clause is not None:
                raise CQLSchemaError("Multiple PRIMARY KEY clauses are not supported.")
            primary_clause = stripped
            continue
        tokens = stripped.split(None, 1)
        if len(tokens) != 2:
            raise CQLSchemaError(f"Unable to parse CQL column definition: {stripped!r}.")
        name = tokens[0].replace('"', "")
        rest = tokens[1].strip()
        is_inline_primary = bool(re.search(r"\bPRIMARY\s+KEY\b", rest, re.IGNORECASE))
        is_static = bool(re.search(r"\bSTATIC\s*$", rest, re.IGNORECASE))
        dtype = re.sub(r"\bPRIMARY\s+KEY\b", "", rest, flags=re.IGNORECASE)
        dtype = re.sub(r"\bSTATIC\s*$", "", dtype, flags=re.IGNORECASE).strip()
        _validate_cql_type(dtype)
        columns[name] = dtype.lower()
        if is_static:
            static_columns.append(name)
        if is_inline_primary:
            if inline_primary:
                raise CQLSchemaError("Only one inline PRIMARY KEY column is allowed.")
            inline_primary = name
    if primary_clause:
        partition_keys, clustering_keys = _parse_primary_key(primary_clause)
    elif inline_primary:
        partition_keys, clustering_keys = (inline_primary,), ()
    else:
        raise CQLSchemaError("Cassandra CREATE TABLE requires a PRIMARY KEY.")
    missing = [column for column in partition_keys + clustering_keys if column not in columns]
    if missing:
        raise CQLSchemaError(f"PRIMARY KEY references unknown columns: {', '.join(missing)}.")
    clustering_order = _parse_clustering_order(trailing)
    unknown_order = set(clustering_order) - set(clustering_keys)
    if unknown_order:
        raise CQLSchemaError(
            "CLUSTERING ORDER BY references non-clustering columns: "
            + ", ".join(sorted(unknown_order))
        )
    return CassandraTableSchema(
        keyspace=keyspace,
        name=table_name,
        columns=columns,
        partition_keys=partition_keys,
        clustering_keys=clustering_keys,
        clustering_order=clustering_order,
        static_columns=tuple(static_columns),
    )


def generate_cassandra(
    schema: CassandraTableSchema | str | Path | None = None,
    rows: int = 100,
    partition_profile: Mapping[str, Any] | None = None,
    seed: int | None = None,
    *,
    cql_file: str | Path | None = None,
    required_values: Mapping[str, list[Any] | tuple[Any, ...]] | None = None,
) -> pd.DataFrame:
    """Generate Cassandra-compatible rows with partition and clustering semantics."""

    if schema is not None and cql_file is not None:
        raise ValueError("Pass either schema or cql_file, not both.")
    source = schema if schema is not None else cql_file
    if source is None:
        raise ValueError("schema or cql_file is required.")
    table = source if isinstance(source, CassandraTableSchema) else parse_cql_schema(source)
    count = int(rows)
    if count < 0:
        raise ValueError("rows must be zero or greater.")
    profile = dict(partition_profile or {})
    target_partitions = int(profile.get("target_partitions", min(max(count, 1), 100)))
    target_partitions = min(max(target_partitions, 1), max(count, 1))
    max_rows = profile.get("max_rows_per_partition")
    if max_rows is not None and count > target_partitions * int(max_rows):
        raise ValueError(
            "Requested rows exceed target_partitions * max_rows_per_partition. "
            "Increase the partition count or maximum rows."
        )
    rng = np.random.default_rng(0 if seed is None else int(seed))
    mapped_schema = {name: _pandas_dtype(dtype) for name, dtype in table.columns.items()}
    frame = generate_from_schema(
        mapped_schema,
        rows=count,
        seed=seed,
        table_name=table.name,
    )
    if not isinstance(frame, pd.DataFrame):  # pragma: no cover
        raise TypeError("Cassandra generation requires Pandas output.")
    for column, dtype in table.columns.items():
        if dtype in {"uuid", "timeuuid"}:
            frame[column] = frame[column].astype(object)
        elif _collection_kind(dtype) is not None:
            frame[column] = pd.Series(
                [_collection_value(dtype, index, seed) for index in range(count)],
                dtype=object,
            )
    partition_indexes = _partition_indexes(count, target_partitions, profile, rng)
    required = required_values or {}
    for key_index, key in enumerate(table.partition_keys):
        if key in required and required[key]:
            values = list(required[key])
            frame[key] = [values[index % len(values)] for index in partition_indexes]
        else:
            frame[key] = [
                _key_value(table.columns[key], partition, key_index, seed)
                for partition in partition_indexes
            ]
    grouped_sequence: dict[tuple[Any, ...], int] = {}
    # Pandas generation uses timezone-naive timestamps; keep the Cassandra
    # clustering values compatible while documenting them as UTC in exports.
    base_time = datetime(2024, 1, 1)
    for row_index in range(count):
        partition_tuple = tuple(frame.at[row_index, key] for key in table.partition_keys)
        sequence = grouped_sequence.get(partition_tuple, 0)
        grouped_sequence[partition_tuple] = sequence + 1
        for cluster_index, key in enumerate(table.clustering_keys):
            dtype = table.columns[key]
            if dtype == "timeuuid":
                frame.at[row_index, key] = _deterministic_uuid(
                    seed, f"{partition_tuple}:{key}:{sequence}", version=1
                )
            elif dtype in {"timestamp", "date"}:
                value = base_time + timedelta(seconds=sequence)
                frame.at[row_index, key] = value.date() if dtype == "date" else value
            else:
                frame.at[row_index, key] = _key_value(
                    dtype,
                    sequence,
                    cluster_index + len(table.partition_keys),
                    seed,
                )
    for key, values in required.items():
        if key in frame and values:
            sequence = list(values)
            for index, value in enumerate(sequence[: len(frame)]):
                frame.at[index, key] = value
    for static_column in table.static_columns:
        grouped = frame.groupby(list(table.partition_keys), dropna=False, sort=False).groups
        for _, indexes in grouped.items():
            if len(indexes):
                first = frame.at[indexes[0], static_column]
                frame.loc[indexes, static_column] = first
    order_columns = list(table.partition_keys) + list(table.clustering_keys)
    if order_columns:
        ascending = [True] * len(table.partition_keys) + [
            table.clustering_order.get(column, "ASC").upper() != "DESC"
            for column in table.clustering_keys
        ]
        frame = frame.sort_values(order_columns, ascending=ascending, kind="stable").reset_index(
            drop=True
        )
    report = validate_cassandra(frame, table, partition_profile=profile)
    if not report["passed"]:
        raise ValueError(
            "Generated Cassandra data failed validation: " + "; ".join(report["errors"])
        )
    return frame


def validate_cassandra(
    data: pd.DataFrame,
    schema: CassandraTableSchema | str | Path,
    *,
    partition_profile: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Validate primary-key, partition, clustering, and static-column invariants."""

    table = schema if isinstance(schema, CassandraTableSchema) else parse_cql_schema(schema)
    errors: list[str] = []
    missing = set(table.columns) - set(data.columns)
    if missing:
        errors.append("Missing columns: " + ", ".join(sorted(missing)))
        return {"passed": False, "errors": errors, "synthetic": True}
    if data[list(table.primary_key)].isna().any().any():
        errors.append("Primary-key components cannot be null.")
    if data.duplicated(list(table.primary_key)).any():
        errors.append("Complete Cassandra primary keys must be unique.")
    groups = data.groupby(list(table.partition_keys), dropna=False, sort=False)
    partition_sizes = groups.size()
    profile = partition_profile or {}
    maximum = profile.get("max_rows_per_partition")
    if maximum is not None and len(partition_sizes) and int(partition_sizes.max()) > int(maximum):
        errors.append("A partition exceeds max_rows_per_partition.")
    for column in table.static_columns:
        distinct_per_partition = groups[column].apply(
            lambda values: values.map(repr).nunique(dropna=False)
        )
        if distinct_per_partition.gt(1).any():
            errors.append(f"Static column {column!r} varies within a partition.")
    if table.clustering_keys:
        ascending = [
            table.clustering_order.get(column, "ASC").upper() != "DESC"
            for column in table.clustering_keys
        ]
        for _, group in groups:
            expected = group.sort_values(
                list(table.clustering_keys),
                ascending=ascending,
                kind="stable",
            ).index.tolist()
            if group.index.tolist() != expected:
                errors.append("Clustering columns are not ordered within a partition.")
                break
    for column, dtype in table.columns.items():
        kind = _collection_kind(dtype)
        if kind is None:
            continue
        expected_type = {"list": list, "set": set, "map": dict, "tuple": tuple}[kind]
        if (
            not data[column]
            .dropna()
            .map(lambda value, value_type=expected_type: isinstance(value, value_type))
            .all()
        ):
            errors.append(f"Collection column {column!r} does not contain CQL {kind} values.")
    return {
        "passed": not errors,
        "errors": errors,
        "row_count": int(len(data)),
        "partition_count": int(len(partition_sizes)),
        "partition_size_min": int(partition_sizes.min()) if len(partition_sizes) else 0,
        "partition_size_max": int(partition_sizes.max()) if len(partition_sizes) else 0,
        "partition_size_mean": float(partition_sizes.mean()) if len(partition_sizes) else 0.0,
        "primary_key": list(table.primary_key),
        "synthetic": True,
    }


def cql_insert_template(schema: CassandraTableSchema | str | Path) -> str:
    """Return a safe parameterized INSERT template, never literal row statements."""

    table = schema if isinstance(schema, CassandraTableSchema) else parse_cql_schema(schema)
    columns = list(table.columns)
    placeholders = ", ".join("?" for _ in columns)
    return f"INSERT INTO {table.qualified_name} ({', '.join(columns)}) " f"VALUES ({placeholders})"


def write_cassandra(
    data: pd.DataFrame,
    schema: CassandraTableSchema | str | Path,
    session: Any,
    *,
    allow_write: bool = False,
    stop_on_error: bool = True,
) -> dict[str, Any]:
    """Insert generated rows through an explicitly supplied Cassandra session.

    The helper prepares one parameterized statement and performs inserts only.
    It never creates, truncates, alters, or drops database objects. The caller
    owns authentication, connectivity, and retry policy.
    """

    if not allow_write:
        raise PermissionError("Cassandra writes require explicit allow_write=True.")
    if not hasattr(session, "prepare") or not hasattr(session, "execute"):
        raise TypeError("session must provide Cassandra prepare and execute methods.")
    table = schema if isinstance(schema, CassandraTableSchema) else parse_cql_schema(schema)
    missing = set(table.columns) - set(data.columns)
    if missing:
        raise ValueError("Data is missing Cassandra columns: " + ", ".join(sorted(missing)))
    statement = session.prepare(cql_insert_template(table))
    columns = list(table.columns)
    inserted = 0
    failures: list[dict[str, Any]] = []
    for row_index, row in enumerate(data[columns].itertuples(index=False, name=None)):
        try:
            session.execute(statement, tuple(_native_value(value) for value in row))
            inserted += 1
        except Exception as exc:  # optional driver exception hierarchy
            failures.append({"row": row_index, "error": type(exc).__name__, "message": str(exc)})
            if stop_on_error:
                break
    return {
        "status": "completed" if not failures else "partial",
        "requested": int(len(data)),
        "inserted": inserted,
        "failures": failures,
        "destructive_operations": False,
    }


def _parse_primary_key(clause: str) -> tuple[tuple[str, ...], tuple[str, ...]]:
    match = re.search(r"PRIMARY\s+KEY\s*\((.*)\)\s*$", clause, re.IGNORECASE | re.DOTALL)
    if not match:
        raise CQLSchemaError(f"Unable to parse PRIMARY KEY clause: {clause!r}.")
    content = match.group(1).strip()
    if content.startswith("("):
        closing = _matching_paren(content, 0)
        partition_text = content[1:closing]
        remainder = content[closing + 1 :].lstrip(" ,")
        partition_keys = tuple(_identifier(item) for item in _split_top_level(partition_text))
        clustering_keys = (
            tuple(_identifier(item) for item in _split_top_level(remainder)) if remainder else ()
        )
    else:
        values = tuple(_identifier(item) for item in _split_top_level(content))
        partition_keys, clustering_keys = values[:1], values[1:]
    if not partition_keys:
        raise CQLSchemaError("PRIMARY KEY must contain a partition key.")
    return partition_keys, clustering_keys


def _parse_clustering_order(text: str) -> dict[str, str]:
    match = re.search(r"CLUSTERING\s+ORDER\s+BY\s*\(([^)]*)\)", text, re.IGNORECASE)
    if not match:
        return {}
    result: dict[str, str] = {}
    for item in _split_top_level(match.group(1)):
        tokens = item.strip().split()
        if len(tokens) != 2 or tokens[1].upper() not in {"ASC", "DESC"}:
            raise CQLSchemaError(f"Invalid CLUSTERING ORDER BY item: {item!r}.")
        result[_identifier(tokens[0])] = tokens[1].upper()
    return result


def _validate_cql_type(dtype: str) -> None:
    base = dtype.strip().lower()
    supported_scalars = {
        "ascii",
        "bigint",
        "blob",
        "boolean",
        "date",
        "decimal",
        "double",
        "float",
        "inet",
        "int",
        "smallint",
        "text",
        "time",
        "timestamp",
        "timeuuid",
        "tinyint",
        "uuid",
        "varchar",
        "varint",
    }
    if base in supported_scalars:
        return
    if re.match(r"^(?:frozen<)?(?:list|set|map|tuple)<.+>>?$", base):
        return
    # Keyspace-qualified UDTs are preserved and generated as strings in v1.
    if re.match(r"^[a-zA-Z_][\w.]*(?:<.*>)?$", base):
        return
    raise CQLSchemaError(f"Unsupported or malformed CQL type: {dtype!r}.")


def _pandas_dtype(dtype: str) -> str:
    normalized = dtype.lower()
    if normalized in {"int", "smallint", "tinyint", "bigint", "varint"}:
        return "int"
    if normalized in {"decimal", "double", "float"}:
        return "double"
    if normalized == "boolean":
        return "boolean"
    if normalized == "date":
        return "date"
    if normalized == "timestamp":
        return "timestamp"
    return "string"


def _partition_indexes(
    rows: int,
    partitions: int,
    profile: Mapping[str, Any],
    rng: np.random.Generator,
) -> np.ndarray:
    if rows == 0:
        return np.array([], dtype=int)
    distribution = str(profile.get("distribution", "uniform")).lower()
    if distribution in {"uniform", "balanced"}:
        result = np.arange(rows) % partitions
        rng.shuffle(result)
        return result
    if distribution in {"skewed", "pareto", "hot"}:
        hot_fraction = float(profile.get("hot_partition_fraction", 0.05))
        hot_share = float(profile.get("hot_row_share", 0.50 if distribution == "hot" else 0.35))
        hot_count = min(partitions, max(1, int(round(partitions * hot_fraction))))
        weights = np.full(partitions, (1.0 - hot_share) / max(partitions - hot_count, 1))
        weights[:hot_count] = hot_share / hot_count
        weights /= weights.sum()
        return rng.choice(partitions, size=rows, p=weights)
    raise ValueError("partition_profile.distribution must be uniform, balanced, skewed, or hot.")


def _key_value(dtype: str, value: int, component: int, seed: int | None) -> Any:
    normalized = dtype.lower()
    if normalized in {"int", "smallint", "tinyint", "bigint", "varint"}:
        return value + component * 10_000_000
    if normalized in {"uuid", "timeuuid"}:
        return _deterministic_uuid(
            seed, f"{component}:{value}", version=1 if normalized == "timeuuid" else 4
        )
    return f"p{component}_{value:08d}"


def _collection_kind(dtype: str) -> str | None:
    normalized = dtype.strip().lower()
    while normalized.startswith("frozen<") and normalized.endswith(">"):
        normalized = normalized[7:-1].strip()
    for kind in ("list", "set", "map", "tuple"):
        if normalized.startswith(f"{kind}<") and normalized.endswith(">"):
            return kind
    return None


def _collection_value(dtype: str, row_index: int, seed: int | None) -> Any:
    normalized = dtype.strip().lower()
    while normalized.startswith("frozen<") and normalized.endswith(">"):
        normalized = normalized[7:-1].strip()
    kind = _collection_kind(normalized)
    if kind is None:
        return f"value_{row_index + 1}"
    arguments = _split_top_level(normalized[normalized.index("<") + 1 : -1])
    if kind == "list":
        inner = arguments[0]
        return [_cql_scalar(inner, row_index * 3 + offset, seed) for offset in range(2)]
    if kind == "set":
        inner = arguments[0]
        return {_cql_scalar(inner, row_index * 3 + offset, seed) for offset in range(2)}
    if kind == "map":
        if len(arguments) != 2:
            raise CQLSchemaError(f"CQL map requires key and value types: {dtype!r}.")
        return {
            _cql_scalar(arguments[0], row_index * 3 + offset, seed): _cql_scalar(
                arguments[1], row_index * 3 + offset + 100_000, seed
            )
            for offset in range(2)
        }
    return tuple(
        _cql_scalar(inner, row_index * max(len(arguments), 1) + offset, seed)
        for offset, inner in enumerate(arguments)
    )


def _cql_scalar(dtype: str, value: int, seed: int | None) -> Any:
    normalized = dtype.strip().lower()
    if _collection_kind(normalized) is not None:
        return _collection_value(normalized, value, seed)
    if normalized in {"int", "smallint", "tinyint", "bigint", "varint"}:
        return value
    if normalized in {"decimal", "double", "float"}:
        return round(value / 10.0, 2)
    if normalized == "boolean":
        return value % 2 == 0
    if normalized in {"uuid", "timeuuid"}:
        return _deterministic_uuid(seed, f"collection:{dtype}:{value}", version=4)
    if normalized == "date":
        return (datetime(2024, 1, 1) + timedelta(days=value % 365)).date()
    if normalized == "timestamp":
        return datetime(2024, 1, 1) + timedelta(seconds=value)
    return f"value_{value + 1}"


def _deterministic_uuid(seed: int | None, material: str, *, version: int) -> uuid.UUID:
    namespace = uuid.UUID("6e608b6f-9ae7-4cb7-9c0f-ff7624b70af6")
    value = uuid.uuid5(namespace, f"{seed}:{material}")
    if version == 1:
        raw = bytearray(value.bytes)
        raw[6] = (raw[6] & 0x0F) | 0x10
        raw[8] = (raw[8] & 0x3F) | 0x80
        return uuid.UUID(bytes=bytes(raw))
    return value


def _split_top_level(text: str) -> list[str]:
    result: list[str] = []
    depth = 0
    start = 0
    for index, char in enumerate(text):
        if char in "(<":
            depth += 1
        elif char in ")>":
            depth -= 1
            if depth < 0:
                raise CQLSchemaError("Unbalanced delimiters in CQL.")
        elif char == "," and depth == 0:
            result.append(text[start:index].strip())
            start = index + 1
    if depth != 0:
        raise CQLSchemaError("Unbalanced delimiters in CQL.")
    tail = text[start:].strip()
    if tail:
        result.append(tail)
    return result


def _matching_paren(text: str, start: int) -> int:
    depth = 0
    for index in range(start, len(text)):
        if text[index] == "(":
            depth += 1
        elif text[index] == ")":
            depth -= 1
            if depth == 0:
                return index
    raise CQLSchemaError("Unbalanced PRIMARY KEY parentheses.")


def _identifier(value: str) -> str:
    return value.strip().replace('"', "")


def _read_cql(value: str | Path) -> str:
    if isinstance(value, Path):
        return value.read_text(encoding="utf-8")
    text = str(value)
    candidate = Path(text)
    if "\n" not in text and len(text) < 240:
        try:
            if candidate.exists():
                return candidate.read_text(encoding="utf-8")
        except OSError:
            pass
    return text


def _native_value(value: Any) -> Any:
    missing = pd.isna(value)
    if isinstance(missing, (bool, np.bool_)) and missing:
        return None
    return value.item() if hasattr(value, "item") else value
