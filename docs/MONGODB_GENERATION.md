# MongoDB document generation

Install the optional writer dependency only when a live sandbox write is needed:

```bash
pip install "great-generator[mongodb]"
```

Local document generation itself uses the base package.

```python
from great_generator.nosql import generate_mongodb, validate_mongodb_documents

schema = {
    "$jsonSchema": {
        "bsonType": "object",
        "required": ["_id", "customer", "items"],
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
            "items": {
                "bsonType": "array",
                "minItems": 1,
                "maxItems": 5,
                "items": {
                    "bsonType": "object",
                    "properties": {
                        "sku": {"bsonType": "string"},
                        "quantity": {"bsonType": "int", "minimum": 1, "maximum": 10},
                    },
                },
            },
        },
    }
}

documents = generate_mongodb(schema, documents=1_000, seed=42)
assert validate_mongodb_documents(documents, schema)["passed"]
```

Supported scope includes nested objects and arrays, required/nullable properties,
enums, bounds, ObjectId, Decimal128-compatible values, dates, timestamps, UUID and
binary values. Regex synthesis, recursive schemas and arbitrary MongoDB expressions
produce explicit errors rather than guessed data.

## Explicit references

```python
orders = generate_mongodb(
    schema,
    documents=100,
    reference_values={"customer.customer_id": ["C001", "C002"]},
    seed=42,
)
```

## Export and safe writes

```python
from great_generator.nosql import export_mongodb, write_mongodb

export_mongodb(documents, "outputs/orders.jsonl")
export_mongodb(documents, "outputs/orders.ejson", format="extended-json")

# collection is an explicitly authenticated PyMongo collection.
report = write_mongodb(documents, collection, allow_write=True)
```

The writer is insert-only, bounded by batches and opt-in. It never drops,
replaces, updates or deletes collections.
