"""Reproduce a synthetic delayed-input comparison; no simulator required."""
import json
from dataclasses import replace
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from aerotrace.delay_queue import DelayQueue
from aerotrace.frame_identity import CapturedFrame
from aerotrace.frozen_comparison import scalar_metrics
from aerotrace.gazebo_camera import parse_image
from aerotrace.policy_replay import compare_from_reset
from aerotrace.replay_index import IndexedSample


def run():
    fixture = json.loads((Path(__file__).resolve().parents[1] / 'fixtures/gazebo-camera-synthetic.json').read_text())
    frame = parse_image(fixture['message'], topic=fixture['topic'], arrival_utc=fixture['arrival_utc'], provenance=fixture['evidence_type'])
    queues = [DelayQueue(0, 4), DelayQueue(10, 4)]
    sequences = [[], []]
    deliveries = []
    for t in (0, 10, 20, 30):
        capture = CapturedFrame(f'capture-{t}', replace(frame, source_time_ns=t))
        for queue in queues:
            queue.push(capture)
        pair = [queue.deliver(t) for queue in queues]
        if any(item is None for item in pair):
            deliveries.append({'delivery_time_ns': t, 'status': 'skipped_both_startup'})
            continue
        row = {'delivery_time_ns': t, 'status': 'delivered'}
        for name, sequence, item in zip(('baseline', 'delayed'), sequences, pair):
            capture_time = item.frame.lineage.capture.frame.source_time_ns
            row[name] = {'capture_id': item.frame.lineage.capture.capture_id,
                         'capture_time_ns': capture_time, 'age_ns': item.age_ns}
            # Synthetic scalar associated with each capture; images are identical.
            sequence.append(IndexedSample(t, 'policy_input', {'value': capture_time // 10 + 1}))
        deliveries.append(row)

    def step(state, event):
        state['sum'] += event.payload['value']
        return state, state['sum']

    results = compare_from_reset(*sequences, initial_state={'sum': 0}, step=step)
    repeat = compare_from_reset(sequences[0], sequences[0], initial_state={'sum': 0}, step=step)
    return {'evidence_type': 'synthetic_fixture', 'delay_ns': 10,
            'startup': 'skip both invocations until both frames exist',
            'output_unit': 'synthetic scalar units', 'disagreement_threshold': 0,
            'deliveries': deliveries,
            'outputs': [{'sim_time_ns': x.sim_time_ns, 'baseline': x.baseline_output,
                         'delayed': x.perturbed_output} for x in results],
            'metrics': scalar_metrics(results, threshold=0),
            'no_perturbation_metrics': scalar_metrics(repeat, threshold=0)}


if __name__ == '__main__':
    print(json.dumps(run(), indent=2))
