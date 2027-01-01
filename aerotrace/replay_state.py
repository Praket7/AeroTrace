"""Deterministic reconstruction from simulation-timed events."""
from bisect import bisect_right
from copy import deepcopy

from aerotrace.replay_index import ReplayIndex


class ReplayState:
    """Rebuild state using a caller-supplied deterministic event reducer.

    The reducer receives isolated copies of the current state and one
    IndexedSample, and returns the next state. It must not depend on external
    mutable state, wall time, or randomness.
    """

    def __init__(self, events, initial_state, reducer):
        if not callable(reducer):
            raise ValueError('reducer must be callable')
        index = ReplayIndex(events)
        self._events = index.ordered()
        self._times = [event.sim_time_ns for event in self._events]
        self._initial = deepcopy(initial_state)
        self._reducer = reducer
        self._state = deepcopy(self._initial)
        self._position = 0

    def seek(self, time_ns):
        """Return state after all events at or before time_ns, including ties.

        Forward seeks reuse the current state. A backward seek reconstructs
        from the initial state. Failures leave the prior cursor unchanged.
        """
        ReplayIndex._time(time_ns)
        end = bisect_right(self._times, time_ns)
        if end < self._position:
            state, start = deepcopy(self._initial), 0
        else:
            state, start = deepcopy(self._state), self._position
        for event in self._events[start:end]:
            state = self._reducer(state, deepcopy(event))
        # Copy before committing so neither a reducer-held reference nor the
        # returned object can subsequently mutate the stored cursor state.
        committed = deepcopy(state)
        result = deepcopy(committed)
        self._state, self._position = committed, end
        return result
