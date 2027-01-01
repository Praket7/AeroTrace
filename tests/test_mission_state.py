import unittest

from aerotrace.mission_state import MissionEvent as E, MissionState as S, MissionStateMachine, TRANSITIONS


class MissionStateTests(unittest.TestCase):
    def machine_at(self, state):
        machine = MissionStateMachine()
        paths = {
            S.ACQUISITION: (),
            S.APPROACH: (E.TARGET_ACQUIRED,),
            S.HOLD: (E.TARGET_ACQUIRED, E.WITHIN_TOLERANCE),
            S.SUCCESS: (E.TARGET_ACQUIRED, E.WITHIN_TOLERANCE, E.HOLD_COMPLETE),
            S.FAILURE: (E.ABORT,),
        }
        for event in paths[state]:
            machine.transition(event)
        return machine

    def test_all_declared_transitions(self):
        expected = {
            (S.ACQUISITION, E.TARGET_ACQUIRED): S.APPROACH,
            (S.APPROACH, E.TARGET_LOST): S.ACQUISITION,
            (S.APPROACH, E.WITHIN_TOLERANCE): S.HOLD,
            (S.HOLD, E.TARGET_LOST): S.ACQUISITION,
            (S.HOLD, E.OUTSIDE_TOLERANCE): S.APPROACH,
            (S.HOLD, E.HOLD_COMPLETE): S.SUCCESS,
            (S.ACQUISITION, E.ABORT): S.FAILURE,
            (S.APPROACH, E.ABORT): S.FAILURE,
            (S.HOLD, E.ABORT): S.FAILURE,
        }
        self.assertEqual(dict(TRANSITIONS), expected)
        for (state, event), target in expected.items():
            with self.subTest(state=state, event=event):
                machine = self.machine_at(state)
                self.assertEqual(machine.state, state)
                self.assertEqual(machine.transition(event), target)
                self.assertEqual(machine.state, target)

    def test_undeclared_events_are_rejected_without_mutation(self):
        for state in S:
            for event in E:
                if (state, event) not in TRANSITIONS:
                    with self.subTest(state=state, event=event):
                        machine = self.machine_at(state)
                        with self.assertRaises(ValueError):
                            machine.transition(event)
                        self.assertEqual(machine.state, state)

    def test_invalid_event_type(self):
        machine = MissionStateMachine()
        for event in ('abort', None, 1):
            with self.subTest(event=event), self.assertRaises(ValueError):
                machine.transition(event)
            self.assertEqual(machine.state, S.ACQUISITION)


if __name__ == '__main__':
    unittest.main()
