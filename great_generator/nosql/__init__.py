"""Optional NoSQL-oriented generation adapters."""

from .cassandra import (
    CassandraTableSchema,
    cql_insert_template,
    generate_cassandra,
    parse_cql_schema,
    validate_cassandra,
    write_cassandra,
)
from .mongodb import (
    export_mongodb,
    generate_mongodb,
    validate_mongodb_documents,
    write_mongodb,
)

__all__ = [
    "CassandraTableSchema",
    "cql_insert_template",
    "export_mongodb",
    "generate_cassandra",
    "generate_mongodb",
    "parse_cql_schema",
    "validate_cassandra",
    "validate_mongodb_documents",
    "write_mongodb",
    "write_cassandra",
]
