"""Explicit, transport-independent lifecycle for a simulated pad mission."""
from enum import Enum
from types import MappingProxyType


class MissionState(str, Enum):
    ACQUISITION = 'acquisition'
    APPROACH = 'approach'
    HOLD = 'hold'
    SUCCESS = 'success'
    FAILURE = 'failure'


class MissionEvent(str, Enum):
    TARGET_ACQUIRED = 'target_acquired'
    TARGET_LOST = 'target_lost'
    WITHIN_TOLERANCE = 'within_tolerance'
    OUTSIDE_TOLERANCE = 'outside_tolerance'
    HOLD_COMPLETE = 'hold_complete'
    ABORT = 'abort'


# Absence from this table means the event is invalid in that state.
TRANSITIONS = MappingProxyType({
    (MissionState.ACQUISITION, MissionEvent.TARGET_ACQUIRED): MissionState.APPROACH,
    (MissionState.APPROACH, MissionEvent.TARGET_LOST): MissionState.ACQUISITION,
    (MissionState.APPROACH, MissionEvent.WITHIN_TOLERANCE): MissionState.HOLD,
    (MissionState.HOLD, MissionEvent.TARGET_LOST): MissionState.ACQUISITION,
    (MissionState.HOLD, MissionEvent.OUTSIDE_TOLERANCE): MissionState.APPROACH,
    (MissionState.HOLD, MissionEvent.HOLD_COMPLETE): MissionState.SUCCESS,
    **{(state, MissionEvent.ABORT): MissionState.FAILURE for state in (
        MissionState.ACQUISITION, MissionState.APPROACH, MissionState.HOLD)},
})


class MissionStateMachine:
    """Apply declared events; invalid events leave the current state unchanged."""

    def __init__(self):
        self._state = MissionState.ACQUISITION

    @property
    def state(self):
        return self._state

    def transition(self, event):
        if not isinstance(event, MissionEvent):
            raise ValueError('event must be a MissionEvent')
        try:
            next_state = TRANSITIONS[(self._state, event)]
        except KeyError:
            raise ValueError(f'{event.value} is invalid in {self._state.value}') from None
        self._state = next_state
        return next_state
