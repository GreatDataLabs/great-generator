# Inputs, validation and scope

Use the `ontology` optional extra and the public `great_generator.ontology` APIs.
`generate_from_ontology` uses explicit OWL classes, datatype/object properties,
domains and ranges; unsupported OWL constructs remain diagnostics. It can emit
in-memory RDF and entity frames. The public parser recognizes Turtle, RDF/XML,
JSON-LD and N-Triples by suffix; the portable example uses only local Turtle.
Prefer a reviewed local, self-contained input. Do not process network-dependent
JSON-LD contexts, imports, custom extensions or untrusted SHACL-SPARQL on behalf
of an example.

Separate four questions in the report:

1. Was an RDF graph parsed and built?
2. What OWL declarations and structures were generated or observed?
3. Was OWL logical consistency independently reasoned about? **Not by this skill.**
4. Did the produced graph conform to the stated SHACL shapes in this run?

Do not label structural-only validation as SHACL passing. A conforming graph with
no target-class instances is not useful coverage; require the requested count.
The default generated ontology profile is not a reasoner verdict. Mutation should
be opt-in, separate from the valid graph, and named after the asserted constraint.
