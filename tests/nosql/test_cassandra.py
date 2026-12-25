from __future__ import annotations

from great_generator.nosql import (
    cql_insert_template,
    generate_cassandra,
    parse_cql_schema,
    validate_cassandra,
    write_cassandra,
)

CQL = """
CREATE TABLE demo.device_events (
    tenant_id text,
    device_id text,
    event_time timestamp,
    event_id timeuuid,
    firmware text STATIC,
    temperature double,
    tags set<text>,
    PRIMARY KEY ((tenant_id, device_id), event_time, event_id)
) WITH CLUSTERING ORDER BY (event_time DESC);
"""


def test_parse_cql_composite_partition_and_clustering_keys():
    schema = parse_cql_schema(CQL)

    assert schema.qualified_name == "demo.device_events"
    assert schema.partition_keys == ("tenant_id", "device_id")
    assert schema.clustering_keys == ("event_time", "event_id")
    assert schema.clustering_order == {"event_time": "DESC"}
    assert schema.static_columns == ("firmware",)


def test_generate_cassandra_respects_primary_key_and_static_columns():
    schema = parse_cql_schema(CQL)
    left = generate_cassandra(
        schema,
        rows=200,
        partition_profile={"distribution": "uniform", "target_partitions": 20},
        seed=42,
    )
    right = generate_cassandra(
        schema,
        rows=200,
        partition_profile={"distribution": "uniform", "target_partitions": 20},
        seed=42,
    )

    assert left.equals(right)
    report = validate_cassandra(left, schema)
    assert report["passed"] is True
    assert report["partition_count"] == 20
    assert left.duplicated(list(schema.primary_key)).sum() == 0
    assert left.groupby(list(schema.partition_keys))["firmware"].nunique(dropna=False).max() == 1
    assert left["tags"].map(lambda value: isinstance(value, set)).all()
    assert left["tags"].map(len).min() == 2


def test_generate_cassandra_hot_partition_profile_and_parameterized_insert():
    schema = parse_cql_schema(CQL)
    data = generate_cassandra(
        schema,
        rows=500,
        partition_profile={
            "distribution": "hot",
            "target_partitions": 50,
            "hot_partition_fraction": 0.1,
            "hot_row_share": 0.6,
        },
        seed=9,
    )
    sizes = data.groupby(list(schema.partition_keys)).size()

    assert sizes.max() > sizes.median()
    template = cql_insert_template(schema)
    assert template.startswith("INSERT INTO demo.device_events")
    assert template.count("?") == len(schema.columns)
    assert "VALUES" in template


def test_write_cassandra_is_explicit_parameterized_and_insert_only():
    schema = parse_cql_schema(CQL)
    data = generate_cassandra(schema, rows=3, seed=12)

    class FakeSession:
        def __init__(self):
            self.prepared = None
            self.rows = []

        def prepare(self, statement):
            self.prepared = statement
            return "prepared-statement"

        def execute(self, statement, values):
            assert statement == "prepared-statement"
            self.rows.append(values)

    session = FakeSession()
    report = write_cassandra(data, schema, session, allow_write=True)

    assert report["status"] == "completed"
    assert report["inserted"] == 3
    assert report["destructive_operations"] is False
    assert session.prepared == cql_insert_template(schema)
    assert len(session.rows) == 3


def test_write_cassandra_requires_explicit_opt_in():
    schema = parse_cql_schema(CQL)
    data = generate_cassandra(schema, rows=1, seed=1)

    class FakeSession:
        def prepare(self, statement):
            return statement

        def execute(self, statement, values):  # pragma: no cover - must not run
            raise AssertionError("write should not execute")

    import pytest

    with pytest.raises(PermissionError, match="allow_write=True"):
        write_cassandra(data, schema, FakeSession())


def test_generate_cassandra_accepts_cql_file_keyword(tmp_path):
    path = tmp_path / "events.cql"
    path.write_text(CQL, encoding="utf-8")

    data = generate_cassandra(cql_file=path, rows=4, seed=22)

    assert len(data) == 4
