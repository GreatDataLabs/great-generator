"""Conservative ontology-constrained generation built on optional RDFLib/pySHACL."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pandas as pd

if TYPE_CHECKING:  # pragma: no cover
    from great_generator.multimodel.models import MultiModelContract


@dataclass
class OntologyGenerationResult:
    """Generated RDF graph, relational projections, and validation diagnostics."""

    graph: Any
    entities: dict[str, pd.DataFrame]
    shapes_graph: Any | None = None
    unsupported: tuple[str, ...] = ()

    def validate(self) -> dict[str, Any]:
        if self.shapes_graph is None:
            return {
                "passed": True,
                "validation": "structural-only",
                "triple_count": len(self.graph),
                "entity_counts": {name: len(frame) for name, frame in self.entities.items()},
                "unsupported": list(self.unsupported),
                "warnings": [
                    "No SHACL shapes were supplied; logical OWL consistency was not inferred."
                ],
            }
        try:
            from pyshacl import validate as shacl_validate
        except ImportError as exc:  # pragma: no cover - optional dependency
            raise RuntimeError(
                'SHACL validation requires pySHACL. Install with: pip install "great-generator[ontology]"'
            ) from exc
        conforms, report_graph, report_text = shacl_validate(
            self.graph,
            shacl_graph=self.shapes_graph,
            inference="none",
            abort_on_first=False,
            allow_infos=True,
            allow_warnings=True,
        )
        return {
            "passed": bool(conforms),
            "validation": "shacl",
            "triple_count": len(self.graph),
            "entity_counts": {name: len(frame) for name, frame in self.entities.items()},
            "unsupported": list(self.unsupported),
            "report_text": str(report_text),
            "report_triples": len(report_graph),
        }

    def export(self, path: str | Path, *, format: str | None = None) -> Path:
        output = Path(path)
        output.parent.mkdir(parents=True, exist_ok=True)
        serialization = format or _rdf_format(output)
        self.graph.serialize(destination=str(output), format=serialization)
        return output


@dataclass
class SyntheticOntology:
    """Synthetic ontology graph with an explicit guarantee profile."""

    graph: Any
    shapes_graph: Any | None
    profile: dict[str, Any]

    def export(self, path: str | Path, *, format: str | None = None) -> Path:
        output = Path(path)
        output.parent.mkdir(parents=True, exist_ok=True)
        self.graph.serialize(destination=str(output), format=format or _rdf_format(output))
        return output

    def validate(self) -> dict[str, Any]:
        rdflib = _rdflib()
        malformed = [
            str(subject)
            for subject in self.graph.subjects(rdflib.RDF.type, rdflib.OWL.Class)
            if not isinstance(subject, rdflib.term.URIRef)
        ]
        return {
            "passed": not malformed,
            "syntax": "valid RDF graph",
            "logical_consistency": self.profile.get("logical_consistency", "not evaluated"),
            "owl_profile": self.profile.get("owl_profile", "documented subset"),
            "class_count": len(set(self.graph.subjects(rdflib.RDF.type, rdflib.OWL.Class))),
            "triple_count": len(self.graph),
            "errors": malformed,
        }


def generate_from_ontology(
    ontology: str | Path,
    entities: dict[str, int],
    *,
    shapes: str | Path | None = None,
    outputs: list[str] | tuple[str, ...] = ("rdf",),
    seed: int | None = None,
) -> OntologyGenerationResult:
    """Generate instances for named classes and supported property declarations.

    This is not a complete OWL reasoner.  Explicit class, datatype-property,
    object-property, domain, and range declarations are used. SHACL validation,
    when requested, is independent and closed-world.
    """

    rdflib = _rdflib()
    graph = rdflib.Graph()
    graph.parse(str(ontology), format=_rdf_format(Path(ontology)))
    shapes_graph = None
    if shapes is not None:
        shapes_graph = rdflib.Graph()
        shapes_graph.parse(str(shapes), format=_rdf_format(Path(shapes)))
    classes = {
        _local_name(subject): subject
        for subject in graph.subjects(rdflib.RDF.type, rdflib.OWL.Class)
    }
    missing = sorted(set(entities) - set(classes))
    if missing:
        raise ValueError("Ontology classes were not found: " + ", ".join(missing))
    datatype_properties: dict[str, list[tuple[Any, Any]]] = {}
    object_properties: list[tuple[Any, Any, Any]] = []
    for prop in graph.subjects(rdflib.RDF.type, rdflib.OWL.DatatypeProperty):
        for domain in graph.objects(prop, rdflib.RDFS.domain):
            ranges = list(graph.objects(prop, rdflib.RDFS.range)) or [rdflib.XSD.string]
            datatype_properties.setdefault(_local_name(domain), []).append((prop, ranges[0]))
    for prop in graph.subjects(rdflib.RDF.type, rdflib.OWL.ObjectProperty):
        for domain in graph.objects(prop, rdflib.RDFS.domain):
            for range_value in graph.objects(prop, rdflib.RDFS.range):
                object_properties.append((prop, domain, range_value))
    output_graph = rdflib.Graph()
    for prefix, namespace in graph.namespaces():
        output_graph.bind(prefix, namespace)
    frames: dict[str, pd.DataFrame] = {}
    iri_registry: dict[str, list[Any]] = {}
    namespace = _ontology_namespace(graph)
    for _class_index, (class_name, count) in enumerate(entities.items()):
        class_iri = classes[class_name]
        records: list[dict[str, Any]] = []
        iris: list[Any] = []
        for index in range(int(count)):
            subject = rdflib.URIRef(f"{namespace}{class_name}/{index + 1:06d}")
            iris.append(subject)
            output_graph.add((subject, rdflib.RDF.type, class_iri))
            record: dict[str, Any] = {"iri": str(subject)}
            for prop_index, (prop, dtype) in enumerate(datatype_properties.get(class_name, [])):
                value = _literal_value(rdflib, dtype, class_name, prop, index, seed, prop_index)
                output_graph.add((subject, prop, value))
                record[_local_name(prop)] = value.toPython()
            records.append(record)
        iri_registry[class_name] = iris
        frames[class_name] = pd.DataFrame(records)
    for prop, domain, range_value in object_properties:
        source_name = _local_name(domain)
        target_name = _local_name(range_value)
        sources = iri_registry.get(source_name, [])
        targets = iri_registry.get(target_name, [])
        if not targets:
            continue
        for index, source in enumerate(sources):
            output_graph.add((source, prop, targets[index % len(targets)]))
    requested = {item.lower() for item in outputs}
    if not requested <= {"rdf", "pandas"}:
        raise ValueError("Ontology outputs currently support 'rdf' and 'pandas'.")
    unsupported = _unsupported_owl_constructs(graph, rdflib)
    return OntologyGenerationResult(output_graph, frames, shapes_graph, tuple(unsupported))


def generate_synthetic_ontology(
    classes: int = 10,
    object_properties: int = 10,
    datatype_properties: int = 10,
    hierarchy_depth: int = 3,
    relationship_density: str = "medium",
    consistency_profile: str = "satisfiable",
    seed: int | None = None,
    *,
    namespace: str = "https://greatdatalabs.example/synthetic-ontology/",
    generate_shapes: bool = True,
) -> SyntheticOntology:
    """Generate deterministic RDF/OWL structure for semantic-tool testing."""

    if min(classes, object_properties, datatype_properties) < 0:
        raise ValueError("Ontology counts must be non-negative.")
    if classes == 0 and (object_properties or datatype_properties):
        raise ValueError("Properties require at least one class.")
    if hierarchy_depth < 1:
        raise ValueError("hierarchy_depth must be at least 1.")
    if consistency_profile not in {"satisfiable", "controlled-inconsistency"}:
        raise ValueError("consistency_profile must be satisfiable or controlled-inconsistency.")
    rdflib = _rdflib()
    graph = rdflib.Graph()
    ns = rdflib.Namespace(namespace)
    graph.bind("syn", ns)
    class_iris = [ns[f"Class{index + 1:04d}"] for index in range(classes)]
    for index, class_iri in enumerate(class_iris):
        graph.add((class_iri, rdflib.RDF.type, rdflib.OWL.Class))
        if index:
            level_parent = max(0, index - max(1, classes // hierarchy_depth))
            graph.add((class_iri, rdflib.RDFS.subClassOf, class_iris[level_parent]))
    density_stride = {"low": 3, "medium": 2, "high": 1}.get(relationship_density)
    if density_stride is None:
        raise ValueError("relationship_density must be low, medium, or high.")
    for index in range(object_properties):
        prop = ns[f"objectProperty{index + 1:04d}"]
        graph.add((prop, rdflib.RDF.type, rdflib.OWL.ObjectProperty))
        graph.add((prop, rdflib.RDFS.domain, class_iris[index % classes]))
        graph.add((prop, rdflib.RDFS.range, class_iris[(index * density_stride + 1) % classes]))
    datatypes = [rdflib.XSD.string, rdflib.XSD.integer, rdflib.XSD.decimal, rdflib.XSD.dateTime]
    for index in range(datatype_properties):
        prop = ns[f"datatypeProperty{index + 1:04d}"]
        graph.add((prop, rdflib.RDF.type, rdflib.OWL.DatatypeProperty))
        graph.add((prop, rdflib.RDFS.domain, class_iris[index % classes]))
        graph.add((prop, rdflib.RDFS.range, datatypes[index % len(datatypes)]))
    if consistency_profile == "controlled-inconsistency" and len(class_iris) >= 2:
        graph.add((class_iris[0], rdflib.OWL.disjointWith, class_iris[1]))
        graph.add((class_iris[0], rdflib.OWL.equivalentClass, class_iris[1]))
    shapes_graph = (
        _synthetic_shapes(rdflib, ns, class_iris, datatype_properties) if generate_shapes else None
    )
    return SyntheticOntology(
        graph=graph,
        shapes_graph=shapes_graph,
        profile={
            "seed": seed,
            "relationship_density": relationship_density,
            "requested_consistency_profile": consistency_profile,
            "logical_consistency": (
                "intentionally inconsistent subset"
                if consistency_profile == "controlled-inconsistency"
                else "structurally satisfiable subset; no complete OWL reasoning performed"
            ),
            "owl_profile": "RDF/OWL declaration subset",
            "synthetic": True,
        },
    )


def rdf_from_frames(
    frames: dict[str, pd.DataFrame],
    contract: MultiModelContract,
) -> Any:
    """Project canonical entity frames into RDF while preserving logical IDs."""

    rdflib = _rdflib()
    graph = rdflib.Graph()
    namespace = rdflib.Namespace(contract.namespace.rstrip("/") + "/")
    graph.bind("gg", namespace)
    iri_lookup: dict[tuple[str, str], Any] = {}
    for entity_name, entity in contract.entities.items():
        class_iri = namespace[f"class/{entity_name}"]
        graph.add((class_iri, rdflib.RDF.type, rdflib.OWL.Class))
        for row in frames[entity_name].to_dict(orient="records"):
            logical_id = str(row[entity.id_attribute])
            subject = namespace[f"{entity_name}/{logical_id}"]
            iri_lookup[(entity_name, logical_id)] = subject
            graph.add((subject, rdflib.RDF.type, class_iri))
            for key, value in row.items():
                if value is None or pd.isna(value):
                    continue
                graph.add((subject, namespace[f"property/{key}"], rdflib.Literal(value)))
    for relationship in contract.relationships:
        source_entity = contract.entities[relationship.source_entity]
        target_entity = contract.entities[relationship.target_entity]
        target_lookup = {
            str(row[relationship.target_attribute]): iri_lookup[
                (relationship.target_entity, str(row[target_entity.id_attribute]))
            ]
            for row in frames[relationship.target_entity].to_dict(orient="records")
        }
        for row in frames[relationship.source_entity].to_dict(orient="records"):
            source = iri_lookup[(relationship.source_entity, str(row[source_entity.id_attribute]))]
            target = target_lookup.get(str(row[relationship.source_attribute]))
            if target is not None:
                graph.add((source, namespace[f"relationship/{relationship.name}"], target))
    return graph


def _rdflib() -> Any:
    try:
        import rdflib

        return rdflib
    except ImportError as exc:  # pragma: no cover - optional dependency
        raise RuntimeError(
            'Ontology support requires RDFLib. Install with: pip install "great-generator[ontology]"'
        ) from exc


def _literal_value(
    rdflib: Any,
    dtype: Any,
    class_name: str,
    prop: Any,
    index: int,
    seed: int | None,
    prop_index: int,
) -> Any:
    if dtype == rdflib.XSD.integer:
        return rdflib.Literal(index + prop_index + 1, datatype=dtype)
    if dtype == rdflib.XSD.decimal:
        return rdflib.Literal(Decimal(str(round((index + 1) * 1.25, 2))), datatype=dtype)
    if dtype in {rdflib.XSD.double, rdflib.XSD.float}:
        return rdflib.Literal(round((index + 1) * 1.25, 2), datatype=dtype)
    if dtype in {rdflib.XSD.date, rdflib.XSD.dateTime}:
        value = f"2026-01-{(index % 28) + 1:02d}"
        if dtype == rdflib.XSD.dateTime:
            value += "T00:00:00Z"
        return rdflib.Literal(value, datatype=dtype)
    value = f"{class_name}_{_local_name(prop)}_{index + 1}"
    return rdflib.Literal(value, datatype=dtype or rdflib.XSD.string)


def _synthetic_shapes(rdflib: Any, ns: Any, classes: list[Any], count: int) -> Any:
    graph = rdflib.Graph()
    sh = rdflib.Namespace("http://www.w3.org/ns/shacl#")
    graph.bind("sh", sh)
    for index, class_iri in enumerate(classes):
        shape = ns[f"Class{index + 1:04d}Shape"]
        graph.add((shape, rdflib.RDF.type, sh.NodeShape))
        graph.add((shape, sh.targetClass, class_iri))
        if count:
            property_node = rdflib.BNode()
            graph.add((shape, sh.property, property_node))
            graph.add((property_node, sh.path, ns[f"datatypeProperty{(index % count) + 1:04d}"]))
            graph.add((property_node, sh.minCount, rdflib.Literal(0)))
    return graph


def _unsupported_owl_constructs(graph: Any, rdflib: Any) -> list[str]:
    predicates = {
        rdflib.OWL.unionOf: "owl:unionOf",
        rdflib.OWL.intersectionOf: "owl:intersectionOf",
        rdflib.OWL.complementOf: "owl:complementOf",
        rdflib.OWL.propertyChainAxiom: "owl:propertyChainAxiom",
    }
    return sorted(
        label
        for predicate, label in predicates.items()
        if any(graph.triples((None, predicate, None)))
    )


def _ontology_namespace(graph: Any) -> str:
    for prefix, namespace in graph.namespaces():
        if prefix not in {"rdf", "rdfs", "owl", "xsd", "xml"}:
            return str(namespace).rstrip("/#") + "/instance/"
    return "https://greatdatalabs.example/generated/"


def _local_name(value: Any) -> str:
    text = str(value)
    return text.rsplit("#", 1)[-1].rsplit("/", 1)[-1]


def _rdf_format(path: Path) -> str:
    suffix = path.suffix.lower()
    return {
        ".ttl": "turtle",
        ".rdf": "xml",
        ".xml": "xml",
        ".jsonld": "json-ld",
        ".json": "json-ld",
        ".nt": "nt",
    }.get(suffix, "turtle")
