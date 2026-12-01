"""Offline contract tests: synthetic values only; no services or persistence."""

import copy
import unittest
from unittest.mock import patch

from attrs import evolve
from attrs.exceptions import FrozenInstanceError

from workflow import Event, reduce_events, workflow


SENTINEL = "SECRET_ID_SENTINEL"


def record(job_id="a-B_9", from_state="queued", to_state="running", sequence=1):
    return dict(job_id=job_id, from_state=from_state,
                to_state=to_state, sequence=sequence)


class WorkflowTests(unittest.TestCase):
    def assert_invalid(self, records):
        result = workflow(records)
        self.assertEqual({"error": "INVALID_EVENT"}, result)
        self.assertNotIn(SENTINEL, str(result))

    def test_one_and_two_event_results(self):
        first = record()
        second = record(from_state="running", to_state="done", sequence=2)
        self.assertEqual({"state": "running", "count": 1}, workflow([first]))
        self.assertEqual({"state": "done", "count": 2}, workflow([first, second]))

    def test_length_rejected_before_construction_or_reduction(self):
        # Poison records prove count validation happens before record inspection.
        for records in ([], [object(), object(), object()]):
            with self.subTest(length=len(records)):
                with patch("workflow.Event", side_effect=AssertionError), \
                     patch("workflow.reduce_events", side_effect=AssertionError):
                    self.assertEqual({"error": "INVALID_EVENTS"}, workflow(records))
        for events in ([], [object(), object(), object()]):
            with patch("workflow.validate", side_effect=AssertionError):
                self.assertEqual({"error": "INVALID_EVENTS"}, reduce_events(events))

    def test_job_id_ascii_and_length_contract(self):
        for job_id in ("a-B_9", "A" * 20, "0", "_"):
            self.assertEqual({"state": "running", "count": 1},
                             workflow([record(job_id=job_id)]))
        for job_id in ("", "A" * 21, " ", "a b", "a\t", "a\n", "a.b",
                       "a/b", "a!", "é", "Ａ", "a😀", None, 123):
            with self.subTest(job_id=job_id):
                self.assert_invalid([record(job_id=job_id)])
                with self.assertRaisesRegex(ValueError, "^INVALID_EVENT$"):
                    Event(**record(job_id=job_id))

    def test_sequence_model_boundaries_and_bool(self):
        # This test must fail if the attrs sequence validator is removed.
        for value in (1, 1000):
            self.assertEqual(value, Event(**record(sequence=value)).sequence)
        for value in (True, False, 0, -1, 1001, 1.0, "1", None):
            with self.subTest(sequence=value):
                with self.assertRaisesRegex(ValueError, "^INVALID_EVENT$"):
                    Event(**record(job_id=SENTINEL, sequence=value))
                self.assert_invalid([record(job_id=SENTINEL, sequence=value)])

    def test_chain_rejects_duplicate_order_sequence_and_mixed_ids(self):
        first = record(job_id=SENTINEL)
        second = record(job_id=SENTINEL, from_state="running",
                        to_state="done", sequence=2)
        cases = ([first, first], [second, first], [second],
                 [record(sequence=2)], [record(sequence=1000)],
                 [first, dict(second, sequence=1)],
                 [first, dict(second, job_id="different")])
        for records in cases:
            with self.subTest(records=records):
                self.assert_invalid(records)

    def test_illegal_transitions_and_states_are_redacted(self):
        for start, end in (("queued", "done"), ("done", "running"),
                           ("running", "queued"), ("queued", "queued"),
                           (SENTINEL, "running"), ([], "done")):
            self.assert_invalid([record(job_id=SENTINEL, from_state=start,
                                        to_state=end)])
            with self.assertRaisesRegex(ValueError, "^INVALID_EVENT$"):
                Event(**record(job_id=SENTINEL, from_state=start, to_state=end))

    def test_malformed_envelopes_are_redacted(self):
        for item in ({}, dict(record(), extra=SENTINEL), None,
                     {SENTINEL: SENTINEL}, "not-a-record"):
            self.assert_invalid([item])
        self.assertEqual({"error": "INVALID_EVENTS"}, workflow(None))
        self.assertEqual({"error": "INVALID_EVENT"}, reduce_events([object()]))

    def test_frozen_event_mutation_and_evolve(self):
        event = Event(**record(job_id=SENTINEL))
        for attribute, value in (("job_id", "different"), ("sequence", 2),
                                 ("from_state", "done"), ("to_state", "done")):
            with self.assertRaises(FrozenInstanceError) as caught:
                setattr(event, attribute, value)
            self.assertEqual("can't set attribute", str(caught.exception))
            self.assertNotIn(SENTINEL, repr(caught.exception))
        with self.assertRaises(FrozenInstanceError):
            del event.job_id
        with self.assertRaisesRegex(ValueError, "^INVALID_EVENT$"):
            evolve(event, sequence=True)
        self.assertEqual(record(job_id=SENTINEL),
                         {name: getattr(event, name) for name in record()})

    def test_pure_repeated_reduction_does_not_mutate_inputs(self):
        records = [record(), record(from_state="running", to_state="done", sequence=2)]
        before = copy.deepcopy(records)
        events = [Event(**item) for item in records]
        snapshots = tuple(events)
        for _ in range(2):
            self.assertEqual({"state": "done", "count": 2}, reduce_events(events))
            self.assertEqual({"state": "done", "count": 2}, workflow(records))
        self.assertEqual(before, records)
        self.assertEqual(snapshots, tuple(events))


if __name__ == "__main__":
    unittest.main()
