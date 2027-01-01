# Offline retail refund environment

```python
from great_generator.ai_testing import generate_agent_test_environment

environment = generate_agent_test_environment(cases=28, seed=42)
case = next(case for case in environment.cases if case["scenario_type"] == "timeout_retry")
session = environment.session(case["scenario_id"])
checkpoint = session.snapshot()

for call in case["calls"]:
    print(session.call(call["tool"], call["arguments"])["status"])
# timeout, refunded
assert session.validate_state()["passed"]
assert list(session.state_diff()) == ["refunds"]
run = {"events": session.events(), "final_state": session.get_state()}
assert environment.evaluate({case["scenario_id"]: run})["passed"] == 1
session.restore(checkpoint)
assert not session.get_state()["refunds"]
session.reset()
```

- Data origin: `generate_relational` creates customers, orders, payments and
  items. The case planner binds a payment and item per order, builds two-order
  states and overlays scenario-specific status, age, and existing refunds.
- Configuration: either no contract, an explicit local JSON file, or a mapping
  with `as_of` (ISO date) and `policy` overrides for `window_days`,
  `max_amount_cents` and `approval_above_cents`. The values are fictional.
- Tool catalog: `environment.tools` returns data-only input/output schemas.
  Roles and approvals are trusted fixture context, not tool arguments.
- State: each session owns its initial snapshot, can reset or restore only its
  own checkpoints, logs a logical clock and state hashes, and limits calls to
  32. Reports compare all observations with deterministic case expectations.
- Scenarios: 14 families including successful and denied requests, invalid
  arguments, expired and unknown orders, unsettled payment, maximums, approval,
  duplicate retries, simulated timeouts and rollback. The default has 28 cases.

The timeout does not sleep and the rollback case never commits its candidate
write. Calls are serialized. Concurrent updates, external runtime isolation,
generic failure profiles and policies supplied as executable rules are not
supported. Run `environment.validate()` for an offline reference run or
`environment.export("retail-fixtures")` for cases, tool schemas, policy,
provenance and coverage.
