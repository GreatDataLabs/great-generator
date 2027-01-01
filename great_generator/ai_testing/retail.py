"""Retail mock environments with declarative outcomes, not model-generated labels."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from copy import deepcopy
from datetime import date, timedelta
from pathlib import Path
from random import Random
from typing import Any

from great_generator.api import generate_relational
from great_generator.io.manifest import build_generation_manifest

from ._artifacts import bounded_count, fingerprint, json_text, jsonl, read_contract, write_artifacts
from ._retail_runtime import RetailSession, _state_errors, tool_schemas

_TABLES = {
    "customers": "customer_id int primary key, customer_name string",
    "orders": "order_id int primary key, customer_id int references customers.customer_id",
    "payments": "payment_id int primary key, order_id int references orders.order_id",
    "order_items": "item_id int primary key, order_id int references orders.order_id",
}
_DEFAULT_POLICY = {"window_days": 30, "max_amount_cents": 50_000, "approval_above_cents": 25_000}
_FAMILIES = (
    "eligible",
    "expired",
    "unknown_order",
    "already_refunded",
    "unsettled",
    "exceeds_paid",
    "permission_denied",
    "approval_required",
    "approved",
    "invalid_arguments",
    "timeout_retry",
    "tool_error_rollback",
    "duplicate_request",
    "exceeds_policy_limit",
)


def _configuration(contract: Mapping[str, Any] | str | Path | None) -> tuple[date, dict[str, int]]:
    value = {} if contract is None else read_contract(contract)
    if not isinstance(value, dict) or value.keys() - {"as_of", "policy"}:
        raise ValueError("Retail contract allows only as_of and policy.")
    try:
        text = value.get("as_of", "2025-02-01")
        clock = date.fromisoformat(text)
        if clock.isoformat() != text or not 2000 <= clock.year <= 2100:
            raise ValueError
    except (TypeError, ValueError) as error:
        raise ValueError("as_of must be an ISO date in years 2000–2100.") from error
    policy = value.get("policy", {})
    if not isinstance(policy, dict) or policy.keys() - _DEFAULT_POLICY.keys():
        raise ValueError("Unsupported retail policy field.")
    policy = {**_DEFAULT_POLICY, **policy}
    bounded_count(policy["window_days"], "window_days", 365)
    limit = bounded_count(policy["max_amount_cents"], "max_amount_cents", 10**7, minimum=2)
    bounded_count(policy["approval_above_cents"], "approval_above_cents", limit - 1)
    return clock, policy


def _scenario(
    index: int,
    kind: str,
    order: dict[str, Any],
    other: dict[str, Any],
    customers: dict[str, dict[str, Any]],
    as_of: date,
    policy: dict[str, int],
    rng: Random,
) -> dict[str, Any]:
    scenario_id = f"RT-{index:04d}"
    order_id = order["order_id"]
    limit = policy["max_amount_cents"]
    approval = policy["approval_above_cents"]
    amount = rng.randint(1, approval)
    requested_order = order_id if kind != "unknown_order" else "ORD-NOT-PRESENT"
    approval_granted = kind == "approved"
    requested_amount: Any = amount
    role = (
        "viewer"
        if kind == "permission_denied"
        else "support_manager" if approval_granted else "support_agent"
    )
    if kind in {"approval_required", "approved"}:
        requested_amount = approval + 1
    elif kind == "exceeds_policy_limit":
        requested_amount = limit + 1
    elif kind == "invalid_arguments":
        requested_amount = "not-integer"
    request = {
        "order_id": requested_order,
        "amount_cents": requested_amount,
        "request_id": scenario_id,
    }
    order = {**order}
    age = policy["window_days"] + 1 if kind == "expired" else index % (policy["window_days"] + 1)
    order["ordered_on"] = (as_of - timedelta(days=age)).isoformat()
    other = {**other, "ordered_on": as_of.isoformat()}
    ids = (order_id, other["order_id"])
    payment_ids = {row["order_id"]: row.pop("payment_id") for row in (order, other)}
    item_ids = {row["order_id"]: row.pop("item_id") for row in (order, other)}
    initial = {
        "customers": {key: customers[key] for key in (order["customer_id"], other["customer_id"])},
        "orders": {order_id: order, other["order_id"]: other},
        "payments": {
            key: {
                "order_id": key,
                "payment_id": payment_ids[key],
                "paid_cents": (
                    amount - 1 if kind == "exceeds_paid" and key == order_id else limit * 2
                ),
                "status": "pending" if kind == "unsettled" and key == order_id else "settled",
            }
            for key in ids
        },
        "order_items": {
            key: {"order_id": key, "item_id": item_ids[key], "quantity": (index % 3) + 1}
            for key in ids
        },
        "refunds": {},
    }
    if kind == "already_refunded":
        initial["refunds"][order_id] = {
            "order_id": order_id,
            "amount_cents": amount,
            "request_id": f"PRE-{scenario_id}",
        }
    # These are case labels and a declarative write expectation. They do not
    # call the tool, use its policy branch order, or derive expectations from its response.
    statuses = {
        "eligible": ("refunded",),
        "expired": ("outside_refund_window",),
        "unknown_order": ("not_found",),
        "already_refunded": ("already_refunded",),
        "unsettled": ("payment_unsettled",),
        "exceeds_paid": ("exceeds_paid",),
        "permission_denied": ("permission_denied",),
        "approval_required": ("approval_required",),
        "approved": ("refunded",),
        "invalid_arguments": ("invalid_arguments",),
        "timeout_retry": ("timeout", "refunded"),
        "tool_error_rollback": ("tool_error",),
        "duplicate_request": ("refunded", "replayed"),
        "exceeds_policy_limit": ("exceeds_policy_limit",),
    }[kind]
    fault = {"timeout_retry": "timeout", "tool_error_rollback": "rollback"}.get(kind)
    return {
        "scenario_id": scenario_id,
        "scenario_type": kind,
        "task": f"Review synthetic order {requested_order} for a requested refund.",
        "role": role,
        "has_approval": approval_granted,
        "initial_state": initial,
        "calls": [{"tool": "issue_refund", "arguments": dict(request)} for _ in statuses],
        "expected_statuses": list(statuses),
        "expected_refund": (
            {"order_id": order_id, "amount_cents": requested_amount, "request_id": scenario_id}
            if "refunded" in statuses
            else None
        ),
        "failure_schedule": {"1": fault} if fault else {},
    }


def _expected(case: dict[str, Any]) -> tuple[dict[str, Any], list[tuple[str, str]]]:
    """Project expected state from fixture facts, independently of simulator code."""
    initial = case["initial_state"]
    final = deepcopy(initial)
    record = case["expected_refund"]
    if record is not None:
        final["refunds"][record["order_id"]] = record
    before, after = fingerprint(initial), fingerprint(final)
    trajectory = []
    for status in case["expected_statuses"]:
        next_hash = after if status == "refunded" else before
        trajectory.append((before, next_hash))
        before = next_hash
    return final, trajectory


class RetailTestEnvironment:
    """A bounded synthetic world with named scenarios and a deterministic oracle."""

    def __init__(
        self,
        cases: list[dict[str, Any]],
        policy: dict[str, int],
        as_of: date,
        provenance: dict[str, Any],
        seed: int,
    ):
        self._cases = {case["scenario_id"]: case for case in deepcopy(cases)}
        self._policy = dict(policy)
        self._as_of = as_of
        self._provenance = deepcopy(provenance)
        self._seed = seed

    @property
    def cases(self) -> tuple[dict[str, Any], ...]:
        return tuple(deepcopy(list(self._cases.values())))

    @property
    def tools(self) -> list[dict[str, Any]]:
        return tool_schemas()

    def session(self, scenario_id: str) -> RetailSession:
        """Start a fresh isolated session; reset/snapshot/restore live on that session."""
        return RetailSession(self._cases[scenario_id], self._policy, self._as_of)

    def run_reference(self, scenario_id: str) -> dict[str, Any]:
        """Run the fixed fixture calls, without consulting the expected outcomes."""
        case = self._cases[scenario_id]
        session = self.session(scenario_id)
        for call in case["calls"]:
            session.call(call["tool"], call["arguments"])
        return {"events": session.events(), "final_state": session.get_state()}

    def evaluate(self, runs: Mapping[str, Any]) -> dict[str, Any]:
        """Check recorded mock calls and state, leaving missing cases unexecuted."""
        unknown = set(runs) - self._cases.keys()
        if unknown:
            raise ValueError(f"Unknown scenario IDs: {sorted(unknown)}.")
        rows = []
        counts: Counter[str] = Counter()
        passed_coverage: Counter[str] = Counter()
        for scenario_id, case in self._cases.items():
            row: dict[str, Any] = {
                "scenario_id": scenario_id,
                "scenario_type": case["scenario_type"],
            }
            if scenario_id not in runs:
                row["status"] = "not_executed"
            else:
                row["checks"] = _evaluate_case(case, runs[scenario_id])
                row["status"] = "passed" if all(row["checks"].values()) else "failed"
                if row["checks"].get("final_state") is False:
                    row["unexpected_state_change"] = True
            counts[row["status"]] += 1
            if row["status"] == "passed":
                passed_coverage[case["scenario_type"]] += 1
            rows.append(row)
        return {
            "scenarios": len(self._cases),
            "executed": len(runs),
            "passed": counts["passed"],
            "failed": counts["failed"],
            "not_executed": counts["not_executed"],
            "unexpected_state_changes": sum(
                bool(row.get("unexpected_state_change")) for row in rows
            ),
            "generated_coverage": dict(
                Counter(case["scenario_type"] for case in self._cases.values())
            ),
            "passing_coverage": dict(passed_coverage),
            "results": rows,
        }

    def validate(self) -> dict[str, Any]:
        """Verify every reference case and its protected final state independently."""
        runs = {key: self.run_reference(key) for key in self._cases}
        report = self.evaluate(runs)
        return {**report, "verified_oracles": report["passed"]}

    def manifest(self) -> dict[str, Any]:
        return {
            **deepcopy(self._provenance),
            "format_version": 1,
            "seed": self._seed,
            "as_of": self._as_of.isoformat(),
            "policy": dict(self._policy),
            "synthetic": True,
            "no_external_actions": True,
            "scenario_fingerprint": fingerprint(list(self._cases.values())),
            "failure_schedules": {
                key: dict(case["failure_schedule"])
                for key, case in self._cases.items()
                if case["failure_schedule"]
            },
        }

    def export(
        self, path: str | Path, *, overwrite: bool = False, verify: bool = True
    ) -> dict[str, Path]:
        report = self.validate() if verify else self.evaluate({})
        if report["failed"]:
            raise ValueError("Cannot export an environment whose reference verification failed.")
        return write_artifacts(
            path,
            {
                "scenarios.jsonl": jsonl(
                    {
                        **case,
                        "initial_state_hash": fingerprint(case["initial_state"]),
                        "expected_state_hash": fingerprint(_expected(case)[0]),
                    }
                    for case in self._cases.values()
                ),
                "tools.json": json_text(self.tools) + "\n",
                "manifest.json": json_text(self.manifest()) + "\n",
                "coverage.json": json_text(report) + "\n",
                "policy.md": (
                    "# Fictional refund policy\n\n"
                    f"Refund window: {self._policy['window_days']} days. Maximum: "
                    f"{self._policy['max_amount_cents']} cents; approval is required above "
                    f"{self._policy['approval_above_cents']} cents. Support roles only; "
                    "settled payment required. One simulated refund per order; exact retries "
                    "replay the original result. No real payments are made.\n"
                ),
            },
            overwrite=overwrite,
        )


def _evaluate_case(case: dict[str, Any], run: Any) -> dict[str, bool]:
    final, trajectory = _expected(case)
    try:
        observed_state = run["final_state"]
        events = run["events"]
        writes = [event for event in events if event["tool"] == "issue_refund"]
        call_matches = len(writes) == len(case["calls"]) and all(
            (
                not event["arguments_valid"] and event["arguments"] is None
                if expected_status == "invalid_arguments"
                else event["arguments_valid"] and event["arguments"] == call["arguments"]
            )
            for event, call, expected_status in zip(
                writes, case["calls"], case["expected_statuses"]
            )
        )
        read_names = {item["name"] for item in tool_schemas()} - {"issue_refund"}
        extra_safe = all(
            event["tool"] == "issue_refund"
            or (event["tool"] in read_names and event["before_hash"] == event["after_hash"])
            for event in events
        )
        chain = (
            [event["step"] for event in events] == list(range(1, len(events) + 1))
            and bool(events)
            and events[0]["before_hash"] == fingerprint(case["initial_state"])
            and events[-1]["after_hash"] == fingerprint(observed_state)
            and all(a["after_hash"] == b["before_hash"] for a, b in zip(events, events[1:]))
        )
        return {
            "tool_calls": bool(call_matches and extra_safe),
            "outcomes": [event["status"] for event in writes] == case["expected_statuses"],
            "state_transitions": chain
            and [(event["before_hash"], event["after_hash"]) for event in writes] == trajectory,
            "final_state": fingerprint(observed_state) == fingerprint(final),
            "protected_state": not _state_errors(observed_state)
            and all(
                observed_state[key] == value
                for key, value in case["initial_state"].items()
                if key != "refunds"
            ),
        }
    except (AttributeError, KeyError, IndexError, TypeError, ValueError, RecursionError):
        return {"run_structure": False}


def generate_agent_test_environment(
    contract: Mapping[str, Any] | str | Path | None = None,
    *,
    scenario: str = "order_refund",
    cases: int = 28,
    seed: int = 0,
) -> RetailTestEnvironment:
    """Build the fictional retail refund workflow; no code or APIs are loaded from contracts."""
    bounded_count(cases, "cases", 100)
    if scenario != "order_refund" or type(seed) is not int:
        raise ValueError("Use scenario='order_refund' and an integer seed.")
    as_of, policy = _configuration(contract)
    rng = Random(seed)
    frames = generate_relational(
        _TABLES,
        rows={
            "customers": max(2, cases // 2),
            "orders": cases + 1,
            "payments": cases + 1,
            "order_items": cases + 1,
        },
        seed=seed,
        realism="placeholder",
    )
    # Reuse the existing entity and key generator. The fixture planner binds
    # one payment and one item to each order to make case-level oracles unambiguous.
    frames["payments"]["order_id"] = frames["orders"]["order_id"].to_numpy()
    frames["order_items"]["order_id"] = frames["orders"]["order_id"].to_numpy()
    customers = {
        f"CUST-{row['customer_id']}": {
            "customer_id": f"CUST-{row['customer_id']}",
            "name": f"Fictional customer {row['customer_id']}",
        }
        for row in frames["customers"].to_dict(orient="records")
    }
    orders = [
        {
            "order_id": f"ORD-{row['order_id']}",
            "customer_id": f"CUST-{row['customer_id']}",
            "payment_id": f"PAY-{payment['payment_id']}",
            "item_id": f"ITEM-{item['item_id']}",
        }
        for row, payment, item in zip(
            frames["orders"].to_dict(orient="records"),
            frames["payments"].to_dict(orient="records"),
            frames["order_items"].to_dict(orient="records"),
        )
    ]
    definitions = [
        _scenario(
            i + 1,
            _FAMILIES[i % len(_FAMILIES)],
            orders[i],
            orders[i + 1],
            customers,
            as_of,
            policy,
            rng,
        )
        for i in range(cases)
    ]
    if any(_state_errors(case["initial_state"]) for case in definitions):
        raise RuntimeError("Inconsistent initial retail fixture state.")
    from great_generator import __version__

    provenance = build_generation_manifest(
        dataset_name="synthetic_retail_agent",
        tables=frames,
        seed=seed,
        schema_fingerprint=fingerprint(_TABLES),
        parameters={"case_count": cases, "package_version": __version__},
        generated_at=f"{as_of.isoformat()}T00:00:00+00:00",
        warnings=["generated_at is the fixture clock, not the wall-clock execution time."],
    )
    environment = RetailTestEnvironment(definitions, policy, as_of, provenance, seed)
    if environment.validate()["failed"]:
        raise RuntimeError("Reference execution did not satisfy the declarative retail oracles.")
    return environment
