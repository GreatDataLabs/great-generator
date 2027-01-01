"""Synthetic catalog fixtures with graph-verified answers and evidence paths."""

from __future__ import annotations

from collections import Counter, defaultdict, deque
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from random import Random
from typing import Any

import pandas as pd

from great_generator.graph import PropertyGraph

from ._artifacts import bounded_count, fingerprint, json_text, jsonl, write_artifacts

_EDGE_COLUMNS = ("_start_id", "_end_id", "_start_label", "_end_label", "_type")


def _paths(
    start: str, edges: list[tuple[str, str]], removed: tuple[str, str] | None = None
) -> dict[str, list[str]]:
    adjacent: dict[str, list[str]] = defaultdict(list)
    for a, b in edges:
        if (a, b) != removed:
            adjacent[a].append(b)
    queue = deque([start])
    visited = {start: [start]}
    while queue:
        source = queue.popleft()
        for target in sorted(adjacent[source]):
            if target not in visited:
                visited[target] = [*visited[source], target]
                queue.append(target)
    del visited[start]
    return visited


def _distances(start: str, edges: set[tuple[str, str]]) -> dict[str, int]:
    """Independent edge relaxation for closure and shortest-path verification."""
    distances = {start: 0}
    ordered = sorted(edges)
    for _ in range(len(edges)):
        changed = False
        for a, b in ordered:
            if a in distances and distances[a] + 1 < distances.get(b, len(edges) + 1):
                distances[b] = distances[a] + 1
                changed = True
        if not changed:
            break
    del distances[start]
    return distances


@dataclass
class MetadataTestSet:
    """Offline graph, generated questions and checkable answer paths."""

    graph: PropertyGraph
    cases: tuple[dict[str, Any], ...]
    seed: int

    def _edges(self) -> list[tuple[str, str]]:
        frame = self.graph.relationships["FEEDS"]
        return list(zip(frame["_start_id"], frame["_end_id"]))

    def validate_ground_truth(self) -> dict[str, Any]:
        integrity = self.graph.validate()
        if not integrity["passed"]:
            return {**integrity, "verified": 0, "scenarios": len(self.cases)}
        assets = self.graph.nodes["Asset"].set_index("_node_id")
        edges = set(self._edges())
        failures = []
        counts: Counter[str] = Counter()
        for case in self.cases:
            source, kind = case["asset_id"], case["scenario_type"]
            expected, paths = case["expected"], case["paths"]
            passed = isinstance(source, str) and source in assets.index
            if passed and kind == "ownership":
                passed = expected == assets.at[source, "owner"] and not paths
            elif passed and kind == "classification":
                passed = expected == assets.at[source, "classification"] and not paths
            elif passed and kind == "glossary":
                passed = expected == assets.at[source, "glossary_term"] and not paths
            elif passed and kind in {"direct_lineage", "downstream_impact", "removed_edge_impact"}:
                active = edges
                distances = _distances(source, active)
                if kind == "removed_edge_impact":
                    removed = tuple(case["removed_edge"])
                    active = edges - {removed}
                    targets = set(distances) - set(_distances(source, active))
                    passed = removed in edges and removed[0] == source
                elif kind == "direct_lineage":
                    targets = {b for a, b in active if a == source}
                else:
                    targets = set(distances)
                # Removal evidence is the former, not the now-broken, path.
                passed = passed and expected == sorted(targets) and set(paths) == targets
                for target, path in paths.items():
                    passed = (
                        passed
                        and bool(path)
                        and path[0] == source
                        and path[-1] == target
                        and target in distances
                        and len(path) == distances[target] + 1
                        and all(edge in edges for edge in zip(path, path[1:]))
                    )
            else:
                passed = False
            if passed:
                counts[kind] += 1
            else:
                failures.append(case["scenario_id"])
        return {
            "passed": not failures,
            "verified": sum(counts.values()),
            "scenarios": len(self.cases),
            "failed_scenario_ids": failures,
            "coverage": dict(sorted(counts.items())),
            "graph": integrity,
        }

    def export(self, path: str | Path, *, overwrite: bool = False) -> dict[str, Path]:
        report = self.validate_ground_truth()
        if not report["passed"]:
            raise ValueError("Cannot export metadata fixtures that fail ground-truth validation.")
        graph = {
            "assets": self.graph.nodes["Asset"].to_dict(orient="records"),
            "feeds": self._edges(),
        }
        return write_artifacts(
            path,
            {
                "metadata.json": json_text(graph) + "\n",
                "cases.jsonl": jsonl(self.cases),
                "coverage.json": json_text(report) + "\n",
                "manifest.json": json_text(
                    {
                        "seed": self.seed,
                        "format_version": 1,
                        "synthetic": True,
                        "graph_fingerprint": fingerprint(graph),
                        "fixture_fingerprint": fingerprint(self.cases),
                    }
                )
                + "\n",
            },
            overwrite=overwrite,
        )


