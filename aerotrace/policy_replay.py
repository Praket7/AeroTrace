"""Paired policy evaluation from a caller-supplied reset state."""
from copy import deepcopy
from dataclasses import dataclass

from aerotrace.replay_index import IndexedSample, ReplayIndex


@dataclass(frozen=True)
class PolicyComparison:
    sim_time_ns: int
    baseline_output: object
    perturbed_output: object


def compare_from_reset(baseline, perturbed, *, initial_state, step):
    """Evaluate two complete, matched invocation sequences from the same reset.

    `step(state, sample)` returns `(next_state, output)` and must be
    deterministic and free of external side effects. The caller must supply
    every invocation since the reset, including repeated frames; this function
    cannot infer whether an input sequence is complete.
    """
    if not callable(step):
        raise ValueError('step must be callable')
    # Preserve invocation order: sorting could silently change recurrent state.
    baseline = list(baseline)
    perturbed = list(perturbed)
    for sequence in (baseline, perturbed):
        previous = -1
        for sample in sequence:
            if not isinstance(sample, IndexedSample):
                raise ValueError('inputs must be IndexedSample instances')
            ReplayIndex._time(sample.sim_time_ns)
            if not isinstance(sample.stream, str) or not sample.stream.strip():
                raise ValueError('stream must be a nonempty string')
            if sample.sim_time_ns < previous:
                raise ValueError('invocations must be in simulation-time order')
            previous = sample.sim_time_ns
    if len(baseline) != len(perturbed) or any(
        (a.sim_time_ns, a.stream) != (b.sim_time_ns, b.stream)
        for a, b in zip(baseline, perturbed)
    ):
        raise ValueError('invocation timelines must match')

    left_state, right_state = deepcopy(initial_state), deepcopy(initial_state)
    results = []
    for left, right in zip(baseline, perturbed):
        left_state, left_output = step(deepcopy(left_state), deepcopy(left))
        right_state, right_output = step(deepcopy(right_state), deepcopy(right))
        # Snapshot immediately: later steps may mutate objects held by the policy.
        left_state, right_state = deepcopy(left_state), deepcopy(right_state)
        results.append(PolicyComparison(left.sim_time_ns, deepcopy(left_output),
                                        deepcopy(right_output)))
    return results
