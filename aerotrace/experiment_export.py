"""Versioned, portable experiment report and review-note interchange."""
import json


class ExportError(ValueError):
    """The interchange document is malformed or unsupported."""


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ExportError(f'duplicate key: {key}')
        result[key] = value
    return result


def _text(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ExportError(f'{name} must be a nonempty string')
    if any(0xD800 <= ord(c) <= 0xDFFF for c in value):
        raise ExportError(f'{name} contains an unpaired surrogate')


def validate(document):
    if not isinstance(document, dict):
        raise ExportError('document must be an object')
    if type(document.get('version')) is not int or document['version'] != 1:
        raise ExportError('unsupported experiment export version')
    if set(document) != {'format', 'version', 'run_id', 'report_html', 'annotations'}:
        raise ExportError('unexpected or missing document fields')
    if document['format'] != 'aerotrace-experiment-export':
        raise ExportError('unsupported experiment export format')
    _text(document['run_id'], 'run_id')
    _text(document['report_html'], 'report_html')
    if not isinstance(document['annotations'], list):
        raise ExportError('annotations must be an array')
    for note in document['annotations']:
        if not isinstance(note, dict) or set(note) != {'run_id', 'author', 'text', 'time'}:
            raise ExportError('invalid annotation fields')
        for field in ('run_id', 'author', 'text'):
            _text(note[field], field)
        if note['run_id'] != document['run_id']:
            raise ExportError('annotation run_id does not match report')
        stamp = note['time']
        if not isinstance(stamp, dict) or set(stamp) != {'value', 'unit', 'clock'}:
            raise ExportError('invalid annotation time')
        if type(stamp['value']) is not int or not 0 <= stamp['value'] <= 2**53 - 1:
            raise ExportError('time value must be a nonnegative interoperable integer')
        if stamp['unit'] not in ('ns', 'us', 'ms', 's'):
            raise ExportError('unsupported time unit')
        _text(stamp['clock'], 'clock')
    return document


def loads(data):
    try:
        document = json.loads(data, object_pairs_hook=_object,
                              parse_constant=lambda value: (_ for _ in ()).throw(ExportError('invalid JSON number')))
    except (ValueError, UnicodeError) as exc:
        raise ExportError(f'invalid export: {exc}') from exc
    return validate(document)


def dumps(document):
    validate(document)
    return json.dumps(document, ensure_ascii=True, sort_keys=True, indent=2, allow_nan=False) + '\n'
