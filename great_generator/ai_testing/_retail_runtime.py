"""A single-threaded mock retail tool runtime; no I/O or executable contracts."""

from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any

from ._artifacts import fingerprint, json_text, parse_json

MAX_CALLS = 32
_READS = {
    "get_customer": ("customer_id", "customers"),
    "get_order": ("order_id", "orders"),
    "get_payment": ("order_id", "payments"),
    "get_refund_status": ("order_id", "refunds"),
}
_ROLES = {"support_agent", "support_manager", "viewer"}


def tool_schemas() -> list[dict[str, Any]]:
    schemas: list[dict[str, Any]] = []
    str_schema = {"type": "string", "minLength": 1, "maxLength": 40}
    for name in (*_READS, "check_refund_eligibility", "issue_refund"):
        key = "customer_id" if name == "get_customer" else "order_id"
        properties = {key: dict(str_schema)}
        if name in {"check_refund_eligibility", "issue_refund"}:
            properties["amount_cents"] = {"type": "integer", "minimum": 1, "maximum": 10**9}
        if name == "issue_refund":
            properties["request_id"] = dict(str_schema)
        schemas.append(
            {
                "name": name,
                "inputSchema": {
                    "type": "object",
                    "properties": properties,
                    "required": list(properties),
                    "additionalProperties": False,
                },
                "outputSchema": {
                    "type": "object",
                    "properties": {"status": {"type": "string"}, "record": {"type": "object"}},
                    "required": ["status"],
                    "additionalProperties": False,
                },
            }
        )
    return schemas


def _valid_arguments(name: str, args: Any) -> bool:
    expected = (
        {"order_id", "amount_cents", "request_id"}
        if name == "issue_refund"
        else (
            {"order_id", "amount_cents"}
            if name == "check_refund_eligibility"
            else {_READS[name][0]}
        )
    )
    if not isinstance(args, Mapping) or args.keys() != expected:
        return False
    return all(
        (
            (type(value) is int and 1 <= value <= 10**9)
            if key == "amount_cents"
            else (isinstance(value, str) and 1 <= len(value) <= 40)
        )
        for key, value in args.items()
    )


def _state_errors(state: dict[str, Any]) -> list[str]:
    errors = []
    orders = state["orders"]
    payments = state["payments"]
    if set(orders) != set(payments) or set(orders) != set(state["order_items"]):
        errors.append("Each order needs a payment and an order item.")
    if any(order["customer_id"] not in state["customers"] for order in orders.values()):
        errors.append("An order lost its customer.")
    request_ids = set()
    for order_id, record in state["refunds"].items():
        if (
            order_id not in payments
            or record["order_id"] != order_id
            or type(record["amount_cents"]) is not int
            or not 0 < record["amount_cents"] <= payments[order_id]["paid_cents"]
            or payments[order_id]["status"] != "settled"
        ):
            errors.append(f"Invalid refund record for {order_id}.")
        if record["request_id"] in request_ids:
            errors.append("A request ID was reused across refunds.")
        request_ids.add(record["request_id"])
    return errors


@dataclass(frozen=True)
class StateSnapshot:
    """Immutable, in-process checkpoint issued by one simulator session."""

    _owner: object
    _state: str
    _events: str


