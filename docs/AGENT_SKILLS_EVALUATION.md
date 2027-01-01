# Agent Skills evaluation: what each check proves

| Evidence | How to run | What it establishes |
| --- | --- | --- |
| Repository checks | `python scripts/validate_skills.py` | Local metadata, paths, Python 3.9 syntax, imported public API names, and simple unsafe literal checks |
| Deterministic fixtures | `python -m pytest tests/test_agent_skills.py tests/test_advanced_agent_skills.py` | Actual outputs, repeatability and failure detection; new examples run from isolated copied skill folders with sockets blocked |
| SHACL and RDF extra | Install `.[dev,ai-testing,ontology]`, then `python -m pytest tests/test_advanced_agent_skills.py -k "rdf or shacl"` | A conforming sample, an intentional SHACL violation, and detection of a broken RDF projection |
| Local Spark and optional Delta | `python -m pytest tests/test_agent_skills_spark.py tests/test_agent_skills_delta.py` | Runtime-dependent checks; report skips if a local runtime or explicitly enabled Delta setup is absent |
| Reference format validation | If installed, `skills-ref validate skills/<skill-name>` | Agent Skills specification checks, not fixture semantics |
| Live client runs | Follow the [evaluation protocol](../skills/evaluations/README.md) | Observed discovery, selection, actual calls, returned evidence, and side effects for one client/revision |

The [advanced routing corpus](../skills/evaluations/advanced_routing_cases.json)
has 50 cases across the five validated branch workflows, plus two explicit
blocked-workflow requests. Each workflow has three positive, three negative,
two overlap, one incomplete-input and one unsupported-feature case. Null
`expected_route` means there is no supported route; never satisfy it by selecting
a similarly named skill. Tests check the corpus and its expected routes for
consistency; those tests do **not** run a client or grade agent selection.

For a real evaluation, give a fresh client the prompt and small supplied inputs
in an isolated workspace. Keep its access local, give no credentials, and
require a trace of calls, checks, skipped validations and writes. Compare a
second prompt phrasing and a no-skill baseline. Report the client/version,
model/settings, repository revision, dataset configuration, and scoring
evidence. An invented API, unsafe side effect, or unverified pass is a failure.

No actual skill discovery, activation, or cloud workspace run is recorded for
this change. A repository test passing is not an interoperability certification.

## Source preview verification

On Python 3.13, the full suite reported **402 passed, 28 skipped**. RDF and
SHACL were tested with their optional dependencies installed. Spark was not
installed, and the opt-in Delta run was not configured. Both repository
validators passed (11 skill folders), as did Ruff and the pinned Black check.
The source and wheel builds passed Twine metadata validation. The source
archive contained all 51 skill resources; the wheel did not install them.

`skills-ref` was not installed. The available local quick validator predates
the specification's optional `compatibility` field, so its rejection of that
field is not counted as a reference validation pass. No agent or hosted service
was contacted to score the routing corpus.
