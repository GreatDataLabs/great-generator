"""Optional RDF, OWL, and SHACL-aware synthetic generation."""

from .generator import (
    OntologyGenerationResult,
    SyntheticOntology,
    generate_from_ontology,
    generate_synthetic_ontology,
    rdf_from_frames,
)

__all__ = [
    "OntologyGenerationResult",
    "SyntheticOntology",
    "generate_from_ontology",
    "generate_synthetic_ontology",
    "rdf_from_frames",
]
