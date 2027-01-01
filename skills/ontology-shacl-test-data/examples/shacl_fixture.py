"""Validate a self-contained Turtle fixture and an optional isolated violation."""

from __future__ import annotations

import argparse
import json
from dataclasses import replace
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path

from great_generator import __version__
from great_generator.ontology import generate_from_ontology, generate_synthetic_ontology

VOCABULARY = "https://example.invalid/skill/customer#"


def run_example(seed=7, *, negative=False):
    from rdflib import Graph, URIRef

    ontology = Path(__file__).with_name("customer.ttl")
    shapes = Path(__file__).with_name("customer-shapes.ttl")
    instances = generate_from_ontology(
        ontology, {"Customer": 4}, shapes=shapes, outputs=("rdf", "pandas"), seed=seed
    )
    conforming = instances.validate()
    assert conforming["validation"] == "shacl" and conforming["passed"], conforming
    assert conforming["entity_counts"] == {"Customer": 4}
    assert not conforming["unsupported"], conforming
    structure = generate_synthetic_ontology(
        classes=5, object_properties=2, datatype_properties=2, seed=seed
    ).validate()
    assert structure["passed"] and structure["class_count"] == 5
    rejection = None
    if negative:
        predicate = URIRef(VOCABULARY + "customerLabel")
        first = sorted(
            instances.graph.triples((None, predicate, None)), key=lambda row: str(row[0])
        )[0]
        changed = Graph()
        for triple in instances.graph:
            if triple != first:
                changed.add(triple)
        rejection = replace(instances, graph=changed).validate()
        assert not rejection["passed"] and rejection["validation"] == "shacl"
        assert "MinCountConstraintComponent" in rejection["report_text"]
        assert first in instances.graph
    return {
        "conformance": conforming,
        "synthetic_structure": structure,
        "negative": rejection,
        "owl_logical_consistency": "not evaluated",
        "seed": seed,
        "engine": "rdflib",
        "input_sha256": {
            item.name: sha256(item.read_bytes()).hexdigest() for item in (ontology, shapes)
        },
        "great_generator_version": __version__,
        "skill_version": "1.0",
        "dependencies": {"rdflib": version("rdflib"), "pyshacl": version("pyshacl")},
        "artifact_paths": [],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--negative", action="store_true")
    print(json.dumps(run_example(negative=parser.parse_args().negative), indent=2))
