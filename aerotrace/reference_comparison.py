"""Reproducible descriptive comparison of two explicitly selected log segments."""
from aerotrace.trajectory_metrics import trajectory_profile


def compare_log_segments(first, second):
    """Compare two segment selections without pairing samples or inferring cause.

    Each selection is a mapping with segment_id, source, frame, clock, samples,
    and optional reset_counter_fields. Samples follow trajectory_profile's
    integer-nanosecond/NED-metre input contract. Segments are profiled separately;
    their timestamps need not overlap, but declared frame and clock must match.
    """
    def validate(selection):
        if not isinstance(selection, dict):
            raise ValueError('segment selection must be an object')
        required = {'segment_id', 'source', 'frame', 'clock', 'samples'}
        if not required.issubset(selection):
            raise ValueError('segment selection is missing required fields')
        for key in ('segment_id', 'source', 'frame', 'clock'):
            value = selection[key]
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f'{key} must be a nonempty string')
        samples = selection['samples']
        if not isinstance(samples, (list, tuple)) or not samples:
            raise ValueError('each selected segment must contain samples')
        reset_fields = selection.get('reset_counter_fields', ())
        profile = trajectory_profile(samples, frame=selection['frame'],
                                     clock=selection['clock'],
                                     reset_counter_fields=reset_fields)
        axis_coverage = {}
        for axis, metrics in profile['axes'].items():
            axis_coverage[axis] = {
                'valid_samples': metrics['valid_sample_count'],
                'missing_samples': profile['sample_count'] - metrics['valid_sample_count'],
                'range_m': metrics['range_m'],
                'first_to_last_displacement_m': metrics['first_to_last_displacement_m'],
                'observed_total_variation_m': metrics['observed_total_variation_m'],
            }
        return {
            'segment_id': selection['segment_id'],
            'source': selection['source'],
            'frame': profile['frame'],
            'clock': profile['clock'],
            'time_unit': profile['time_unit'],
            'position_unit': profile['position_unit'],
            'start_time_ns': samples[0]['time_ns'],
            'end_time_ns': samples[-1]['time_ns'],
            'duration_ns': profile['duration_ns'],
            'sample_count': profile['sample_count'],
            'axis_coverage': axis_coverage,
            'complete_3d_adjacent_pair_count': profile['complete_3d_adjacent_pair_count'],
            'observed_3d_path_length_m': profile['observed_3d_path_length_m'],
            'reset_boundary_pair_count': profile['reset_boundary_pair_count'],
        }

    a, b = validate(first), validate(second)
    if a['segment_id'] == b['segment_id']:
        raise ValueError('segment IDs must identify independent selections')
    if (a['frame'], a['clock']) != (b['frame'], b['clock']):
        raise ValueError('segments must declare the same frame and clock for comparison')
    return {
        'schema': 'aerotrace.reference-comparison',
        'version': 1,
        'comparison_basis': {'frame': a['frame'], 'clock': a['clock'],
                             'time_unit': 'ns', 'position_unit': 'm',
                             'sample_pairing': 'none; segment summaries only'},
        'segments': [a, b],
        'limitations': [
            'Segments were selected independently; summary differences do not establish a causal effect.',
            'No samples are aligned or paired across selections, and timestamps may be disjoint.',
            'Missing components and unobserved intervals remain missing; no values are imputed.',
            'Path metrics use observed adjacent records only and do not bridge missing components or reset boundaries.',
            'The report does not control or verify vehicle, policy, environment, or recording conditions.',
        ],
        'causal_conclusion': 'unsupported by this descriptive comparison',
    }
