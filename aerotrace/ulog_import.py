"""Bounded mapping of PX4 ULog vehicle_local_position records."""
import math
import struct


RESET_DELTAS = ('delta_xy', 'delta_z', 'delta_vxy', 'delta_vz', 'delta_heading')
RESET_COUNTERS = ('xy_reset_counter', 'z_reset_counter', 'vxy_reset_counter',
                  'vz_reset_counter', 'heading_reset_counter')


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
        log = ULog(str(path), message_name_filter_list=['vehicle_local_position'])
        if log.file_corruption:
            raise ULogImportError('decoder reported file corruption')
        datasets = [d for d in log.data_list if d.name == 'vehicle_local_position']
        dropouts = _dropout_inventory(log.dropouts)
        result = {'source': 'recorded_ulog', 'clock': 'px4_boot_us_unaligned',
                  'frame': 'px4_local_ned', 'units': {'timestamp': 'us', 'position': 'm', 'velocity': 'm/s'},
                  'instances': [], 'warnings': [],
                  'dropouts': dropouts,
                  'missing_data': {'recorded_dropout_count': len(dropouts),
                                   'recorded_dropout_duration_ms': sum(d['duration_ms'] for d in dropouts),
                                   'unavailable_component_counts': {}}}
        if not datasets:
            result['warnings'].append('vehicle_local_position topic missing or empty')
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
        return result
    except ULogImportError:
        raise
    except (OSError, ValueError, TypeError, KeyError, IndexError, struct.error, OverflowError) as exc:
        raise ULogImportError('invalid or unreadable ULog: %s' % exc) from exc
