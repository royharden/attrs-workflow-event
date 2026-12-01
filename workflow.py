"""Immutable synthetic workflow events and a bounded, redacted reducer."""

from __future__ import annotations

import re
from typing import Literal, TypedDict

from attrs import define, field, validate


State = Literal["queued", "running", "done"]
TRANSITIONS = (("queued", "running"), ("running", "done"))


class Summary(TypedDict):
    state: State
    count: int


class Failure(TypedDict):
    error: str


def _job_id(instance: object, attribute: object, value: object) -> None:
    if type(value) is not str or re.fullmatch(r"[A-Za-z0-9_-]{1,20}", value) is None:
        raise ValueError("INVALID_EVENT")


def _state(instance: object, attribute: object, value: object) -> None:
    if type(value) is not str or value not in ("queued", "running", "done"):
        raise ValueError("INVALID_EVENT")


def _sequence(instance: object, attribute: object, value: object) -> None:
    # bool subclasses int, so an isinstance check would accept True.
    if type(value) is not int or not 1 <= value <= 1000:
        raise ValueError("INVALID_EVENT")


@define(frozen=True, slots=True)
class Event:
    """Only the two forward transitions are valid individual events."""

    job_id: str = field(validator=_job_id)
    from_state: State = field(validator=_state)
    to_state: State = field(validator=_state)
    sequence: int = field(validator=_sequence)

    def __attrs_post_init__(self) -> None:
        if (self.from_state, self.to_state) not in TRANSITIONS:
            raise ValueError("INVALID_EVENT")


def reduce_events(events: list[Event]) -> Summary | Failure:
    """Reduce one or two events without modifying inputs or retaining state."""
    if type(events) is not list or len(events) not in (1, 2):
        return {"error": "INVALID_EVENTS"}
    state: State = "queued"
    job_id = None
    for number, event in enumerate(events, start=1):
        if type(event) is not Event:
            return {"error": "INVALID_EVENT"}
        try:
            validate(event)
        except (TypeError, ValueError):
            return {"error": "INVALID_EVENT"}
        if (event.sequence != number or event.from_state != state
                or (event.from_state, event.to_state) not in TRANSITIONS
                or (job_id is not None and event.job_id != job_id)):
            return {"error": "INVALID_EVENT"}
        job_id, state = event.job_id, event.to_state
    return {"state": state, "count": len(events)}


def workflow(records: list[dict[str, object]]) -> Summary | Failure:
    """Construct typed events with fixed diagnostics, then reduce them."""
    # Check the count before touching any record, even malformed records.
    if type(records) is not list or len(records) not in (1, 2):
        return {"error": "INVALID_EVENTS"}
    if any(type(record) is not dict for record in records):
        return {"error": "INVALID_EVENT"}
    try:
        events = [Event(**record) for record in records]
    except (TypeError, ValueError):
        return {"error": "INVALID_EVENT"}
    return reduce_events(events)
