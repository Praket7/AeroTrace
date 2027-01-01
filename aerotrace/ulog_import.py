"""Bounded mapping of PX4 ULog vehicle_local_position records."""
import math
import struct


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
            header = stream.read(16)
            # Version 0 is used by historical logs and is accepted by pyulog.
            # Version 1 is the current PX4 format documented in the ULog spec.
            # Do not extend this allowlist to future versions implicitly.
            if len(header) != 16 or header[:7] != b'ULog\x01\x12\x35' or header[7] not in (0, 1):
                raise ULogImportError('invalid or unsupported ULog header')
            while True:
                packet = stream.read(3)
                if not packet:
                    break
                if len(packet) != 3:
                    raise ULogImportError('truncated message header')
                size = struct.unpack('<H', packet[:2])[0]
                if len(stream.read(size)) != size:
                    raise ULogImportError('truncated message payload')
        log = ULog(str(path), message_name_filter_list=['vehicle_local_position'])
        if log.file_corruption:
            raise ULogImportError('decoder reported file corruption')
        datasets = [d for d in log.data_list if d.name == 'vehicle_local_position']
        result = {'source': 'recorded_ulog', 'clock': 'px4_boot_us_unaligned',
                  'frame': 'px4_local_ned', 'units': {'timestamp': 'us', 'position': 'm', 'velocity': 'm/s'},
                  'instances': [], 'warnings': []}
        if not datasets:
            result['warnings'].append('vehicle_local_position topic missing or empty')
        for dataset in datasets:
            data = dataset.data
            required = ('timestamp', 'x', 'y', 'z', 'vx', 'vy', 'vz', 'xy_valid', 'z_valid', 'v_xy_valid', 'v_z_valid')
            missing = [key for key in required if key not in data]
            instance = {'instance': int(dataset.multi_id), 'missing_fields': missing, 'samples': []}
            result['instances'].append(instance)
            if 'timestamp' not in data:
                result['warnings'].append('instance %s missing timestamp; samples unavailable' % dataset.multi_id)
                continue
            count = len(data['timestamp'])
            if any(len(data[key]) != count for key in required if key in data):
                raise ULogImportError('inconsistent field lengths')
            for i in range(count):
                sample = {'timestamp_us': int(data['timestamp'][i]), 'position_ned_m': [], 'velocity_ned_m_s': [], 'unavailable': []}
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
        return result
    except ULogImportError:
        raise
    except (OSError, ValueError, TypeError, KeyError, IndexError, struct.error, OverflowError) as exc:
        raise ULogImportError('invalid or unreadable ULog: %s' % exc) from exc
