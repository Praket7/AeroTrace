"""Bounded mapping of selected PX4 ULog records."""
import math
import struct


RESET_DELTAS = ('delta_xy', 'delta_z', 'delta_vxy', 'delta_vz', 'delta_heading')
RESET_COUNTERS = ('xy_reset_counter', 'z_reset_counter', 'vxy_reset_counter',
                  'vz_reset_counter', 'heading_reset_counter')
ATTITUDE_COMPONENTS = tuple('q[%d]' % i for i in range(4))
ATTITUDE_RESET_COMPONENTS = tuple('delta_q_reset[%d]' % i for i in range(4))

# Enum labels are taken from PX4-Autopilot v1.14.0 msg/VehicleStatus.msg.
# Always preserve the numeric source code because logs may come from another
# PX4 version with additional or changed enum members.
PX4_VEHICLE_STATUS_DEFINITION = 'PX4-Autopilot v1.14.0 VehicleStatus.msg'
ARMING_STATE_NAMES = {
    0: 'INIT', 1: 'STANDBY', 2: 'ARMED', 3: 'STANDBY_ERROR',
    4: 'SHUTDOWN', 5: 'IN_AIR_RESTORE',
}
NAVIGATION_STATE_NAMES = {
    0: 'MANUAL', 1: 'ALTCTL', 2: 'POSCTL', 3: 'AUTO_MISSION',
    4: 'AUTO_LOITER', 5: 'AUTO_RTL', 8: 'UNUSED3', 9: 'UNUSED',
    10: 'ACRO', 11: 'UNUSED1', 12: 'DESCEND', 13: 'TERMINATION',
    14: 'OFFBOARD', 15: 'STAB', 16: 'UNUSED2', 17: 'AUTO_TAKEOFF',
    18: 'AUTO_LAND', 19: 'AUTO_FOLLOW_TARGET', 20: 'AUTO_PRECLAND',
    21: 'ORBIT', 22: 'AUTO_VTOL_TAKEOFF',
}


def _state_transition_events(data, instance):
    """Emit observed arming/nav changes, retaining raw codes and source clocks."""
    events = []
    if 'timestamp' not in data:
        return events
    count = len(data['timestamp'])
    for field in ('arming_state', 'nav_state', 'nav_state_timestamp'):
        if field in data and len(data[field]) != count:
            raise ULogImportError('inconsistent vehicle_status field lengths')
    for field in ('arming_state', 'nav_state'):
        if field not in data:
            continue
        names = ARMING_STATE_NAMES if field == 'arming_state' else NAVIGATION_STATE_NAMES
        previous = None
        for index, raw_value in enumerate(data[field]):
            value = int(raw_value)
            if previous is not None and value != previous:
                event = {
                    'topic': 'vehicle_status', 'instance': int(instance),
                    'kind': field + '_changed',
                    'timestamp_us': int(data['timestamp'][index]),
                    'from_code': previous, 'from_name': names.get(previous),
                    'to_code': value, 'to_name': names.get(value),
                }
                if field == 'nav_state' and 'nav_state_timestamp' in data:
                    event['state_entered_timestamp_us'] = int(data['nav_state_timestamp'][index])
                events.append(event)
            previous = value
    events.sort(key=lambda event: event['timestamp_us'])
    return events


def _attitude_values(data, index):
    """Return a normalized Hamilton q(w,x,y,z), or an explicit invalid record."""
    if all(field in data for field in ATTITUDE_COMPONENTS):
        raw = [float(data[field][index]) for field in ATTITUDE_COMPONENTS]
    elif 'q' in data:
        raw = [float(value) for value in data['q'][index]]
    else:
        raw = []
    if len(raw) != 4 or not all(math.isfinite(value) for value in raw):
        quaternion, reason = None, 'missing_or_nonfinite_quaternion'
    else:
        norm = math.sqrt(sum(value * value for value in raw))
        if not math.isfinite(norm) or norm <= 1e-12:
            quaternion, reason = None, 'zero_or_invalid_quaternion_norm'
        else:
            quaternion, reason = [value / norm for value in raw], None
    result = {'quaternion_ned_from_frd_wxyz': quaternion, 'valid': quaternion is not None}
    if reason:
        result['unavailable'] = reason
    if 'timestamp_sample' in data:
        result['timestamp_sample_us'] = int(data['timestamp_sample'][index])
    reset = {}
    if all(field in data for field in ATTITUDE_RESET_COMPONENTS):
        reset['delta_q_reset_wxyz'] = [float(data[field][index]) for field in ATTITUDE_RESET_COMPONENTS]
    elif 'delta_q_reset' in data:
        reset['delta_q_reset_wxyz'] = [float(value) for value in data['delta_q_reset'][index]]
    if 'quat_reset_counter' in data:
        reset['quat_reset_counter'] = int(data['quat_reset_counter'][index])
    if reset:
        result['reset'] = reset
    return result


