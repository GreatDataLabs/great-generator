# API Reference

## `generate_from_schema(...)`

The primary API for generating a DataFrame from a schema you already have.

```python
generate_from_schema(
    schema,
    rows=100,
    seed=None,
    engine="auto",
    spark=None,
    table_name="sample",
    realism="realistic",
    domain=None,
    custom_rules=None,
    plan=None,
    realistic=None,
    validate=False,
    return_report=False,
    required_values=None,
    partition_by=None,
    target_selectivity=None,
    query_profile=None,
)
```

Supported inputs are plain mappings, Pandas dtype mappings, Pandas DataFrames, compact DDL strings, parsed SQL DDL `ContractSchema` objects, PySpark `StructType`, PySpark DataFrames, `TableSchema`, and `DomainSchema`.

See [SCHEMA_INPUTS.md](SCHEMA_INPUTS.md) and [CONTRACTS_AND_DDL.md](CONTRACTS_AND_DDL.md) for the exact support matrix and limitations.

## Schema-source ingestion APIs

These APIs normalize external schema documentation into the existing `generate_from_schema` path.

### `generate_from_json_schema(...)`

```python
from great_generator import generate_from_json_schema

df = generate_from_json_schema(json_schema, rows=1000)
```

Supports the documented v1 JSON Schema subset: top-level object, properties, required fields, scalar types, `format: email`, `format: date`, `format: date-time`, enums, and numeric min/max bounds.

### `generate_from_dbt_schema(...)`

```python
from great_generator import generate_from_dbt_schema

df = generate_from_dbt_schema("models/schema.yml", model_name="customers", rows=1000)
```

Maps common dbt column metadata, including `data_type`, `not_null`, `unique`, and `accepted_values` tests.

### `generate_from_dbt_manifest(...)`

```python
from great_generator import generate_from_dbt_manifest

df = generate_from_dbt_manifest("target/manifest.json", model_name="customers", rows=1000)
```

Reads common dbt `manifest.json` model nodes under `nodes`.

### `load_data_dictionary(...)` and `generate_from_data_dictionary(...)`

```python
from great_generator import generate_from_data_dictionary, load_data_dictionary

schema = load_data_dictionary("data_dictionary.csv")
df = generate_from_data_dictionary("data_dictionary.csv", rows=1000)
```

Supports CSV, YAML, and JSON data dictionaries with practical fields such as `column_name`, `data_type`, `nullable`, `allowed_values`, `min`, `max`, `unique`, `primary_key`, `foreign_key`, and `pii_class` metadata.

## Unity Catalog metadata APIs

These APIs use permitted Databricks Unity Catalog metadata as a schema source. They do not read source table records during normal discovery.

### `inspect_unity_catalog_table(...)`

```python
from great_generator import inspect_unity_catalog_table

snapshot = inspect_unity_catalog_table(
    "retail.sales.fact_orders",
    include_related=True,
    related_direction="parents",
    spark=spark,
)
```

Returns a serializable `UnityCatalogSnapshot` with normalized tables, columns, constraints, relationships, warnings, and a stable metadata fingerprint.

### `generate_from_unity_catalog(...)`

```python
from great_generator import generate_from_unity_catalog

df = generate_from_unity_catalog(
    "retail.sales.dim_customer",
    rows=10_000,
    output="spark",
    spark=spark,
)
```

### `generate_relational_from_unity_catalog(...)`

```python
from great_generator import generate_relational_from_unity_catalog

tables, report = generate_relational_from_unity_catalog(
    "retail.sales.fact_orders",
    include_related=True,
    rows={"dim_customer": 1_000, "fact_orders": 20_000},
    output="spark",
    spark=spark,
    return_report=True,
)
```

Supports declared, conservative inferred, and explicit relationship strategies. The existing relational engine generates parents before children. The UC layer repairs composite FK tuples and validates PK/FK integrity.

### `generate_uc_cdc(...)`

Generates deterministic, portable insert/update/delete event rows over synthetic UC-derived state. These events are not represented as Delta Change Data Feed records.

### `generate_uc_ingestion_code(...)`

Creates a review-first Databricks notebook and companion artifacts. It rejects `execute=True`; generated writes are disabled and use `errorifexists`.

### `compare_uc_schema_snapshots(...)`

Compares saved or in-memory snapshots for table, column, type, nullability, PK, and relationship drift. It never migrates source schemas.

