# AI testing prior art and differentiation

This is a scoped primary-source review, not an exhaustive survey or an originality
claim. A blank capability in a project's cited documentation is not evidence that
the capability cannot be implemented there.

| System | Documented emphasis | Overlap and integration boundary |
| --- | --- | --- |
| [Ragas](https://docs.ragas.io/en/stable/) | RAG, workflow and agent datasets and evaluation metrics | Useful downstream for retrieval and answer evaluation; do not treat a generated answer as evidence without an oracle. |
| [DeepEval](https://deepeval.com/docs/getting-started) | Test cases, trajectory and component metrics, CI | Downstream scoring and regression runner; contract witnesses can be supplied without adding an evaluator dependency. |
| [NVIDIA NeMo Data Designer](https://docs.nvidia.com/nemo/datadesigner/concepts/columns) | Synthetic structured columns, sampling, model providers, rules and validation | Direct overlap in synthetic generation; compare a constrained witness workflow, not generic generation or model throughput. |
| [Promptfoo](https://www.promptfoo.dev/docs/configuration/expected-outputs/) | Provider evaluation with assertions, including structured outputs and tool calls | A runner can check exported fixtures, but an assertion catalog and a seeded relational world are different layers. |
| [τ-Bench / τ²-Bench](https://github.com/sierra-research/tau2-bench) | Simulated domains, tools, user/agent interaction and task evaluation | Closest baseline for stateful retail tasks, policy rules and final-world-state checking. This project does not claim to originate those techniques. |
| [BFCL](https://gorilla.cs.berkeley.edu/leaderboard.html) | Function selection/arguments, multi-turn cases and agentic benchmark tasks | Direct overlap in tool-use fixtures; BFCL's scoring and datasets are not replaced by schema witnesses. |
| [LangSmith](https://docs.langchain.com/langsmith/evaluation) and [LangGraph](https://docs.langchain.com/oss/python/langgraph/overview) | Evaluation datasets and traces; stateful graphs, persistence and orchestration | Potential consumers of test data. Great Generator neither runs model traces by default nor orchestrates unrelated agents. |
| [Why Do Multi-Agent LLM Systems Fail?](https://arxiv.org/abs/2503.13657) | Empirical failure taxonomy for specifications, alignment and verification | Use as a scenario design input, not as proof that a simulator detects these failures. |

The relevant dimensions are state snapshots, mock tools, schema and call checks,
authorization, failure scheduling, independent final-state oracles,
reproducibility, and ecosystem-neutral data reuse. τ²-Bench already covers several
of these together. Determinism in this project applies to the supported
fixtures and single-threaded simulator, not to a hosted model run.

**Testable hypothesis:** reusable enterprise contracts that generate related
records, then bind tool arguments and case oracles to those same records, may
improve defect detection per fixture compared with manual or random selection.
To test it, freeze the contract, fault set and case budget, keep a held-out fault
set, then report detected and missed faults, preparation effort and repeated-run
variance. Do not turn a successful local example into a comparative claim.
