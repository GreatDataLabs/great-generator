# Multi-model benchmark methodology

Benchmarking must measure real executions and record the environment. This document
defines scenarios; it does not publish unmeasured platform rankings.

## Scenarios

| Area | Scenarios | Correctness metrics |
|---|---|---|
| MongoDB | nested objects, arrays, references, Extended JSON | validator pass rate, unique IDs, reference resolution |
| Cassandra | composite keys, skew, hot partitions, time series | PK uniqueness, partition error, clustering order, static consistency |
| Ontology | class/property scaling, SHACL constraints, negative shapes | triple count, SHACL conformance, violations detected |
| Property graph | node/edge scaling, skewed degree | orphan edges, degree distribution error, connected components |
| Cross-model | shared identity, relationship projection, schema evolution | identity coverage, attribute mismatch, reference resolution |
| Remote MCP | auth decisions, concurrent calls, limits | status correctness, latency, memory, quota and isolation failures |

## Required measurement record

- package and Python versions;
- operating system and CPU/memory;
- seed and contract fingerprint;
- requested/generated row, document, triple and edge counts;
- wall-clock duration and peak memory;
- validation report;
- optional database/server version;
- warm-up and repeat count;
- failures and unsupported outcomes.

Great Generator is designed to support small to large datasets. Actual capacity may
range from one row to millions of rows depending on memory, compute, shape and
environment. For very large datasets, use chunking or Spark-native generation.

## Local smoke harness

```bash
python benchmarks/benchmark_multimodel.py \
  --customers 100 \
  --orders 1000 \
  --repeats 1 \
  --output benchmarks/reports/multimodel_local_smoke.json
```

`benchmarks/reports/multimodel_local_smoke.json` is an actual small local run
captured on the environment recorded inside the report. Its purpose is to prove
that timing, memory, environment and validation are recorded—not to support a
general performance, capacity, cloud, or database comparison.
