# Cassandra generation

Great Generator parses a documented CQL `CREATE TABLE` subset and generates data
that respects Cassandra primary-key semantics.

```python
from great_generator.nosql import generate_cassandra, parse_cql_schema

cql = """
CREATE TABLE demo.device_events (
    tenant_id text,
    device_id text,
    event_time timestamp,
    event_id timeuuid,
    firmware text STATIC,
    temperature double,
    PRIMARY KEY ((tenant_id, device_id), event_time, event_id)
) WITH CLUSTERING ORDER BY (event_time DESC);
"""

schema = parse_cql_schema(cql)
df = generate_cassandra(
    schema,
    rows=100_000,
    partition_profile={
        "distribution": "skewed",
        "target_partitions": 5_000,
        "max_rows_per_partition": 100,
    },
    seed=42,
)
```

Supported parser scope includes keyspace-qualified tables, composite partition
keys, clustering columns and order, scalar types, UUID/timeuuid, timestamps,
lists, sets, maps, tuples, frozen type syntax and static columns. User-defined
types are preserved conservatively; complete UDT instance fidelity is not yet
claimed.

Partition profiles support `uniform`, `balanced`, `skewed` and `hot`. Validation
checks complete-key uniqueness, non-null key components, partition sizes and
static-column consistency.

```python
from great_generator.nosql import cql_insert_template, validate_cassandra

assert validate_cassandra(df, schema)["passed"]
statement = cql_insert_template(schema)
```

The template helper does not generate millions of literal `INSERT` statements
or connect to a cluster automatically. If you already own an authenticated
Cassandra driver session, the optional insert-only writer remains explicit:

```python
from great_generator.nosql import write_cassandra

report = write_cassandra(
    df,
    schema,
    session,
    allow_write=True,
)
```

`write_cassandra` prepares one parameterized statement and performs inserts. It
does not create, alter, truncate, update, or drop database objects. The caller
owns credentials, connectivity, retries, capacity planning, and environment
approval.
