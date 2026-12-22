from __future__ import annotations

import json

import pytest

from great_generator.nosql import (
    export_mongodb,
    generate_mongodb,
    validate_mongodb_documents,
    write_mongodb,
)

SCHEMA = {
    "$jsonSchema": {
        "bsonType": "object",
        "required": ["_id", "customer", "status", "items"],
        "properties": {
            "_id": {"bsonType": "objectId"},
            "customer": {
                "bsonType": "object",
                "required": ["customer_id", "email"],
                "properties": {
                    "customer_id": {"bsonType": "string"},
                    "email": {"bsonType": "string", "format": "email"},
                },
            },
            "status": {"bsonType": "string", "enum": ["NEW", "SHIPPED"]},
            "items": {
                "bsonType": "array",
                "minItems": 1,
                "maxItems": 3,
                "items": {
                    "bsonType": "object",
                    "required": ["sku", "quantity"],
                    "properties": {
                        "sku": {"bsonType": "string"},
                        "quantity": {"bsonType": "int", "minimum": 1, "maximum": 5},
                    },
                },
            },
        },
    }
}


def test_generate_mongodb_nested_bson_documents_is_deterministic():
    left = generate_mongodb(SCHEMA, documents=20, seed=42)
    right = generate_mongodb(SCHEMA, documents=20, seed=42)

    assert left == right
    assert len({str(document["_id"]) for document in left}) == 20
    assert all(1 <= len(document["items"]) <= 3 for document in left)
    assert {document["status"] for document in left} <= {"NEW", "SHIPPED"}
    assert validate_mongodb_documents(left, SCHEMA)["passed"] is True


def test_generate_mongodb_explicit_reference_values():
    documents = generate_mongodb(
        SCHEMA,
        documents=6,
        seed=7,
        reference_values={"customer.customer_id": ["C1", "C2"]},
    )

    assert [item["customer"]["customer_id"] for item in documents] == [
        "C1",
        "C2",
        "C1",
        "C2",
        "C1",
        "C2",
    ]


def test_export_mongodb_jsonl_and_write_is_opt_in(tmp_path):
    documents = generate_mongodb(SCHEMA, documents=3, seed=1)
    output = export_mongodb(documents, tmp_path / "orders.jsonl")

    assert len(output.read_text(encoding="utf-8").splitlines()) == 3

    class Collection:
        def insert_many(self, batch, ordered=False):
            return type("Result", (), {"inserted_ids": list(range(len(batch)))})()

    with pytest.raises(PermissionError, match="allow_write=True"):
        write_mongodb(documents, Collection())
    report = write_mongodb(documents, Collection(), allow_write=True, batch_size=2)
    assert report["inserted"] == 3
    assert report["destructive_operations"] is False


def test_export_mongodb_extended_json_without_network(tmp_path):
    documents = generate_mongodb(SCHEMA, documents=1, seed=4)
    output = export_mongodb(
        documents,
        tmp_path / "orders.ejson",
        format="extended-json",
    )

    payload = json.loads(output.read_text(encoding="utf-8"))
    assert payload["customer"]["email"]


def test_validate_mongodb_detects_bson_type_and_identity_violations():
    documents = generate_mongodb(SCHEMA, documents=2, seed=8)
    documents[1]["_id"] = documents[0]["_id"]
    documents[0]["items"][0]["quantity"] = "not-an-integer"

    report = validate_mongodb_documents(documents, SCHEMA)

    assert report["passed"] is False
    assert any("declared type" in error["message"] for error in report["errors"])
    assert any("duplicate _id" in error["message"] for error in report["errors"])


def test_generate_mongodb_accepts_compact_great_generator_mapping():
    schema = {
        "customer_id": "string",
        "email": {"dtype": "string", "format": "email"},
        "balance": {"type": "number", "minimum": 0, "maximum": 100},
    }

    documents = generate_mongodb(schema, documents=5, seed=17)

    assert len(documents) == 5
    assert all(set(document) == set(schema) for document in documents)
    assert validate_mongodb_documents(documents, schema)["passed"] is True
