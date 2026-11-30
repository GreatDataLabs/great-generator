"""Canonical entity contracts shared by the multi-model adapters.

The model is deliberately smaller than a universal database metamodel.  It
captures only identity, scalar attributes, semantic relationships, and target
projection hints that can be mapped without pretending that every database has
relational semantics.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class AttributeSpec:
    """Logical attribute shared across one or more physical projections."""

    name: str
    dtype: str = "string"
    nullable: bool = False
    description: str = ""
    semantic_type: str | None = None
    accepted_values: tuple[Any, ...] = ()
    min_value: Any | None = None
    max_value: Any | None = None
    metadata: Mapping[str, Any] = field(default_factory=dict)

    @classmethod
    def from_value(cls, name: str, value: str | Mapping[str, Any]) -> AttributeSpec:
        if isinstance(value, str):
            return cls(name=str(name), dtype=value)
        if not isinstance(value, Mapping):
            raise TypeError(f"Attribute {name!r} must be a type string or mapping.")
        return cls(
            name=str(name),
            dtype=str(value.get("dtype", value.get("type", "string"))),
            nullable=bool(value.get("nullable", False)),
            description=str(value.get("description", "")),
            semantic_type=_optional_text(value.get("semantic_type")),
            accepted_values=tuple(value.get("accepted_values", value.get("enum", ())) or ()),
            min_value=value.get("min_value", value.get("minimum")),
            max_value=value.get("max_value", value.get("maximum")),
            metadata=dict(value.get("metadata", {})),
        )


@dataclass(frozen=True)
class EntitySpec:
    """Logical entity with a stable identity attribute."""

    name: str
    attributes: tuple[AttributeSpec, ...]
    id_attribute: str
    id_prefix: str | None = None
    description: str = ""
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        names = [attribute.name for attribute in self.attributes]
        if not names:
            raise ValueError(f"Entity {self.name!r} requires at least one attribute.")
        if len(set(names)) != len(names):
            raise ValueError(f"Entity {self.name!r} contains duplicate attribute names.")
        if self.id_attribute not in names:
            raise ValueError(
                f"Entity {self.name!r} id_attribute {self.id_attribute!r} is not an attribute."
            )

    @property
    def prefix(self) -> str:
        if self.id_prefix:
            return self.id_prefix
        letters = "".join(part[:1] for part in self.name.replace("-", "_").split("_")).upper()
        return letters or self.name[:1].upper() or "E"

    @classmethod
    def from_mapping(cls, name: str, value: Mapping[str, Any]) -> EntitySpec:
        raw_attributes = value.get("attributes", value.get("columns"))
        if not isinstance(raw_attributes, Mapping):
            raise ValueError(f"Entity {name!r} requires an attributes mapping.")
        attributes = tuple(
            AttributeSpec.from_value(str(attribute_name), attribute_value)
            for attribute_name, attribute_value in raw_attributes.items()
        )
        id_attribute = str(value.get("id_attribute", value.get("primary_key", attributes[0].name)))
        return cls(
            name=str(name),
            attributes=attributes,
            id_attribute=id_attribute,
            id_prefix=_optional_text(value.get("id_prefix")),
            description=str(value.get("description", "")),
            metadata=dict(value.get("metadata", {})),
        )


@dataclass(frozen=True)
class RelationshipSpec:
    """Semantic relationship between two logical entities."""

    name: str
    source_entity: str
    target_entity: str
    source_attribute: str
    target_attribute: str
    cardinality: str = "many-to-one"
    metadata: Mapping[str, Any] = field(default_factory=dict)

    @classmethod
    def from_mapping(cls, value: Mapping[str, Any]) -> RelationshipSpec:
        source_entity = str(value.get("source_entity", value.get("from", "")))
        target_entity = str(value.get("target_entity", value.get("to", "")))
        source_attribute = str(value.get("source_attribute", value.get("foreign_key", "")))
        target_attribute = str(value.get("target_attribute", value.get("target_key", "")))
        name = str(value.get("name", f"{source_entity}_{target_entity}"))
        return cls(
            name=name,
            source_entity=source_entity,
            target_entity=target_entity,
            source_attribute=source_attribute,
            target_attribute=target_attribute,
            cardinality=str(value.get("cardinality", "many-to-one")),
            metadata=dict(value.get("metadata", {})),
        )


@dataclass(frozen=True)
class MultiModelContract:
    """Reusable logical contract projected into database-specific shapes."""

    name: str
    entities: Mapping[str, EntitySpec]
    relationships: tuple[RelationshipSpec, ...] = ()
    namespace: str = "https://greatdatalabs.example/synthetic/"
    version: str = "1"
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        entities = dict(self.entities)
        if not entities:
            raise ValueError("MultiModelContract requires at least one entity.")
        for relationship in self.relationships:
            if relationship.source_entity not in entities:
                raise ValueError(
                    f"Relationship {relationship.name!r} references unknown source entity "
                    f"{relationship.source_entity!r}."
                )
            if relationship.target_entity not in entities:
                raise ValueError(
                    f"Relationship {relationship.name!r} references unknown target entity "
                    f"{relationship.target_entity!r}."
                )
            source_names = {item.name for item in entities[relationship.source_entity].attributes}
            target_names = {item.name for item in entities[relationship.target_entity].attributes}
            if relationship.source_attribute not in source_names:
                raise ValueError(
                    f"Relationship {relationship.name!r} source attribute "
                    f"{relationship.source_attribute!r} is missing."
                )
            if relationship.target_attribute not in target_names:
                raise ValueError(
                    f"Relationship {relationship.name!r} target attribute "
                    f"{relationship.target_attribute!r} is missing."
                )
        object.__setattr__(self, "entities", entities)

    @classmethod
    def from_mapping(cls, value: Mapping[str, Any]) -> MultiModelContract:
        raw_entities = value.get("entities")
        if not isinstance(raw_entities, Mapping):
            raise ValueError("A multi-model contract requires an entities mapping.")
        entities = {
            str(name): EntitySpec.from_mapping(str(name), spec)
            for name, spec in raw_entities.items()
            if isinstance(spec, Mapping)
        }
        raw_relationships = value.get("relationships", ()) or ()
        if not isinstance(raw_relationships, Sequence) or isinstance(raw_relationships, str):
            raise ValueError("relationships must be a sequence of mappings.")
        relationships = tuple(
            RelationshipSpec.from_mapping(item)
            for item in raw_relationships
            if isinstance(item, Mapping)
        )
        return cls(
            name=str(value.get("name", "multimodel")),
            entities=entities,
            relationships=relationships,
            namespace=str(value.get("namespace", "https://greatdatalabs.example/synthetic/")),
            version=str(value.get("version", "1")),
            metadata=dict(value.get("metadata", {})),
        )


class IdentityRegistry:
    """Deterministic mapping from logical IDs to target-specific physical IDs."""

    def __init__(self) -> None:
        self._mappings: dict[str, dict[str, dict[str, str]]] = {}

    def register(
        self,
        entity: str,
        logical_id: str,
        *,
        target: str,
        physical_id: str | None = None,
    ) -> str:
        physical = str(logical_id if physical_id is None else physical_id)
        entity_mappings = self._mappings.setdefault(str(entity), {})
        target_mappings = entity_mappings.setdefault(str(logical_id), {})
        existing = target_mappings.get(str(target))
        if existing is not None and existing != physical:
            raise ValueError(
                f"Identity {entity}:{logical_id} is already mapped to {existing!r} "
                f"for target {target!r}."
            )
        target_mappings[str(target)] = physical
        return physical

    def resolve(self, entity: str, logical_id: str, target: str) -> str | None:
        return self._mappings.get(entity, {}).get(str(logical_id), {}).get(target)

    def logical_ids(self, entity: str) -> tuple[str, ...]:
        return tuple(self._mappings.get(entity, {}))

    def as_dict(self) -> dict[str, dict[str, dict[str, str]]]:
        return {
            entity: {logical_id: dict(targets) for logical_id, targets in identities.items()}
            for entity, identities in self._mappings.items()
        }


def load_multimodel_contract(
    value: MultiModelContract | Mapping[str, Any] | str | Path,
) -> MultiModelContract:
    """Load a contract from an object, mapping, JSON file, or optional YAML file."""

    if isinstance(value, MultiModelContract):
        return value
    if isinstance(value, Mapping):
        return MultiModelContract.from_mapping(value)
    path = Path(value)
    if not path.exists():
        raise FileNotFoundError(f"Multi-model contract was not found: {path}")
    suffix = path.suffix.lower()
    if suffix == ".json":
        payload = json.loads(path.read_text(encoding="utf-8"))
    elif suffix in {".yaml", ".yml"}:
        try:
            import yaml
        except ImportError as exc:  # pragma: no cover - environment dependent
            raise RuntimeError(
                'YAML contracts require PyYAML. Install with: pip install "great-generator[ingest]"'
            ) from exc
        payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    else:
        raise ValueError("Multi-model contracts must use .json, .yaml, or .yml.")
    if not isinstance(payload, Mapping):
        raise ValueError("The multi-model contract root must be a mapping.")
    return MultiModelContract.from_mapping(payload)


def _optional_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None