See [DATABRICKS_UNITY_CATALOG.md](DATABRICKS_UNITY_CATALOG.md) for permissions, supported metadata, examples, and current limitations.

## `parse_ddl(...)`

Parses one or more SQL `CREATE TABLE` statements into a canonical `ContractSchema`. This is the contract-first entry point when your source of truth is database, warehouse, lakehouse, Spark, or Databricks DDL.

```python
from great_generator import generate_from_schema, parse_ddl

ddl = """
CREATE TABLE sales.customers (
  customer_id BIGINT PRIMARY KEY,
  customer_name STRING NOT NULL,
  email VARCHAR(120) UNIQUE
);

CREATE TABLE sales.orders (
  order_id BIGINT PRIMARY KEY,
  customer_id BIGINT NOT NULL,
  amount DECIMAL(12, 2),
  FOREIGN KEY (customer_id) REFERENCES sales.customers(customer_id)
)
"""

contract = parse_ddl(ddl, dialect="databricks", strict=True)
print(contract.fingerprint())

customers = generate_from_schema(contract.tables["sales.customers"], rows=1000)
```

Signature:

```python
parse_ddl(
    ddl_text,
    dialect="ansi",
    strict=True,
    name="ddl_contract",
)
```

Supported dialect values are `"ansi"`, `"spark"`, and `"databricks"` for the documented subset. Strict mode raises `ContractParseError` for unsupported contract-affecting syntax. Permissive mode returns warnings only when the base contract can still be represented safely. Unknown type conversion and malformed keys remain errors.

## `generate_domain(...)`

Generates a built-in enterprise domain pack and returns a dictionary of DataFrames.

Important parameters:

- `domain`: built-in domain name, for example `banking`, `ecommerce`, `healthcare`, `telecom`, or `saas`
- `engine`: `"pandas"` or `"spark"`
- `scale`: `"tiny"`, `"small"`, `"medium"`, or `"large"`
- `rows`: optional per-table row-count overrides
- `realism`: `"realistic"` or `"placeholder"`
- `seed`: optional integer for reproducible output
- `anomalies`: opt-in data quality issues
- `return_labels`: optional pandas anomaly label table named `_anomaly_labels`
- `history`: optional `"scd2"` history generation for pandas domains
- `output_path` and `output_format`: optional convenience exports

```python
data = generate_domain("ecommerce", scale="small", realism="realistic", seed=42)
```

## Schema generation details

Generates a single DataFrame or domain-shaped dictionary from schema metadata. Single-table schema generation is semantic-field based: it normalizes column names, expands common abbreviations, combines column-name intent with data type, and generates realistic values where possible.

Supported inputs:

- compact DDL strings such as `"id int, name string"`
- SQL `CREATE TABLE` contracts created with `parse_ddl(...)`
- Python mappings such as `{ "customer_name": "string", "age": "int" }`
- empty pandas DataFrames with dtypes
- PySpark `StructType`
- PySpark DataFrames
- `TableSchema`
- `DomainSchema`
- one-table or multi-table `ContractSchema`

```python
df = generate_from_schema(
    {"customer_name": "string", "email_id": "string", "age": "int"},
    rows=100,
    domain="retail",
)
```


Realistic schema mode applies clean data-quality defaults:

- ages stay within realistic ranges and align with `date_of_birth` when present
- business dates are not future dates by default
- `updated_at` follows `created_at`, and `end_date` follows `start_date`
- status-aware fields use logical nulls such as no `payment_date` for pending payments
- ID fields are unique and are not confused with normal numeric columns
- `realism="realsitic"` is accepted as a typo alias with a warning

Important optional parameters:

- `domain`: optional preset such as `banking`, `retail`, `healthcare`, `insurance`, `hr`, or `education`
- `custom_rules`: per-column overrides for values, min/max ranges, semantic type, prefixes, uniqueness, and date ranges
- `plan`: optional `GenerationPlan` from `infer_generation_plan(...)`
- `realistic`: set `False` for older placeholder-style values
- `realism`: string mode, `"realistic"` or `"placeholder"`; `"clean"` maps to realistic, `"basic"` and `"simple"` map to placeholder
- `validate`: optional post-generation data quality check
- `return_report`: return `(dataframe, report)` when you want the validation report with the generated data
- `required_values`: optional query-aware values that must appear in generated columns
- `partition_by`: optional query-aware partition values or custom counts for one column
- `target_selectivity`: optional approximate ratios for specific filter values
- `query_profile`: optional reusable mapping containing query-aware options