def _reset_values(data, index):
    """Return only reset fields actually present in this decoded topic."""
    deltas = {}
    for key in RESET_DELTAS:
        if key in data:
            value = float(data[key][index])
            deltas[key] = value if math.isfinite(value) else None
    counters = {key: int(data[key][index]) for key in RESET_COUNTERS if key in data}
    return deltas, counters


def _dropout_inventory(dropouts):
    """Preserve pyulog dropout marks without inferring missing sample values."""
    records = []
    for dropout in dropouts:
        timestamp = int(dropout.timestamp)
        duration = int(dropout.duration)
        if timestamp < 0 or duration < 0:
            raise ULogImportError('invalid dropout timestamp or duration')
        records.append({'timestamp_us': timestamp, 'duration_ms': duration})
    return records


def _validate_ulog_packet_stream(stream):
    """Reject unsupported headers and physically truncated packets."""
    header = stream.read(16)
    if len(header) != 16 or header[:7] != bytes((85, 76, 111, 103, 1, 18, 53)) or header[7] not in (0, 1):
        raise ULogImportError('invalid or unsupported ULog header')
    while True:
        packet = stream.read(3)
        if not packet:
            return
        if len(packet) != 3:
            raise ULogImportError('truncated message header')
        size = struct.unpack('<H', packet[:2])[0]
        if len(stream.read(size)) != size:
            raise ULogImportError('truncated message payload')


class ULogImportError(ValueError):
    """The input cannot be safely interpreted as a supported ULog."""


