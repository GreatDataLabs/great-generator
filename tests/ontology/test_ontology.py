from __future__ import annotations

import importlib.util

import pytest

from great_generator.ontology import generate_from_ontology, generate_synthetic_ontology

pytestmark = pytest.mark.skipif(
    importlib.util.find_spec("rdflib") is None,
    reason="RDFLib is an optional ontology dependency",
)


def test_generate_synthetic_ontology_is_deterministic_and_structurally_valid():
    left = generate_synthetic_ontology(
        classes=12,
        object_properties=8,
        datatype_properties=10,
        hierarchy_depth=3,
        seed=42,
    )
    right = generate_synthetic_ontology(
        classes=12,
        object_properties=8,
        datatype_properties=10,
        hierarchy_depth=3,
        seed=42,
    )

    assert set(left.graph) == set(right.graph)
    assert left.validate()["passed"] is True
    assert left.validate()["class_count"] == 12


def test_generate_instances_from_explicit_ontology(tmp_path):
    ontology_path = tmp_path / "retail.ttl"
    ontology_path.write_text(
        """
        @prefix ex: <https://example.org/retail#> .
        @prefix owl: <http://www.w3.org/2002/07/owl#> .
        @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
        @prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
        ex:Customer a owl:Class .
        ex:Order a owl:Class .
        ex:customerName a owl:DatatypeProperty ; rdfs:domain ex:Customer ; rdfs:range xsd:string .
        ex:orderAmount a owl:DatatypeProperty ; rdfs:domain ex:Order ; rdfs:range xsd:decimal .
        """,
        encoding="utf-8",
    )

    result = generate_from_ontology(ontology_path, entities={"Customer": 5}, seed=7)

    assert len(result.entities["Customer"]) == 5
    assert len(result.graph) == 10
    assert result.validate()["passed"] is True


def test_generate_from_ontology_runs_independent_shacl_validation(tmp_path):
    ontology_path = tmp_path / "retail.ttl"
    ontology_path.write_text(
        """
        @prefix ex: <https://example.org/retail#> .
        @prefix owl: <http://www.w3.org/2002/07/owl#> .
        @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
        @prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
        ex:Customer a owl:Class .
        ex:Order a owl:Class .
        ex:customerName a owl:DatatypeProperty ; rdfs:domain ex:Customer ; rdfs:range xsd:string .
        ex:orderAmount a owl:DatatypeProperty ; rdfs:domain ex:Order ; rdfs:range xsd:decimal .
        """,
        encoding="utf-8",
    )
    shapes_path = tmp_path / "retail-shapes.ttl"
    shapes_path.write_text(
        """
        @prefix ex: <https://example.org/retail#> .
        @prefix sh: <http://www.w3.org/ns/shacl#> .
        @prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
        ex:CustomerShape a sh:NodeShape ;
            sh:targetClass ex:Customer ;
            sh:property [
                sh:path ex:customerName ;
                sh:minCount 1 ;
                sh:datatype xsd:string
            ] .
        ex:OrderShape a sh:NodeShape ;
            sh:targetClass ex:Order ;
            sh:property [
                sh:path ex:orderAmount ;
                sh:minCount 1 ;
                sh:datatype xsd:decimal
            ] .
        """,
        encoding="utf-8",
    )

    result = generate_from_ontology(
        ontology_path,
        entities={"Customer": 4, "Order": 6},
        shapes=shapes_path,
        seed=10,
    )

    report = result.validate()
    assert report["validation"] == "shacl"
    assert report["passed"] is True
    assert report["report_triples"] > 0