## Advisor APIs

Advisors are optional and run before generation. They produce JSON artifacts that can be inspected, edited, saved, and reused.

```python
from great_generator import generate_from_schema, infer_generation_plan

schema = "customer_id int, customer_name string, email string"
plan = infer_generation_plan(schema, advisor="none")
df = generate_from_schema(schema, rows=1000, plan=plan)
```

### `infer_generation_plan(...)`

Creates a `GenerationPlan` for a schema.

```python
infer_generation_plan(
    schema,
    advisor="none",
    hints=None,
    cache_path=".gg_cache/",
    refresh_cache=False,
)
```

### `tag_schema(...)`

Creates `ColumnTags` for PII class, business semantic, and suggested masking.

```python
tag_schema(
    schema,
    advisor="none",
    samples=None,
    cache_path=".gg_cache/",
    refresh_cache=False,
)
```

### `review_realism(...)`

Reviews a generated sample against a `GenerationPlan`.

```python
review_realism(
    data,
    plan,
    advisor="none",
    sample_size=500,
    cache_path=".gg_cache/",
)
```

`advisor="none"` is always offline and never reads API keys.

## `generate_relational(...)`

Generates user-defined parent/child tables with valid primary-key and foreign-key relationships.

```python
data = generate_relational(
    tables={
        "customers": {"schema": "customer_id int primary key, customer_name string", "rows": 1000},
        "orders": {"schema": "order_id int primary key, customer_id int references customers.customer_id", "rows": 10000},
    },
    engine="pandas",
    realism="realistic",
)
```

Query-aware relational generation also accepts table-qualified `required_values`, a mapping-style `partition_by`, `target_selectivity`, `ensure_join_coverage`, and `query_profile`.

```python
data = generate_relational(
    tables=tables,
    required_values={
        "dim_member.region": ["SOUTH"],
        "dim_product.product_type": ["CHECKING", "SAVINGS"],
    },
    partition_by={
        "table": "fact_interaction",
        "column": "business_date",
        "values": ["2026-01-01", "2026-01-02"],
        "distribution": "balanced",
    },
    ensure_join_coverage=True,
)
```

See [QUERY_AWARE_GENERATION.md](QUERY_AWARE_GENERATION.md) for details and limitations.

## `generate_cdc(...)`

Generates CDC-style records with operation type, before/after payloads, event timestamp, ingestion timestamp, sequence number, source system, late-arrival flag, and duplicate flag.

```python
cdc = generate_cdc("banking", table="customers", rows=10000, seed=42)
```

## `export_data(...)`

Writes a dictionary of tables to CSV, JSON, Parquet, or Delta.

Returned DataFrames are always preserved, so users can also write with native pandas or Spark APIs.


## `export_dataset(...)`

Exports one generated DataFrame or a mapping of table-name DataFrames to local files or optional fsspec-backed cloud paths.

```python
from great_generator import export_dataset, generate_from_schema

df = generate_from_schema("customer_id int, email string", rows=1000)
written = export_dataset(df, "output/customers", format="parquet")
```

Supported convenience formats are `csv`, `jsonl`, and `parquet`. Existing outputs are rejected by default; pass `overwrite=True` or `mode="overwrite"` only when replacement is intentional. Cloud URLs such as `s3://`, `abfss://`, and `gs://` require `pip install "great-generator[cloud]"` and user-managed credentials.

## Hugging Face helpers

### `to_hf_dataset(...)`

Converts a pandas DataFrame into a Hugging Face `Dataset`.

```python
from great_generator import generate_from_schema, to_hf_dataset

df = generate_from_schema("customer_id int, email string", rows=1000, seed=42)
dataset = to_hf_dataset(df)
```

Install optional dependencies with:

```bash
pip install "great-generator[hf]"
```

### `to_hf_dataset_dict(...)`

Converts a mapping of table names to pandas DataFrames into a Hugging Face `DatasetDict`.

```python
from great_generator import generate_relational, to_hf_dataset_dict

data = generate_relational(
    tables={
        "customers": "customer_id int, email string",
        "orders": "order_id int, customer_id int, order_total double",
    },
    relationships=["customers.customer_id -> orders.customer_id"],
    rows={"customers": 100, "orders": 500},
    seed=42,
)

dataset_dict = to_hf_dataset_dict(data)
```

