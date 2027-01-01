"""Bounded mapping of selected PX4 ULog records."""
import math
import struct
import re


RESET_DELTAS = ('delta_xy', 'delta_z', 'delta_vxy', 'delta_vz', 'delta_heading')
RESET_COUNTERS = ('xy_reset_counter', 'z_reset_counter', 'vxy_reset_counter',
                  'vz_reset_counter', 'heading_reset_counter')
ATTITUDE_COMPONENTS = tuple('q[%d]' % i for i in range(4))
ATTITUDE_RESET_COMPONENTS = tuple('delta_q_reset[%d]' % i for i in range(4))
COMMAND_TOPICS = ('vehicle_attitude_setpoint', 'vehicle_rates_setpoint',
                  'actuator_controls_0', 'actuator_outputs')


def _command_value(value):
    """Convert pyulog/numpy values to JSON-safe scalars and lists."""
    if hasattr(value, 'tolist'):
        value = value.tolist()
    if isinstance(value, (list, tuple)):
        return [_command_value(item) for item in value]
    if hasattr(value, 'item'):
        value = value.item()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, (int, float, bool, str)) or value is None:
        return value
    raise ULogImportError('unsupported decoded command field value type')


def _command_field_unit(topic, field):
    """Return documented interpretation for a small, explicit field subset."""
    if topic == 'vehicle_attitude_setpoint':
        if field in ('roll_body', 'pitch_body', 'yaw_body'):
            return 'rad_ned'
        if field == 'yaw_sp_move_rate':
            return 'rad/s'
        if field.startswith('q_d['):
            return 'unitless_quaternion_ned_from_frd_component'
        if field.startswith('thrust_body['):
            return 'normalized_-1_to_1_body_frd'
    elif topic == 'vehicle_rates_setpoint':
        if field in ('roll', 'pitch', 'yaw'):
            return 'rad/s_body_frd'
        if field.startswith('thrust_body['):
            return 'normalized_-1_to_1_body_ned_frd_axes_negative_z_up'
    elif topic == 'actuator_outputs':
        if field.startswith('output['):
            return 'vehicle_configured_natural_output_units'
        if field == 'noutputs':
            return 'count'
    return None


def _command_inventory(datasets):
    """Preserve raw command-channel records, distinct from estimator topics."""
    records = []
    for dataset in datasets:
        topic, data = dataset.name, dataset.data
        if 'timestamp' not in data:
            records.append({'topic': topic, 'instance': int(dataset.multi_id),
                            'missing_fields': ['timestamp'], 'unsupported_fields': [], 'samples': []})
            continue
        count = len(data['timestamp'])
        if any(len(values) != count for values in data.values()):
            raise ULogImportError('inconsistent command-channel field lengths')
        fields = [field for field in data if field not in ('timestamp', 'timestamp_sample')]
        has_sample_time = 'timestamp_sample' in data
        record = {'topic': topic, 'instance': int(dataset.multi_id),
                  'fields': fields,
                  'field_units': {field: _command_field_unit(topic, field) for field in fields
                                  if _command_field_unit(topic, field) is not None},
                  'unsupported_fields': [field for field in fields
                                         if _command_field_unit(topic, field) is None],
                  'samples': []}
        for index in range(count):
            sample = {'timestamp_us': int(data['timestamp'][index]),
                      'fields': {field: _command_value(data[field][index]) for field in fields}}
            if has_sample_time:
                sample['timestamp_sample_us'] = int(data['timestamp_sample'][index])
            record['samples'].append(sample)
        records.append(record)
    return records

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


def _clock_stream(path, clock, unit, timestamps):
    """Summarize one timestamp stream without sorting or converting it."""
    values = [int(value) for value in timestamps]
    decreases = [index for index in range(1, len(values)) if values[index] < values[index - 1]]
    duplicates = [index for index in range(1, len(values)) if values[index] == values[index - 1]]
    monotonicity = ('insufficient_samples' if len(values) < 2 else
                    'non_monotonic' if decreases else
                    'non_decreasing_with_duplicates' if duplicates else 'strictly_increasing')
    return {
        'path': path, 'clock': clock, 'unit': unit, 'count': len(values),
        'range': {'min': min(values), 'max': max(values)} if values else None,
        'monotonicity': monotonicity,
        'decrease_indices': decreases, 'duplicate_indices': duplicates,
    }


def _clock_inventory(streams):
    """Group summaries by clock label, never assuming equal-looking units align."""
    domains = {}
    for stream in streams:
        domain = domains.setdefault(stream['clock'], {'clock': stream['clock'], 'unit': stream['unit'], 'streams': []})
        if domain['unit'] != stream['unit']:
            raise ULogImportError('clock domain has inconsistent timestamp units')
        domain['streams'].append(stream)
    return {'alignment': 'unmapped_domains_are_not_comparable', 'domains': list(domains.values())}


def _require_explicit_clock_mapping(source_clock, target_clock, mapping=None):
    """Reject clock conversion unless a caller supplies a declared mapping."""
    if source_clock != target_clock and (not isinstance(mapping, dict) or not mapping):
        raise ULogImportError('clock conversion requires an explicit mapping')


