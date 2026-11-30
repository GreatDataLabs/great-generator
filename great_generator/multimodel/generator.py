"""Deterministic canonical generation and target projections."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from great_generator.api import generate_from_schema

from .models import IdentityRegistry, MultiModelContract, load_multimodel_contract

SUPPORTED_TARGETS = {"relational", "mongodb", "cassandra", "neo4j", "rdf"}


@dataclass
class MultiModelResult:
    """Generated canonical tables, target projections, and consistency metadata."""

    contract: MultiModelContract
    canonical: dict[str, pd.DataFrame]
    projections: dict[str, Any]
    identity_registry: IdentityRegistry
    seed: int | None

    def validate_consistency(self) -> dict[str, Any]:
        """Validate logical identity, shared values, and relationship references."""

        errors: list[str] = []
        warnings: list[str] = []
        entity_status: dict[str, dict[str, Any]] = {}
        for entity_name, entity in self.contract.entities.items():
            frame = self.canonical[entity_name]
            null_identity_count = int(frame[entity.id_attribute].isna().sum())
            ids = frame[entity.id_attribute].astype(str)
            if null_identity_count or (ids.str.strip() == "").any():
                errors.append(f"{entity_name}.{entity.id_attribute} contains empty identities.")
            if ids.duplicated().any():
                errors.append(f"{entity_name}.{entity.id_attribute} contains duplicate identities.")
            registered = set(self.identity_registry.logical_ids(entity_name))
            missing = set(ids) - registered
            if missing:
                errors.append(
                    f"{entity_name} has {len(missing)} identities missing from the registry."
                )
            entity_status[entity_name] = {
                "rows": int(len(frame)),
                "identity_unique": not bool(ids.duplicated().any()),
                "null_identities": null_identity_count,
                "registered_identities": len(registered),
            }

        relationship_status: dict[str, dict[str, Any]] = {}
        for relationship in self.contract.relationships:
            source = self.canonical[relationship.source_entity]
            target = self.canonical[relationship.target_entity]
            target_values = set(target[relationship.target_attribute].dropna().astype(str))
            source_values = source[relationship.source_attribute].dropna().astype(str)
            orphan_count = int((~source_values.isin(target_values)).sum())
            if orphan_count:
                errors.append(
                    f"Relationship {relationship.name} contains {orphan_count} unresolved values."
                )
            relationship_status[relationship.name] = {
                "source_rows": int(len(source_values)),
                "orphan_count": orphan_count,
                "valid": orphan_count == 0,
            }

        projection_status: dict[str, dict[str, Any]] = {}
        for target_name, projection in self.projections.items():
            target_report: dict[str, Any] = {"entities": {}, "passed": True}
            if target_name in {"relational", "mongodb", "cassandra"}:
                missing_projection_entities = set(self.contract.entities) - set(projection)
                unexpected_projection_entities = set(projection) - set(self.contract.entities)
                if missing_projection_entities:
                    target_report["passed"] = False
                    errors.append(
                        f"{target_name} is missing entities: "
                        + ", ".join(sorted(missing_projection_entities))
                    )
                if unexpected_projection_entities:
                    target_report["passed"] = False
                    errors.append(
                        f"{target_name} has unexpected entities: "
                        + ", ".join(sorted(unexpected_projection_entities))
                    )
                for entity_name in self.contract.entities:
                    if entity_name not in projection:
                        continue
                    records = projection[entity_name]
                    actual_frame = (
                        pd.DataFrame.from_records(records) if target_name == "mongodb" else records
                    )
                    comparison = _compare_projection_frame(
                        self.canonical[entity_name],
                        actual_frame,
                        self.contract.entities[entity_name].id_attribute,
                    )
                    target_report["entities"][entity_name] = comparison
                    if not comparison["passed"]:
                        target_report["passed"] = False
                        errors.append(
                            f"{target_name}.{entity_name} differs from canonical data: "
                            + "; ".join(comparison["errors"])
                        )
            elif target_name == "neo4j":
                missing_projection_entities = set(self.contract.entities) - set(projection.nodes)
                unexpected_projection_entities = set(projection.nodes) - set(self.contract.entities)
                if missing_projection_entities:
                    target_report["passed"] = False
                    errors.append(
                        "neo4j is missing node labels: "
                        + ", ".join(sorted(missing_projection_entities))
                    )
                if unexpected_projection_entities:
                    target_report["passed"] = False
                    errors.append(
                        "neo4j has unexpected node labels: "
                        + ", ".join(sorted(unexpected_projection_entities))
                    )
                for entity_name in self.contract.entities:
                    if entity_name not in projection.nodes:
                        continue
                    frame = projection.nodes[entity_name]
                    comparison = _compare_projection_frame(
                        self.canonical[entity_name],
                        frame,
                        self.contract.entities[entity_name].id_attribute,
                    )
                    target_report["entities"][entity_name] = comparison
                    if not comparison["passed"]:
                        target_report["passed"] = False
                        errors.append(
                            f"neo4j.{entity_name} differs from canonical data: "
                            + "; ".join(comparison["errors"])
                        )
                graph_validation = projection.validate()
                target_report["graph_validation"] = graph_validation
                if not graph_validation["passed"]:
                    target_report["passed"] = False
                    errors.extend(
                        f"neo4j graph: {message}" for message in graph_validation["errors"]
                    )
            elif target_name == "rdf" and projection is None:
                warnings.append("RDF projection was requested but is unavailable.")
                target_report["passed"] = False
            elif target_name == "rdf":
                rdf_report = _validate_rdf_projection(
                    projection,
                    self.canonical,
                    self.contract,
                )
                target_report.update(rdf_report)
                if not rdf_report["passed"]:
                    errors.extend(f"rdf: {message}" for message in rdf_report["errors"])
            projection_status[target_name] = target_report

        return {
            "passed": not errors,
            "errors": errors,
            "warnings": warnings,
            "entities": entity_status,
            "relationships": relationship_status,
            "projections": projection_status,
            "targets": sorted(self.projections),
            "synthetic": True,
        }

    def manifest(self) -> dict[str, Any]:
        return {
            "contract": self.contract.name,
            "contract_version": self.contract.version,
            "seed": self.seed,
            "synthetic": True,
            "row_counts": {name: int(len(frame)) for name, frame in self.canonical.items()},
            "targets": sorted(self.projections),
            "identity_registry": self.identity_registry.as_dict(),
            "validation": self.validate_consistency(),
            "notice": (
                "This data is synthetic. It is not production data and is not an anonymized, "
                "masked, or de-identified copy of production records."
            ),
        }

    def manifest_json(self) -> str:
        return json.dumps(self.manifest(), indent=2, sort_keys=True, default=str)


def generate_multimodel(
    contract: MultiModelContract | dict[str, Any] | str,
    rows: dict[str, int] | int,
    targets: list[str] | tuple[str, ...] = ("relational",),
    seed: int | None = None,
) -> MultiModelResult:
    """Generate canonical entities once and project them into requested models.

    Target adapters receive copies of the canonical values.  They may reshape or
    denormalize them, but they do not regenerate shared attributes.
    """

    normalized = load_multimodel_contract(contract)
    requested = tuple(dict.fromkeys(str(target).lower() for target in targets))
    unsupported = sorted(set(requested) - SUPPORTED_TARGETS)
    if unsupported:
        raise ValueError(
            f"Unsupported multi-model target(s): {', '.join(unsupported)}. "
            f"Supported targets: {', '.join(sorted(SUPPORTED_TARGETS))}."
        )
    row_counts = _normalize_row_counts(normalized, rows)
    canonical = _generate_canonical(normalized, row_counts, seed)
    registry = IdentityRegistry()
    projections: dict[str, Any] = {}

    if "relational" in requested:
        projections["relational"] = {name: frame.copy() for name, frame in canonical.items()}
        _register_frame_identities(normalized, canonical, registry, "relational")
    if "mongodb" in requested:
        projections["mongodb"] = {
            name: frame.where(pd.notna(frame), None).to_dict(orient="records")
            for name, frame in canonical.items()
        }
        _register_frame_identities(normalized, canonical, registry, "mongodb")
    if "cassandra" in requested:
        projections["cassandra"] = {name: frame.copy() for name, frame in canonical.items()}
        _register_frame_identities(normalized, canonical, registry, "cassandra")
    if "neo4j" in requested:
        from great_generator.graph import property_graph_from_frames

        projections["neo4j"] = property_graph_from_frames(
            canonical,
            normalized,
        )
        _register_frame_identities(normalized, canonical, registry, "neo4j")
    if "rdf" in requested:
        from great_generator.ontology import rdf_from_frames

        projections["rdf"] = rdf_from_frames(canonical, normalized)
        for entity_name, entity in normalized.entities.items():
            for logical_id in canonical[entity_name][entity.id_attribute].astype(str):
                registry.register(
                    entity_name,
                    logical_id,
                    target="rdf",
                    physical_id=_entity_iri(normalized.namespace, entity_name, logical_id),
                )

    # Register canonical identities even if relational output was not requested.
    _register_frame_identities(normalized, canonical, registry, "canonical")
    return MultiModelResult(normalized, canonical, projections, registry, seed)


def export_multimodel(
    result: MultiModelResult,
    output_dir: str | Path,
    *,
    overwrite: bool = False,
) -> dict[str, str]:
    """Write local, model-appropriate artifacts plus a generation manifest.

    This exporter deliberately does not connect to databases. Relational and
    Cassandra projections use CSV, MongoDB uses JSON Lines, property graphs use
    Neo4j-friendly CSV files, and RDF uses Turtle.
    """

    root = Path(output_dir)
    if root.exists() and any(root.iterdir()) and not overwrite:
        raise FileExistsError(
            f"Output directory is not empty: {root}. Pass overwrite=True to replace artifacts."
        )
    root.mkdir(parents=True, exist_ok=True)
    written: dict[str, str] = {}

    canonical_dir = root / "canonical"
    canonical_dir.mkdir(parents=True, exist_ok=True)
    for entity_name, frame in result.canonical.items():
        safe_entity_name = _safe_artifact_name(entity_name)
        path = canonical_dir / f"{safe_entity_name}.csv"
        frame.to_csv(path, index=False)
        written[f"canonical.{entity_name}"] = str(path)

    for target_name, projection in result.projections.items():
        target_dir = root / target_name
        target_dir.mkdir(parents=True, exist_ok=True)
        if target_name in {"relational", "cassandra"}:
            for entity_name, frame in projection.items():
                safe_entity_name = _safe_artifact_name(entity_name)
                path = target_dir / f"{safe_entity_name}.csv"
                frame.to_csv(path, index=False)
                written[f"{target_name}.{entity_name}"] = str(path)
        elif target_name == "mongodb":
            for entity_name, records in projection.items():
                safe_entity_name = _safe_artifact_name(entity_name)
                path = target_dir / f"{safe_entity_name}.jsonl"
                path.write_text(
                    "\n".join(json.dumps(record, default=str) for record in records)
                    + ("\n" if records else ""),
                    encoding="utf-8",
                )
                written[f"mongodb.{entity_name}"] = str(path)
        elif target_name == "neo4j":
            from great_generator.graph import export_property_graph

            graph_paths = export_property_graph(
                projection,
                target_dir,
                format="csv",
                overwrite=True,
            )
            written.update({f"neo4j.{name}": path for name, path in graph_paths.items()})
        elif target_name == "rdf":
            path = target_dir / "graph.ttl"
            projection.serialize(destination=str(path), format="turtle")
            written["rdf.graph"] = str(path)

    manifest_path = root / "manifest.json"
    manifest_path.write_text(result.manifest_json() + "\n", encoding="utf-8")
    written["manifest"] = str(manifest_path)
    return written


def _generate_canonical(
    contract: MultiModelContract,
    row_counts: dict[str, int],
    seed: int | None,
) -> dict[str, pd.DataFrame]:
    frames: dict[str, pd.DataFrame] = {}
    for entity_index, (entity_name, entity) in enumerate(contract.entities.items()):
        schema = {attribute.name: attribute.dtype for attribute in entity.attributes}
        rules = {
            attribute.name: {
                key: value
                for key, value in {
                    "values": list(attribute.accepted_values),
                    "min": attribute.min_value,
                    "max": attribute.max_value,
                    "type": attribute.semantic_type,
                }.items()
                if value not in (None, [], ())
            }
            for attribute in entity.attributes
        }
        frame = generate_from_schema(
            schema,
            rows=row_counts[entity_name],
            seed=_derived_seed(seed, entity_name, entity_index),
            table_name=entity_name,
            custom_rules=rules,
        )
        if not isinstance(frame, pd.DataFrame):  # pragma: no cover - defensive
            raise TypeError("Canonical multi-model generation requires Pandas output.")
        width = max(6, len(str(max(0, row_counts[entity_name] - 1))))
        frame[entity.id_attribute] = [
            f"{entity.prefix}{index + 1:0{width}d}" for index in range(row_counts[entity_name])
        ]
        frames[entity_name] = frame

    for relationship_index, relationship in enumerate(contract.relationships):
        source = frames[relationship.source_entity]
        target = frames[relationship.target_entity]
        values = target[relationship.target_attribute].tolist()
        if not values and len(source):
            raise ValueError(f"Relationship {relationship.name!r} has no target values.")
        if values:
            offset = _derived_seed(seed, relationship.name, relationship_index) % len(values)
            source[relationship.source_attribute] = [
                values[(index + offset) % len(values)] for index in range(len(source))
            ]
    return frames


def _normalize_row_counts(
    contract: MultiModelContract,
    rows: dict[str, int] | int,
) -> dict[str, int]:
    if isinstance(rows, int):
        if rows < 0:
            raise ValueError("rows must be zero or greater.")
        return {name: rows for name in contract.entities}
    unknown = sorted(set(rows) - set(contract.entities))
    if unknown:
        raise ValueError(f"Row counts reference unknown entities: {', '.join(unknown)}.")
    counts = {name: int(rows.get(name, 100)) for name in contract.entities}
    if any(value < 0 for value in counts.values()):
        raise ValueError("Row counts must be zero or greater.")
    return counts


def _register_frame_identities(
    contract: MultiModelContract,
    frames: dict[str, pd.DataFrame],
    registry: IdentityRegistry,
    target: str,
) -> None:
    for entity_name, entity in contract.entities.items():
        for logical_id in frames[entity_name][entity.id_attribute].astype(str):
            registry.register(entity_name, logical_id, target=target)


def _derived_seed(seed: int | None, name: str, index: int) -> int:
    material = f"{0 if seed is None else int(seed)}:{name}:{index}".encode()
    return int.from_bytes(hashlib.sha256(material).digest()[:4], "big")


def _entity_iri(namespace: str, entity: str, logical_id: str) -> str:
    return f"{namespace.rstrip('/')}/{entity}/{logical_id}"


def _compare_projection_frame(
    canonical: pd.DataFrame,
    projection: pd.DataFrame,
    identity_column: str,
) -> dict[str, Any]:
    errors: list[str] = []
    if identity_column not in projection.columns:
        return {
            "passed": False,
            "rows": int(len(projection)),
            "mismatched_values": None,
            "errors": [f"missing identity column {identity_column!r}"],
        }
    missing_columns = sorted(set(canonical.columns) - set(projection.columns))
    if missing_columns:
        errors.append("missing columns " + ", ".join(missing_columns))
    expected = canonical.copy()
    actual = projection.copy()
    expected[identity_column] = expected[identity_column].astype(str)
    actual[identity_column] = actual[identity_column].astype(str)
    duplicate_identities = bool(actual[identity_column].duplicated().any())
    if duplicate_identities:
        errors.append("duplicate logical identities")
    expected_ids = set(expected[identity_column])
    actual_ids = set(actual[identity_column])
    missing_ids = expected_ids - actual_ids
    unexpected_ids = actual_ids - expected_ids
    if missing_ids:
        errors.append(f"{len(missing_ids)} missing logical identities")
    if unexpected_ids:
        errors.append(f"{len(unexpected_ids)} unexpected logical identities")
    mismatches = 0
    if not missing_ids and not unexpected_ids and not duplicate_identities:
        expected = expected.set_index(identity_column).sort_index()
        actual = actual.set_index(identity_column).sort_index()
        for column in sorted(set(canonical.columns) & set(actual.columns)):
            if column == identity_column:
                continue
            left = expected[column].map(_stable_value)
            right = actual[column].map(_stable_value)
            column_mismatches = int((left != right).sum())
            if column_mismatches:
                mismatches += column_mismatches
                errors.append(f"{column} has {column_mismatches} mismatched values")
    return {
        "passed": not errors,
        "rows": int(len(projection)),
        "mismatched_values": mismatches,
        "errors": errors,
    }


def _validate_rdf_projection(
    graph: Any,
    canonical: dict[str, pd.DataFrame],
    contract: MultiModelContract,
) -> dict[str, Any]:
    try:
        import rdflib
    except ImportError:  # pragma: no cover - graph cannot exist without RDFLib
        return {"passed": False, "errors": ["RDFLib is unavailable"]}
    missing_entities = 0
    missing_attribute_values = 0
    relationship_count_difference = 0
    namespace = rdflib.Namespace(contract.namespace.rstrip("/") + "/")
    for entity_name, entity in contract.entities.items():
        class_iri = namespace[f"class/{entity_name}"]
        for row in canonical[entity_name].to_dict(orient="records"):
            logical_id = str(row[entity.id_attribute])
            subject = namespace[f"{entity_name}/{logical_id}"]
            if (subject, rdflib.RDF.type, class_iri) not in graph:
                missing_entities += 1
            for attribute_name, value in row.items():
                if _stable_value(value) == "<null>":
                    continue
                predicate = namespace[f"property/{attribute_name}"]
                actual_values = {
                    _stable_value(item.toPython()) for item in graph.objects(subject, predicate)
                }
                if _stable_value(value) not in actual_values:
                    missing_attribute_values += 1
    for relationship in contract.relationships:
        predicate = namespace[f"relationship/{relationship.name}"]
        expected_count = len(canonical[relationship.source_entity])
        actual_count = len(list(graph.triples((None, predicate, None))))
        relationship_count_difference += abs(expected_count - actual_count)
    errors = []
    if missing_entities:
        errors.append(f"{missing_entities} entity identities are missing")
    if missing_attribute_values:
        errors.append(f"{missing_attribute_values} attribute values are missing or inconsistent")
    if relationship_count_difference:
        errors.append(
            f"{relationship_count_difference} relationship triples are missing or unexpected"
        )
    return {
        "passed": not errors,
        "errors": errors,
        "triple_count": int(len(graph)),
        "missing_entities": missing_entities,
        "missing_attribute_values": missing_attribute_values,
        "relationship_count_difference": relationship_count_difference,
    }


def _stable_value(value: Any) -> str:
    if value is None:
        return "<null>"
    try:
        missing = pd.isna(value)
        if isinstance(missing, (bool, np.bool_)) and missing:
            return "<null>"
    except (TypeError, ValueError):
        pass
    if isinstance(value, (dict, list, tuple, set)):
        normalized = sorted(value) if isinstance(value, set) else value
        return json.dumps(normalized, sort_keys=True, default=str)
    if hasattr(value, "isoformat"):
        return str(value.isoformat())
    return str(value)


def _safe_artifact_name(value: str) -> str:
    text = str(value)
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,119}", text):
        raise ValueError(f"Unsafe multi-model artifact name: {value!r}.")
    return text