### `generate_hf_dataset_card(...)`

Generates Markdown suitable for a Hugging Face dataset README/card.

```python
from great_generator import generate_hf_dataset_card

card = generate_hf_dataset_card(
    dataset_name="synthetic-retail-star-schema",
    domain="retail",
    row_counts={"dim_customer": 10000, "fact_sales": 1000000},
    seed=42,
)
```

The generated card includes a synthetic data notice and does not claim that generated data is anonymized production data.

## `generate_from_recipe(...)`

Generates a domain or relational dataset from a declarative JSON, TOML, or simple YAML recipe.

```python
from great_generator import generate_from_recipe

data = generate_from_recipe("banking_recipe.yaml")
```

Recipes are useful when a dataset needs to be reproduced for a demo, benchmark, lab, or paper.

## `generate_history(...)`

Generates an SCD2 history table for a single domain table.

```python
from great_generator import generate_history

history = generate_history("banking", table="customers", history_window="2y")
```

The result includes `effective_from`, `effective_to`, and `is_current`.

## `generate_dimensional_model(...)`

Generates a relational dimensional model from a domain pack.

```python
from great_generator import generate_dimensional_model

model = generate_dimensional_model("ecommerce", scale="small")
fact_sales = model["fact_sales"]
dim_customer = model["dim_customer"]
```

Ecommerce and banking include domain-aware fact and dimension tables. Other domains receive a generic fact/dimension split.

## `generate_data_vault_model(...)`

Generates a relational Data Vault model from a domain pack.

```python
from great_generator import generate_data_vault_model

vault = generate_data_vault_model("banking", scale="small")
hub_customer = vault["hub_customer"]
```

The output includes hubs, links, satellites, stable hash keys, load dates, record source values, and model metadata.


## `validate_generated_data(...)`

Validates generated schema data for common quality expectations.

```python
from great_generator import generate_from_schema, validate_generated_data

schema = {"email": "string", "age": "int", "customer_id": "string"}
df = generate_from_schema(schema, rows=100)
result = validate_generated_data(df, schema)
```

Returns a dictionary with `passed`, `errors`, `warnings`, and `summary`.

## `validate_query_coverage(...)`

Validates query-aware coverage after generation.

```python
from great_generator import validate_query_coverage

report = validate_query_coverage(
    data=df,
    required_values={"region": ["SOUTH"]},
    partition_by={
        "column": "business_date",
        "values": ["2026-01-01", "2026-01-02"],
    },
    target_selectivity={"region": {"SOUTH": 0.25}},
)
```

The report includes required-value status, partition coverage, partition counts, selectivity actuals and targets, join coverage status, warnings, and an overall `passed` flag.

## `compile_test_dataset(...)`

Compiles a supported relational schema and SQL SELECT workload into deterministic Pandas test
datasets with bounded predicate, join, NULL, and boundary witnesses.

```python
from great_generator.testing import compile_test_dataset

result = compile_test_dataset(
    schema={
        "customers": "customer_id int primary key, region string not null",
        "orders": (
            "order_id int primary key, "
            "customer_id int references customers.customer_id, "
            "status string not null"
        ),
    },
    queries=[
        """
        SELECT * FROM orders o
        JOIN customers c ON o.customer_id = c.customer_id
        WHERE c.region = 'EAST' AND o.status = 'COMPLETED'
        """
    ],
    rows={"customers": 20, "orders": 40},
    coverage=["predicates", "joins", "boundaries"],
    seed=42,
)

datasets = result.datasets
validation = result.validate()
coverage = result.coverage_report()
```

Parameters:

- `schema`: `DomainSchema`, `ContractSchema`, relational table mapping, SQL DDL/string/file, or
  JSON/YAML contract file.
- `queries`: SQL string/file or a sequence of strings/files.
- `rows`: one count or a per-table mapping.
- `coverage`: any of `predicates`, `joins`, `boundaries`, `null_handling`, and `negative_cases`.
- `engine`: currently `pandas`; Spark raises a clear phase-gate error without driver fallback.
- `seed`: optional deterministic seed.
- `relationships`: optional explicit schema relationships.
- `dialect`: optional SQLGlot read dialect.
- `realism`: existing generation realism mode.
- `generate_expected_results`: include bounded three-valued reference assertions.

