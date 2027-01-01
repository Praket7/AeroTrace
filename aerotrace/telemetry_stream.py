"""Append and read source-timed pose, action, and event records as JSON Lines."""
import json
import math
from datetime import datetime


class TelemetryStreamError(ValueError):
    """A telemetry record or stream is invalid."""


def _text(value, name):
    if not isinstance(value, str) or not value.strip():
        raise TelemetryStreamError(f'{name} must be a nonempty string')


def _finite(value):
    return type(value) is int or (type(value) is float and math.isfinite(value))


def validate_record(record):
    """Validate the version 1 stream contract without converting caller values."""
    if not isinstance(record, dict) or type(record.get('schema_version')) is not int or record['schema_version'] != 1:
        raise TelemetryStreamError('schema_version must be integer 1')
    kind = record.get('kind')
    if kind not in ('pose', 'action', 'event'):
        raise TelemetryStreamError('kind must be pose, action, or event')
    source = record.get('source_time')
    if not isinstance(source, dict) or not _finite(source.get('value')):
        raise TelemetryStreamError('source_time.value must be finite')
    for key in ('unit', 'clock'):
        _text(source.get(key), 'source_time.' + key)
    arrival = record.get('arrival_utc')
    if arrival is not None:
        if not isinstance(arrival, str) or not arrival.endswith('Z'):
            raise TelemetryStreamError('arrival_utc must be UTC ending in Z')
        try:
            datetime.fromisoformat(arrival[:-1] + '+00:00')
        except ValueError as exc:
            raise TelemetryStreamError('invalid arrival_utc') from exc
    _text(record.get('source'), 'source')
    if kind == 'event':
        _text(record.get('name'), 'name')
    else:
        _text(record.get('frame'), 'frame')
        measurements = record.get('measurements')
        if not isinstance(measurements, dict) or not measurements:
            raise TelemetryStreamError('measurements must be nonempty')
        for name, measurement in measurements.items():
            _text(name, 'measurement name')
            if not isinstance(measurement, dict):
                raise TelemetryStreamError('measurement must be an object')
            _text(measurement.get('unit'), 'measurement unit')
            value = measurement.get('value')
            values = value if isinstance(value, list) else [value]
            if not values or any(not _finite(v) for v in values):
                raise TelemetryStreamError('measurement values must be finite numbers')
        if kind == 'pose':
            _text(record.get('body_frame'), 'body_frame')
            _text(record.get('orientation_convention'), 'orientation_convention')
    try:
        json.dumps(record, allow_nan=False)
    except (TypeError, ValueError, OverflowError) as exc:
        raise TelemetryStreamError('record must contain finite JSON values') from exc


def append_record(path, record):
    """Append one validated record; callers serialize concurrent writes."""
    validate_record(record)
    encoded = json.dumps(record, allow_nan=False, separators=(',', ':'), ensure_ascii=True)
    with open(path, 'a+b') as stream:
        stream.seek(0, 2)
        if stream.tell():
            stream.seek(-1, 2)
            if stream.read(1) != b'\n':
                raise TelemetryStreamError('stream ends with an incomplete line')
        stream.write((encoded + '\n').encode('utf-8'))


def read_records(path):
    """Read records in file order, rejecting malformed or incomplete lines."""
    records = []
    with open(path, encoding='utf-8') as stream:
        for line_number, line in enumerate(stream, 1):
            try:
                if not line.endswith('\n'):
                    raise TelemetryStreamError('incomplete line')
                record = json.loads(line)
                validate_record(record)
            except (ValueError, TypeError, OverflowError) as exc:
                raise TelemetryStreamError(f'invalid record at line {line_number}: {exc}') from exc
            records.append(record)
    return records