def import_ulog(path):
    """Read a ULog with pyulog and return JSON-compatible recorded samples."""
    try:
        from pyulog import ULog
    except ImportError as exc:
        raise ULogImportError('pyulog is required; see docs/ulog-import.md') from exc
    try:
        # pyulog tolerates truncated final packets, so reject those explicitly.
        with open(path, 'rb') as stream:
            _validate_ulog_packet_stream(stream)
        log = ULog(str(path), message_name_filter_list=['vehicle_local_position', 'vehicle_attitude', 'vehicle_status'])
        if log.file_corruption:
            raise ULogImportError('decoder reported file corruption')
        datasets = [d for d in log.data_list if d.name == 'vehicle_local_position']
        attitude_datasets = [d for d in log.data_list if d.name == 'vehicle_attitude']
        status_datasets = [d for d in log.data_list if d.name == 'vehicle_status']
        dropouts = _dropout_inventory(log.dropouts)
        result = {'source': 'recorded_ulog', 'clock': 'px4_boot_us_unaligned',
                  'frame': 'px4_local_ned', 'units': {'timestamp': 'us', 'position': 'm', 'velocity': 'm/s'},
                  'event_enum_definition': PX4_VEHICLE_STATUS_DEFINITION,
                  'instances': [], 'attitude_instances': [], 'flight_events': [], 'warnings': [],
                  'dropouts': dropouts,
                  'missing_data': {'recorded_dropout_count': len(dropouts),
                                   'recorded_dropout_duration_ms': sum(d['duration_ms'] for d in dropouts),
                                   'unavailable_component_counts': {}}}
        if not datasets:
            result['warnings'].append('vehicle_local_position topic missing or empty')
        if not attitude_datasets:
            result['warnings'].append('vehicle_attitude topic missing or empty')
        if not status_datasets:
            result['warnings'].append('vehicle_status topic missing or empty')
        for dataset in datasets:
            data = dataset.data
            required = ('timestamp', 'x', 'y', 'z', 'vx', 'vy', 'vz', 'xy_valid', 'z_valid', 'v_xy_valid', 'v_z_valid')
            missing = [key for key in required if key not in data]
            instance = {'instance': int(dataset.multi_id), 'missing_fields': missing,
                        'reset_delta_fields': [key for key in RESET_DELTAS if key in data],
                        'reset_counter_fields': [key for key in RESET_COUNTERS if key in data],
                        'samples': [], 'unavailable_component_counts': {}}
            result['instances'].append(instance)
            if 'timestamp' not in data:
                result['warnings'].append('instance %s missing timestamp; samples unavailable' % dataset.multi_id)
                result['missing_data']['unavailable_component_counts'][str(instance['instance'])] = {}
                continue
            count = len(data['timestamp'])
            checked_fields = required + RESET_DELTAS + RESET_COUNTERS
            if any(len(data[key]) != count for key in checked_fields if key in data):
                raise ULogImportError('inconsistent field lengths')
            for i in range(count):
                sample = {'timestamp_us': int(data['timestamp'][i]), 'position_ned_m': [], 'velocity_ned_m_s': [], 'unavailable': []}
                deltas, counters = _reset_values(data, i)
                # Missing topic fields remain absent (and are enumerated on the
                # instance); present fields are retained at every timestamp.
                if deltas:
                    sample['reset_deltas'] = deltas
                if counters:
                    sample['reset_counters'] = counters
                for dest, fields in (('position_ned_m', (('x','xy_valid'),('y','xy_valid'),('z','z_valid'))),
                                     ('velocity_ned_m_s', (('vx','v_xy_valid'),('vy','v_xy_valid'),('vz','v_z_valid')))):
                    for field, valid in fields:
                        value = float(data[field][i]) if field in data else None
                        if value is None or not math.isfinite(value) or valid not in data or not bool(data[valid][i]):
                            sample[dest].append(None)
                            sample['unavailable'].append(field)
                        else:
                            sample[dest].append(value)
                instance['samples'].append(sample)
            unavailable_counts = {}
            for sample in instance['samples']:
                for field in sample['unavailable']:
                    unavailable_counts[field] = unavailable_counts.get(field, 0) + 1
            instance['unavailable_component_counts'] = unavailable_counts
            result['missing_data']['unavailable_component_counts'][str(instance['instance'])] = unavailable_counts
        for dataset in attitude_datasets:
            data = dataset.data
            has_array = 'q' in data
            required = ('timestamp',) + ATTITUDE_COMPONENTS
            missing = [key for key in required if key not in data and not (key in ATTITUDE_COMPONENTS and has_array)]
            reset_fields = ATTITUDE_RESET_COMPONENTS + ('quat_reset_counter',)
            instance = {'instance': int(dataset.multi_id), 'missing_fields': missing,
                        'reset_fields': [key for key in reset_fields + ('delta_q_reset',) if key in data], 'samples': []}
            result['attitude_instances'].append(instance)
            if 'timestamp' not in data:
                result['warnings'].append('vehicle_attitude instance %s missing timestamp; samples unavailable' % dataset.multi_id)
                continue
            count = len(data['timestamp'])
            checked_fields = required + ('timestamp_sample',) + reset_fields
            if any(len(data[key]) != count for key in checked_fields if key in data):
                raise ULogImportError('inconsistent attitude field lengths')
            if has_array and len(data['q']) != count:
                raise ULogImportError('inconsistent attitude field lengths')
            if 'delta_q_reset' in data and len(data['delta_q_reset']) != count:
                raise ULogImportError('inconsistent attitude field lengths')
            for i in range(count):
                sample = {'timestamp_us': int(data['timestamp'][i])}
                sample.update(_attitude_values(data, i))
                instance['samples'].append(sample)
        for dataset in status_datasets:
            data = dataset.data
            missing = [field for field in ('timestamp', 'arming_state', 'nav_state') if field not in data]
            if missing:
                result['warnings'].append('vehicle_status instance %s missing fields: %s' %
                                          (dataset.multi_id, ', '.join(missing)))
            if 'timestamp' not in data:
                continue
            result['flight_events'].extend(_state_transition_events(data, dataset.multi_id))
        return result
    except ULogImportError:
        raise
    except (OSError, ValueError, TypeError, KeyError, IndexError, struct.error, OverflowError) as exc:
        raise ULogImportError('invalid or unreadable ULog: %s' % exc) from exc
