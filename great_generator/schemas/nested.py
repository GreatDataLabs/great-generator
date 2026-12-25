"""Flatten nested relational specifications into flat tables and relationships."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from great_generator.schemas.models import ColumnSpec
from great_generator.schemas.relational import _parse_table_spec
from great_generator.schemas.semantic import dtype_kind

_INTEGER_TYPE_FAMILIES = {
    "tinyint": "int",
    "smallint": "int",
    "int": "int",
    "integer": "int",
    "bigint": "long",
    "long": "long",
}


def _integer_type_family(dtype: str) -> str | None:
    """Return a supported integer family for an exact normalized SQL type alias."""
    return _INTEGER_TYPE_FAMILIES.get(str(dtype).strip().lower())


def flatten_nested_spec(nested_spec: Mapping[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """Flatten a hierarchical specification into table specs and FK relationships.

    A child table may set ``fk`` to choose its foreign-key column. The default FK
    name is ``{parent_table}_id``. Parent primary keys are resolved from their
    schema, including non-conventional names. Nested generation currently supports
    integer primary keys only; other key types are rejected before generation.
    """
    if not isinstance(nested_spec, Mapping):
        raise ValueError("nested_spec must be a mapping of table names to table specifications.")

    tables: dict[str, Any] = {}
    relationships: list[str] = []

    def walk(node: Mapping[str, Any], parent: tuple[str, ColumnSpec] | None = None) -> None:
        if not isinstance(node, Mapping):
            raise ValueError("'children' must be a mapping of table names to table specifications.")

        for table_name, spec in node.items():
            if not isinstance(spec, Mapping):
                raise ValueError(f"Table specification for '{table_name}' must be a mapping.")
            if not isinstance(table_name, str) or not table_name.strip():
                raise ValueError("Table names must be non-empty strings.")
            table_name = table_name.strip()
            if table_name in tables:
                raise ValueError(f"Duplicate table name '{table_name}' in nested specification.")
            if "schema" not in spec and "columns" not in spec:
                raise ValueError(f"Table '{table_name}' is missing the required 'schema' key.")

            table_spec = dict(spec)
            children = table_spec.pop("children", {})
            table_spec.pop("fk", None)

            # Parse metadata without validating references against an incomplete table map.
            # generate_relational validates the references after all tables are flattened.
            parsed_table, _, _ = _parse_table_spec(table_name, table_spec)
            primary_column = next(
                (
                    column
                    for column in parsed_table.columns
                    if column.name == parsed_table.primary_key
                ),
                None,
            )
            if primary_column is not None and _integer_type_family(primary_column.dtype) is None:
                raise ValueError(
                    "Nested generation currently supports integer primary keys only; "
                    f"table '{table_name}' declares primary key '{primary_column.name}' "
                    f"with unsupported type '{primary_column.dtype}'. Use an integer type "
                    "such as int, integer, smallint, or bigint."
                )

            if parent is not None:
                parent_name, parent_column = parent
                parent_pk = parent_column.name
                fk_col = spec.get("fk", f"{parent_name}_id")
                if not isinstance(fk_col, str) or not fk_col.strip():
                    raise ValueError(
                        f"The 'fk' value for table '{table_name}' must be a non-empty string."
                    )
                fk_col = fk_col.strip()

                if primary_column is not None and (
                    fk_col == primary_column.name
                    or any(
                        foreign_key.column == primary_column.name
                        for foreign_key in parsed_table.foreign_keys
                    )
                ):
                    raise ValueError(
                        f"Nested relationship '{table_name}.{fk_col} -> "
                        f"{parent_name}.{parent_pk}' uses the child primary key as a "
                        "foreign key. Shared child PK/FK columns are not supported by "
                        "the current Pandas and Spark relational generators; use a "
                        "separate integer primary key and foreign-key column."
                    )

                child_column_names = {column.name for column in parsed_table.columns}
                if fk_col not in child_column_names:
                    schema = table_spec.get("schema", table_spec.get("columns"))
                    if not isinstance(schema, str):
                        raise ValueError(
                            f"Cannot automatically add foreign key '{fk_col}' to non-string schema "
                            f"for table '{table_name}'. Declare the FK column in the schema."
                        )
                    fk_dtype = _foreign_key_dtype(parent_column)
                    if schema.strip().lower().startswith("struct<") and schema.strip().endswith(
                        ">"
                    ):
                        table_spec["schema"] = f"{schema.strip()[:-1]}, {fk_col} {fk_dtype}>"
                    else:
                        table_spec["schema"] = f"{schema}, {fk_col} {fk_dtype}"
                else:
                    child_column = next(
                        column for column in parsed_table.columns if column.name == fk_col
                    )
                    child_type = _integer_type_family(child_column.dtype)
                    parent_type = _integer_type_family(parent_column.dtype)
                    if child_type is None or child_type != parent_type:
                        raise ValueError(
                            f"Foreign key column '{table_name}.{fk_col}' has incompatible "
                            f"integer key type '{child_column.dtype}', but parent key "
                            f"'{parent_name}.{parent_pk}' has type '{parent_column.dtype}'. "
                            "Use matching supported integer aliases."
                        )

                expected_target = (parent_name, parent_pk)
                declared_references = [
                    foreign_key
                    for foreign_key in parsed_table.foreign_keys
                    if foreign_key.column == fk_col
                ]
                for foreign_key in declared_references:
                    declared_target = (foreign_key.parent_table, foreign_key.parent_column)
                    if declared_target != expected_target:
                        raise ValueError(
                            f"Foreign key column '{table_name}.{fk_col}' declares target "
                            f"'{foreign_key.parent_table}.{foreign_key.parent_column}', but "
                            f"the nested parent expects '{parent_name}.{parent_pk}'."
                        )

                # An agreeing inline REFERENCES clause already carries the
                # relationship. Only infer metadata when the column has no target.
                if not declared_references:
                    relationships.append(f"{table_name}.{fk_col} -> {parent_name}.{parent_pk}")

            tables[table_name] = table_spec
            if not isinstance(children, Mapping):
                raise ValueError(
                    "'children' must be a mapping of table names to table specifications."
                )
            if children:
                if primary_column is None:
                    raise ValueError(f"Parent table '{table_name}' must define a primary key.")
                walk(children, (table_name, primary_column))

    walk(nested_spec)
    return tables, relationships


def _foreign_key_dtype(column: ColumnSpec) -> str:
    """Preserve the declared type and parameters from the parent key."""
    dtype = column.dtype
    if "(" not in dtype:
        if dtype_kind(dtype) == "decimal" and column.precision is not None:
            scale = column.scale if column.scale is not None else 0
            return f"{dtype}({column.precision},{scale})"
        if (
            dtype.lower().strip() in {"varchar", "char", "nvarchar", "nchar"}
            and column.max_length is not None
        ):
            return f"{dtype}({column.max_length})"
    return dtype