def generate_metadata_agent_tests(
    *,
    catalogs: int = 1,
    schemas_per_catalog: int = 2,
    tables_per_schema: int = 4,
    include_lineage: bool = True,
    include_governance: bool = True,
    include_glossary: bool = True,
    questions: int = 24,
    seed: int = 0,
) -> MetadataTestSet:
    """Generate a small catalog and verified questions without a live metadata service."""
    bounded_count(catalogs, "catalogs", 8)
    bounded_count(schemas_per_catalog, "schemas_per_catalog", 12)
    bounded_count(tables_per_schema, "tables_per_schema", 16)
    bounded_count(questions, "questions", 500)
    if catalogs * schemas_per_catalog * (tables_per_schema + 1) > 200:
        raise ValueError("The offline catalog is limited to 200 total assets.")
    if type(seed) is not int:
        raise ValueError("seed must be an integer.")
    rng = Random(seed)
    rows, edges, cases = [], [], []
    for c in range(catalogs):
        for s in range(schemas_per_catalog):
            catalog, schema = f"catalog_{c + 1}", f"zone_{s + 1}"
            prefix = f"{catalog}.{schema}"
            names = [f"{prefix}.table_{i + 1}" for i in range(tables_per_schema)]
            if include_lineage:
                names.append(f"{prefix}.dashboard")
                edges.extend(zip(names, names[1:]))
                if len(names) >= 4 and rng.randrange(2):
                    edges.append((names[0], names[2]))
            for name in names:
                row = {
                    "_node_id": name,
                    "catalog": catalog,
                    "schema": schema,
                    "kind": "dashboard" if name.endswith(".dashboard") else "table",
                    "owner": f"team_{rng.randint(1, 6)}",
                    "classification": rng.choice(("public", "internal", "restricted")),
                    "glossary_term": rng.choice(("order", "customer", "product")),
                }
                rows.append(row)
                if include_governance:
                    cases.extend(
                        [
                            _metadata_case(name, "ownership", row["owner"], {}),
                            _metadata_case(name, "classification", row["classification"], {}),
                        ]
                    )
                if include_glossary:
                    cases.append(_metadata_case(name, "glossary", row["glossary_term"], {}))
            if include_lineage:
                for source, neighbor in zip(names, names[1:]):
                    paths = _paths(source, edges)
                    direct = {target: path for target, path in paths.items() if len(path) == 2}
                    removed = source, neighbor
                    remaining = _paths(source, edges, removed)
                    lost = {
                        target: path for target, path in paths.items() if target not in remaining
                    }
                    cases.extend(
                        [
                            _metadata_case(source, "direct_lineage", sorted(direct), direct),
                            _metadata_case(source, "downstream_impact", sorted(paths), paths),
                            _metadata_case(
                                source, "removed_edge_impact", sorted(lost), lost, removed
                            ),
                        ]
                    )
    if not cases:
        raise ValueError("Enable at least one metadata question family.")
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for case in cases:
        grouped[case["scenario_type"]].append(case)
    for bucket in grouped.values():
        rng.shuffle(bucket)
    candidates = [
        bucket[index]
        for index in range(max(map(len, grouped.values())))
        for bucket in grouped.values()
        if index < len(bucket)
    ]
    selected = tuple(
        {**deepcopy(candidates[i % len(candidates)]), "scenario_id": f"MD-{i + 1:04d}"}
        for i in range(questions)
    )
    graph = PropertyGraph(
        {"Asset": pd.DataFrame(rows)},
        {
            "FEEDS": pd.DataFrame(
                [(a, b, "Asset", "Asset", "FEEDS") for a, b in edges], columns=list(_EDGE_COLUMNS)
            )
        },
        {"synthetic": True, "seed": seed},
    )
    result = MetadataTestSet(graph, selected, seed)
    if not result.validate_ground_truth()["passed"]:
        raise RuntimeError("Internal metadata ground-truth verification failed.")
    return result


def _metadata_case(
    asset: str,
    kind: str,
    expected: Any,
    paths: dict[str, list[str]],
    removed: tuple[str, str] | None = None,
) -> dict[str, Any]:
    question = {
        "ownership": f"Who owns {asset}?",
        "classification": f"What is the classification of {asset}?",
        "glossary": f"What glossary term is linked to {asset}?",
        "direct_lineage": f"Which assets does {asset} feed directly?",
        "downstream_impact": f"Which assets depend on {asset}, directly or transitively?",
        "removed_edge_impact": f"Which downstream paths become unreachable if edge {removed} is removed?",
    }[kind]
    return {
        "question": question,
        "scenario_type": kind,
        "asset_id": asset,
        "expected": expected,
        "paths": paths,
        "removed_edge": list(removed) if removed else [],
    }