def _import_clock_inventory(result):
    streams = []
    def add(path, values, clock='px4_boot_us_unaligned'):
        streams.append(_clock_stream(path, clock, 'us', values))
    for group, records in (('instances', result['instances']),
                           ('attitude_instances', result['attitude_instances']),
                           ('command_channels', result['command_channels'])):
        for record in records:
            prefix = '%s[%s]' % (group, record['instance']) if 'instance' in record else group
            samples = record.get('samples', [])
            add(prefix + '.samples[].timestamp_us', [sample['timestamp_us'] for sample in samples])
            if group != 'instances':
                sample_times = [sample['timestamp_sample_us'] for sample in samples if 'timestamp_sample_us' in sample]
                if sample_times:
                    add(prefix + '.samples[].timestamp_sample_us', sample_times)
    if result['flight_events']:
        add('flight_events[].timestamp_us', [event['timestamp_us'] for event in result['flight_events']])
        state_times = [event['state_entered_timestamp_us'] for event in result['flight_events'] if 'state_entered_timestamp_us' in event]
        if state_times:
            add('flight_events[].state_entered_timestamp_us', state_times)
    if result['dropouts']:
        add('dropouts[].timestamp_us', [dropout['timestamp_us'] for dropout in result['dropouts']])
    return _clock_inventory(streams)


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


_PRIVACY_KEYS = {
    'lat', 'latitude', 'latitude_deg', 'lon', 'lng', 'longitude', 'longitude_deg',
    'gps', 'gps_position', 'global_position', 'geotag', 'geolocation', 'coordinates',
    'sys_uuid', 'system_uuid', 'uuid', 'serial', 'serial_number', 'device_id',
    'vehicle_id', 'hardware_id', 'board_id', 'product_id', 'user_id', 'email',
    'name', 'full_name', 'display_name', 'first_name', 'last_name',
    'pilot', 'pilot_name', 'operator', 'operator_name', 'user', 'user_name',
    'callsign', 'uid', 'user_id', 'account_id',
    'hostname', 'sys_name', 'vehicle_name', 'file_name', 'filename', 'path',
    'source_path', 'metadata', 'custom_data', 'credential', 'credentials',
    'password', 'passwd', 'secret', 'token', 'access_token', 'refresh_token',
    'api_key', 'apikey', 'private_key', 'authorization', 'auth',
}

_PRIVACY_PREFIXES = ('gps_', 'lat_', 'lon_', 'lng_', 'latitude_', 'longitude_',
                     'name_', 'operator_', 'pilot_', 'user_', 'credential_',
                     'secret_', 'token_', 'password_', 'private_key_', 'auth_',
                     'path_', 'file_')


def privacy_safe_export(value):
    """Recursively remove common geographic and identifying metadata keys.

    This is a defense-in-depth export filter, not a guarantee of anonymity.
    """
    if isinstance(value, dict):
        clean = {}
        for key, item in value.items():
            normalized = re.sub(r'[^a-z0-9]+', '_', str(key).lower()).strip('_')
            if (normalized in _PRIVACY_KEYS or normalized.startswith(_PRIVACY_PREFIXES)
                    or normalized.endswith(('_path', '_file', '_directory', '_latitude',
                                            '_longitude', '_lat', '_lon', '_lng'))):
                continue
            clean[key] = privacy_safe_export(item)
        return clean
    if isinstance(value, list):
        return [privacy_safe_export(item) for item in value]
    if isinstance(value, tuple):
        return [privacy_safe_export(item) for item in value]
    return value


def public_safe_bundle(recording):
    """Wrap filtered data with policy and honest, non-anonymity attribution."""
    return {
        'format': 'aerotrace-public-safe-ulog-export',
        'version': 1,
        'redaction_policy': {
            'recursive_key_filter': True,
            'removed_categories': ['global coordinates and GPS', 'identity and account identifiers',
                                   'credentials', 'source paths and metadata containers'],
            'retained_local_position': 'PX4 local NED values may remain and can aid inference',
            'limitations': 'Key-based filtering does not detect unknown aliases or identifying text in values; this is not an anonymity guarantee or sharing approval.',
        },
        'attribution': {
            'recording_source': 'Not supplied; identify and verify recording attribution and redistribution rights before publication.',
            'format_reference': 'PX4 ULog format documentation: https://docs.px4.io/main/en/dev_log/ulog_file_format',
        },
        'recording': privacy_safe_export(recording),
    }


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
        log = ULog(str(path), message_name_filter_list=['vehicle_local_position', 'vehicle_attitude', 'vehicle_status'] + list(COMMAND_TOPICS))
        if log.file_corruption:
            raise ULogImportError('decoder reported file corruption')
        datasets = [d for d in log.data_list if d.name == 'vehicle_local_position']
        attitude_datasets = [d for d in log.data_list if d.name == 'vehicle_attitude']
        status_datasets = [d for d in log.data_list if d.name == 'vehicle_status']
        command_datasets = [d for d in log.data_list if d.name in COMMAND_TOPICS]
        dropouts = _dropout_inventory(log.dropouts)
        result = {'source': 'recorded_ulog', 'clock': 'px4_boot_us_unaligned',
                  'frame': 'px4_local_ned', 'units': {'timestamp': 'us', 'position': 'm', 'velocity': 'm/s'},
                  'event_enum_definition': PX4_VEHICLE_STATUS_DEFINITION,
                  'instances': [], 'attitude_instances': [], 'command_channels': [],
                  'flight_events': [], 'warnings': [],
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
        present_command_topics = {dataset.name for dataset in command_datasets}
        result['command_channels'] = _command_inventory(command_datasets)
        for topic in COMMAND_TOPICS:
            if topic not in present_command_topics:
                result['warnings'].append('%s topic missing or empty' % topic)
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
        result['clock_inventory'] = _import_clock_inventory(result)
        return result
    except ULogImportError:
        raise
    except (OSError, ValueError, TypeError, KeyError, IndexError, struct.error, OverflowError) as exc:
        raise ULogImportError('invalid or unreadable ULog: %s' % exc) from exc