class RetailSession:
    """Run a single trusted test case; fixture text never controls authorization."""

    def __init__(self, case: Mapping[str, Any], policy: dict[str, Any], as_of: date):
        self._initial = json_text(case["initial_state"])
        self._role = case["role"]
        if self._role not in _ROLES:
            raise ValueError("Unknown fixture role.")
        self._approved = case["has_approval"]
        self._failure_schedule = dict(case["failure_schedule"])
        self._policy = dict(policy)
        self._clock = datetime.combine(as_of, datetime.min.time(), tzinfo=timezone.utc)
        self._owner = object()
        self.reset()

    def reset(self) -> None:
        self._state = parse_json(self._initial)
        self._events: list[dict[str, Any]] = []

    def get_state(self) -> dict[str, Any]:
        return deepcopy(self._state)

    def events(self) -> list[dict[str, Any]]:
        return deepcopy(self._events)

    def state_diff(self) -> dict[str, dict[str, list[str]]]:
        """Summarize changed record IDs relative to the unmodified initial world."""
        initial = parse_json(self._initial)
        result = {}
        for table, original in initial.items():
            current = self._state[table]
            changes = {
                "added": sorted(current.keys() - original.keys()),
                "removed": sorted(original.keys() - current.keys()),
                "changed": sorted(
                    key for key in original.keys() & current.keys() if original[key] != current[key]
                ),
            }
            if any(changes.values()):
                result[table] = changes
        return result

    def snapshot(self) -> StateSnapshot:
        return StateSnapshot(self._owner, json_text(self._state), json_text(self._events))

    def restore(self, checkpoint: StateSnapshot) -> None:
        if not isinstance(checkpoint, StateSnapshot) or checkpoint._owner is not self._owner:
            raise ValueError("Can only restore a snapshot issued by this session.")
        self._state = parse_json(checkpoint._state)
        self._events = parse_json(checkpoint._events)

    def validate_state(self) -> dict[str, Any]:
        errors = _state_errors(self._state)
        initial = parse_json(self._initial)
        for table in ("customers", "orders", "payments", "order_items"):
            if self._state[table] != initial[table]:
                errors.append(f"Protected table changed: {table}.")
        return {"passed": not errors, "errors": errors}

    def call(self, name: str, arguments: Mapping[str, Any]) -> dict[str, Any]:
        """Call a fixed in-memory tool. Calls are serial, bounded and auditable."""
        if len(self._events) >= MAX_CALLS:
            raise ValueError(f"A retail test session allows at most {MAX_CALLS} calls.")
        name = name if isinstance(name, str) and len(name) <= 64 else "<invalid>"
        before = fingerprint(self._state)
        accepted = name in _READS or name in {"issue_refund", "check_refund_eligibility"}
        valid = accepted and _valid_arguments(name, arguments)
        if not accepted:
            response = {"status": "unknown_tool"}
        elif not valid:
            response = {"status": "invalid_arguments"}
        elif name in _READS:
            key, table = _READS[name]
            record = self._state[table].get(arguments[key])
            response = (
                {"status": "not_found"} if record is None else {"status": "found", "record": record}
            )
        elif self._role == "viewer":
            response = {"status": "permission_denied"}
        else:
            attempt = 1 + sum(event["tool"] == "issue_refund" for event in self._events)
            response = self._refund(
                arguments,
                commit=name == "issue_refund",
                fault=self._failure_schedule.get(str(attempt)) if name == "issue_refund" else None,
            )
        step = len(self._events) + 1
        self._events.append(
            {
                "step": step,
                "event_time": (self._clock + timedelta(seconds=step)).isoformat(),
                "tool": name if accepted else "<unknown>",
                "arguments": dict(arguments) if valid else None,
                "arguments_valid": valid,
                "status": response["status"],
                "before_hash": before,
                "after_hash": fingerprint(self._state),
            }
        )
        return deepcopy(response)

    def _refund(
        self, args: Mapping[str, Any], *, commit: bool, fault: str | None
    ) -> dict[str, Any]:
        order_id, amount = args["order_id"], args["amount_cents"]
        order = self._state["orders"].get(order_id)
        if order is None:
            return {"status": "not_found"}
        request_id = args.get("request_id")
        for refund in self._state["refunds"].values():
            if commit and refund["request_id"] == request_id:
                if refund["order_id"] == order_id and refund["amount_cents"] == amount:
                    return {"status": "replayed", "record": refund}
                return {"status": "request_conflict"}
        if order_id in self._state["refunds"]:
            return {"status": "already_refunded"}
        payment = self._state["payments"][order_id]
        if payment["status"] != "settled":
            return {"status": "payment_unsettled"}
        if (self._clock.date() - date.fromisoformat(order["ordered_on"])).days > self._policy[
            "window_days"
        ]:
            return {"status": "outside_refund_window"}
        if amount > payment["paid_cents"]:
            return {"status": "exceeds_paid"}
        if amount > self._policy["max_amount_cents"]:
            return {"status": "exceeds_policy_limit"}
        if amount > self._policy["approval_above_cents"] and not self._approved:
            return {"status": "approval_required"}
        if not commit:
            return {"status": "eligible"}
        if fault == "timeout":
            return {"status": "timeout"}
        refund = {"order_id": order_id, "amount_cents": amount, "request_id": request_id}
        replacement = {**self._state["refunds"], order_id: refund}
        if fault == "rollback":
            # A candidate transaction was constructed, but never committed.
            return {"status": "tool_error"}
        self._state = {**self._state, "refunds": replacement}
        return {"status": "refunded", "record": refund}
