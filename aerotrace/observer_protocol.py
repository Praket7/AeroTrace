"""Version 1 local observer telemetry messages, independent of transport."""
import json
import math

VERSION = 1
MAX_SAFE_INTEGER = 2**53 - 1


class ProtocolError(ValueError):
    """Invalid message or incompatible observer client."""


def negotiate(client_versions):
    """Select the only supported version, or reject an incompatible client."""
    if not isinstance(client_versions, list) or not client_versions or any(
        type(v) is not int or v < 1 for v in client_versions
    ) or len(set(client_versions)) != len(client_versions):
        raise ProtocolError('invalid client versions')
    if VERSION not in client_versions:
        raise ProtocolError('no compatible observer protocol version')
    return VERSION


def _object(value, fields, name):
    if not isinstance(value, dict) or set(value) != set(fields):
        raise ProtocolError('invalid ' + name + ' fields')


def _label(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ProtocolError('invalid ' + name)


def _vector(value, name):
    if not isinstance(value, list) or len(value) != 3:
        raise ProtocolError('invalid ' + name)
    for component in value:
        if type(component) not in (int, float):
            raise ProtocolError('invalid ' + name)
        try:
            finite = math.isfinite(component)
        except OverflowError:
            finite = False
        if not finite:
            raise ProtocolError('invalid ' + name)


def validate(message, client_versions):
    """Validate an observer telemetry envelope against client capabilities."""
    selected = negotiate(client_versions)
    _object(message, ('version', 'type', 'source', 'timestamp', 'payload'), 'envelope')
    if type(message['version']) is not int or message['version'] != selected:
        raise ProtocolError('incompatible message version')
    if message['type'] != 'local_position':
        raise ProtocolError('unsupported message type')
    source = message['source']
    _object(source, ('kind', 'id', 'mode'), 'source')
    if source['kind'] not in ('gazebo', 'px4', 'fixture'):
        raise ProtocolError('invalid source kind')
    if source['mode'] not in ('live', 'recorded', 'synthetic'):
        raise ProtocolError('invalid source mode')
    if (source['kind'] == 'fixture') != (source['mode'] == 'synthetic'):
        raise ProtocolError('synthetic data must be labeled as a fixture')
    _label(source['id'], 'source id')
    stamp = message['timestamp']
    _object(stamp, ('clock', 'value', 'unit', 'arrival_utc'), 'timestamp')
    _label(stamp['clock'], 'source clock')
    if type(stamp['value']) is not int or not 0 <= stamp['value'] <= MAX_SAFE_INTEGER:
        raise ProtocolError('invalid timestamp value')
    if stamp['unit'] not in ('ns', 'us', 'ms', 's'):
        raise ProtocolError('invalid timestamp unit')
    # Reuse the recording contract's UTC timestamp validation.
    from aerotrace.schema import _utc
    try:
        _utc(stamp['arrival_utc'])
    except (ValueError, TypeError) as exc:
        raise ProtocolError('invalid arrival timestamp') from exc
    payload = message['payload']
    _object(payload, ('reference_frame', 'position_m', 'velocity_m_s'), 'payload')
    _label(payload['reference_frame'], 'reference frame')
    _vector(payload['position_m'], 'position')
    _vector(payload['velocity_m_s'], 'velocity')
    return message


def encode(message, client_versions):
    return json.dumps(validate(message, client_versions), allow_nan=False, separators=(',', ':'))


def decode(data, client_versions):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ProtocolError('duplicate JSON key')
            result[key] = value
        return result
    try:
        message = json.loads(data, object_pairs_hook=unique,
                             parse_constant=lambda value: (_ for _ in ()).throw(ProtocolError('invalid JSON number')))
    except (ValueError, TypeError, UnicodeDecodeError) as exc:
        raise ProtocolError('invalid JSON message') from exc
    return validate(message, client_versions)