`ContractTestResult` includes clean `datasets`, separate `negative_datasets`, parsed `workload`,
`scenarios`, validation, coverage, expected bounded assertions, and a reproducibility `manifest`.
Use `export(...)` for dataset/artifact output and `generate_report(...)` for JSON or static HTML.

The compiler parses but does not execute supplied SQL. See
[`docs/CONTRACT_TO_TEST.md`](CONTRACT_TO_TEST.md) for the supported subset and limitations.

## `parse_sql_workload(...)`

Parses SQL strings or files into an inspectable `WorkloadContract` without executing SQL.

```python
from great_generator.testing import parse_sql_workload

contract = parse_sql_workload(
    "SELECT * FROM orders WHERE status = 'COMPLETE'",
    schema={"orders": ["order_id", "status"]},
)

print(contract.to_dict())
```

Unsupported SQL remains visible in structured diagnostics.

## `explain_generation_plan(...)`

Explains how each schema field will be interpreted before generation.

```python
from great_generator import explain_generation_plan

plan = explain_generation_plan({
    "cust_nm": "string",
    "emp_age": "int",
    "txn_amt": "double",
    "created_ts": "timestamp",
})

print(plan["semantic_coverage"])
print(plan["fields"])
```

Each field includes the column name, dtype, inferred semantic type, confidence, reason, and generator description.
# Multi-model APIs (0.2.0)

## `generate_multimodel(...)`

```python
from great_generator import generate_multimodel

result = generate_multimodel(
    contract,
    rows={"Customer": 1_000, "Order": 10_000},
    targets=["relational", "mongodb", "cassandra", "neo4j"],
    seed=42,
)
```

Returns `MultiModelResult` with `canonical`, `projections`, `identity_registry`,
`validate_consistency()` and `manifest()`. Optional RDF projection requires the
`ontology` extra.

## `export_multimodel(...)`

```python
from great_generator import export_multimodel

paths = export_multimodel(result, "./synthetic/retail", overwrite=False)
```

Writes local canonical and target-specific artifacts plus `manifest.json`. It
does not connect to MongoDB, Cassandra, Neo4j, or an RDF store.

## NoSQL adapters

```python
from great_generator.nosql import (
    generate_mongodb,
    parse_cql_schema,
    generate_cassandra,
)
```

- `generate_mongodb(schema, documents=..., seed=...)` returns nested dictionaries.
- `validate_mongodb_documents(...)` validates the supported schema subset.
- `export_mongodb(...)` writes JSONL, JSON or Extended JSON.
- `write_mongodb(...)` is insert-only and requires `allow_write=True`.
- `parse_cql_schema(...)` returns `CassandraTableSchema`.
- `generate_cassandra(...)` returns a partition-aware Pandas DataFrame.
- `validate_cassandra(...)` reports Cassandra key/partition invariants.
- `cql_insert_template(...)` returns a parameterized statement.
- `write_cassandra(...)` is insert-only, accepts a caller-supplied session and
  requires `allow_write=True`.

## Graph and ontology adapters

```python
from great_generator.graph import generate_property_graph
from great_generator.ontology import generate_from_ontology, generate_synthetic_ontology
```

Ontology APIs require `great-generator[ontology]`. They implement an explicit
RDF/OWL/SHACL subset and do not claim complete OWL reasoning.

### Nested relational primary-key and foreign-key support

`generate_nested()` supports exact normalized integer aliases for primary and nested foreign keys: `tinyint`, `smallint`, `int`, `integer`, `bigint`, and `long`. `int`/`integer` and `bigint`/`long` are compatible aliases; arbitrary names containing `int` (for example `point`) are not integer types.

A child primary-key column cannot also be its nested parent foreign-key column. The current Pandas and Spark relational engines generate PK and FK columns through separate paths, so nested generation rejects shared child PK/FK columns before generation. Declare a separate child PK and FK instead. Additional inline foreign keys remain supported, including junction-table references to multiple parent tables. A non-empty child cannot reference an empty parent; this is rejected before either engine starts. Empty parent/child pairs are valid. The nested specification describes FK topology, not cardinality constraints: repeated FK values are allowed, so one-to-one uniqueness is not guaranteed. Many-to-many relationships should use an explicit junction table with separate FKs. String, UUID, decimal/numeric, boolean, and other unsupported primary-key types continue to be rejected before generation.
