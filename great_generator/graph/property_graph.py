"""Deterministic property graphs without requiring a running Neo4j instance."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np
import pandas as pd

from great_generator.api import generate_from_schema

if TYPE_CHECKING:  # pragma: no cover
    from great_generator.multimodel.models import MultiModelContract


@dataclass
class PropertyGraph:
    """In-memory nodes and directed relationships suitable for Neo4j exports."""

    nodes: dict[str, pd.DataFrame]
    relationships: dict[str, pd.DataFrame]
    metadata: dict[str, Any]

    def validate(self) -> dict[str, Any]:
        errors: list[str] = []
        node_ids: dict[str, set[str]] = {}
        for label, frame in self.nodes.items():
            if "_node_id" not in frame:
                errors.append(f"Node label {label!r} is missing _node_id.")
                continue
            values = frame["_node_id"].astype(str)
            if values.duplicated().any():
                errors.append(f"Node label {label!r} contains duplicate _node_id values.")
            node_ids[label] = set(values)
        for relationship_type, frame in self.relationships.items():
            required = {"_start_id", "_end_id", "_start_label", "_end_label"}
            missing = required - set(frame.columns)
            if missing:
                errors.append(
                    f"Relationship {relationship_type!r} is missing: {', '.join(sorted(missing))}."
                )
                continue
            for row in frame.to_dict(orient="records"):
                if str(row["_start_id"]) not in node_ids.get(str(row["_start_label"]), set()):
                    errors.append(f"Relationship {relationship_type!r} has an unknown start node.")
                    break
                if str(row["_end_id"]) not in node_ids.get(str(row["_end_label"]), set()):
                    errors.append(f"Relationship {relationship_type!r} has an unknown end node.")
                    break
        return {
            "passed": not errors,
            "errors": errors,
            "node_counts": {name: int(len(frame)) for name, frame in self.nodes.items()},
            "relationship_counts": {
                name: int(len(frame)) for name, frame in self.relationships.items()
            },
            "synthetic": True,
        }


def generate_property_graph(
    schema: Mapping[str, Any],
    nodes: Mapping[str, int],
    relationships: Mapping[str, int],
    seed: int | None = None,
) -> PropertyGraph:
    """Generate a property graph from an explicit node/relationship schema.

    Schema format::

        {
          "nodes": {"Customer": {"id": "customer_id", "properties": {...}}},
          "relationships": {
             "PLACED": {"from": "Customer", "to": "Order", "properties": {...}}
          }
        }
    """

    node_specs = schema.get("nodes", {})
    relationship_specs = schema.get("relationships", {})
    if not isinstance(node_specs, Mapping) or not isinstance(relationship_specs, Mapping):
        raise ValueError("Property graph schema requires nodes and relationships mappings.")
    generated_nodes: dict[str, pd.DataFrame] = {}
    for index, (label, count) in enumerate(nodes.items()):
        spec = node_specs.get(label, {})
        if not isinstance(spec, Mapping):
            raise ValueError(f"Node specification for {label!r} must be a mapping.")
        properties = dict(spec.get("properties", {}))
        id_name = str(spec.get("id", "id"))
        properties.setdefault(id_name, "string")
        frame = generate_from_schema(
            properties,
            rows=int(count),
            seed=_seed(seed, index),
            table_name=str(label),
        )
        prefix = str(spec.get("id_prefix", str(label)[:1].upper()))
        frame[id_name] = [f"{prefix}{item + 1:06d}" for item in range(int(count))]
        frame.insert(0, "_node_id", frame[id_name].astype(str))
        generated_nodes[str(label)] = frame

    generated_relationships: dict[str, pd.DataFrame] = {}
    for index, (relationship_type, count) in enumerate(relationships.items()):
        spec = relationship_specs.get(relationship_type)
        if not isinstance(spec, Mapping):
            raise ValueError(f"Missing relationship schema for {relationship_type!r}.")
        source_label = str(spec.get("from", spec.get("source", "")))
        target_label = str(spec.get("to", spec.get("target", "")))
        if source_label not in generated_nodes or target_label not in generated_nodes:
            raise ValueError(f"Relationship {relationship_type!r} references unknown node labels.")
        source_ids = generated_nodes[source_label]["_node_id"].tolist()
        target_ids = generated_nodes[target_label]["_node_id"].tolist()
        if int(count) and (not source_ids or not target_ids):
            raise ValueError(f"Relationship {relationship_type!r} cannot use an empty node set.")
        rng = np.random.default_rng(_seed(seed, index + len(nodes)))
        distribution = str(spec.get("degree_distribution", "uniform")).lower()
        if distribution in {"powerlaw", "pareto", "skewed"} and target_ids:
            raw = rng.pareto(1.8, size=int(count))
            target_indexes = np.minimum(
                (raw / max(float(raw.max()), 1.0) * len(target_ids)).astype(int),
                len(target_ids) - 1,
            )
        else:
            target_indexes = rng.integers(0, max(len(target_ids), 1), size=int(count))
        source_indexes = np.arange(int(count)) % max(len(source_ids), 1)
        frame = pd.DataFrame(
            {
                "_start_id": [source_ids[item] for item in source_indexes],
                "_end_id": [target_ids[item] for item in target_indexes],
                "_start_label": source_label,
                "_end_label": target_label,
                "_type": str(relationship_type),
            }
        )
        properties = spec.get("properties", {})
        if properties:
            property_frame = generate_from_schema(
                properties,
                rows=int(count),
                seed=_seed(seed, index + 10_000),
                table_name=str(relationship_type),
            )
            for column in property_frame:
                frame[column] = property_frame[column].to_numpy()
        generated_relationships[str(relationship_type)] = frame
    graph = PropertyGraph(
        nodes=generated_nodes,
        relationships=generated_relationships,
        metadata={"seed": seed, "synthetic": True},
    )
    report = graph.validate()
    if not report["passed"]:  # pragma: no cover - defensive
        raise ValueError(
            "Generated property graph failed validation: " + "; ".join(report["errors"])
        )
    return graph


def property_graph_from_frames(
    frames: Mapping[str, pd.DataFrame],
    contract: MultiModelContract,
) -> PropertyGraph:
    """Project canonical frames and semantic relationships into a property graph."""

    nodes: dict[str, pd.DataFrame] = {}
    for entity_name, entity in contract.entities.items():
        frame = frames[entity_name].copy()
        frame.insert(0, "_node_id", frame[entity.id_attribute].astype(str))
        nodes[entity_name] = frame
    relationships: dict[str, pd.DataFrame] = {}
    for relationship in contract.relationships:
        source = frames[relationship.source_entity]
        target = frames[relationship.target_entity]
        lookup = dict(
            zip(
                target[relationship.target_attribute].astype(str),
                target[contract.entities[relationship.target_entity].id_attribute].astype(str),
            )
        )
        end_ids = source[relationship.source_attribute].astype(str).map(lookup)
        relationships[relationship.name] = pd.DataFrame(
            {
                "_start_id": source[
                    contract.entities[relationship.source_entity].id_attribute
                ].astype(str),
                "_end_id": end_ids.astype(str),
                "_start_label": relationship.source_entity,
                "_end_label": relationship.target_entity,
                "_type": relationship.name,
            }
        )
    return PropertyGraph(nodes, relationships, {"contract": contract.name, "synthetic": True})


def export_property_graph(
    graph: PropertyGraph,
    output_dir: str | Path,
    *,
    format: str = "csv",
    overwrite: bool = False,
) -> dict[str, str]:
    """Export graph artifacts without executing Cypher or connecting to Neo4j."""

    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    normalized = format.lower()
    if normalized not in {"csv", "json"}:
        raise ValueError("Property graph export format must be 'csv' or 'json'.")
    paths: dict[str, str] = {}
    items = [(f"nodes_{name}", frame) for name, frame in graph.nodes.items()]
    items += [(f"relationships_{name}", frame) for name, frame in graph.relationships.items()]
    for name, frame in items:
        safe_name = _safe_artifact_name(name)
        path = root / f"{safe_name}.{normalized}"
        if path.exists() and not overwrite:
            raise FileExistsError(f"Output already exists: {path}")
        if normalized == "csv":
            frame.to_csv(path, index=False)
        else:
            path.write_text(
                json.dumps(
                    frame.where(pd.notna(frame), None).to_dict(orient="records"),
                    indent=2,
                    default=str,
                ),
                encoding="utf-8",
            )
        paths[name] = str(path)
    return paths


def _seed(seed: int | None, offset: int) -> int:
    return (0 if seed is None else int(seed)) + offset * 104_729


def _safe_artifact_name(value: str) -> str:
    text = str(value)
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,119}", text):
        raise ValueError(f"Unsafe graph artifact name: {value!r}.")
    return text
