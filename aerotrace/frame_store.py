"""Local recorded frame store; timestamps and image bytes are caller supplied."""
import hashlib
import json
import sqlite3
from dataclasses import asdict
from datetime import datetime

from aerotrace.frame_identity import CapturedFrame, DeliveredFrame


class FrameStoreError(ValueError):
    """A frame record is invalid, missing, or corrupt."""


def _utc(value):
    if not isinstance(value, str) or not value.endswith('Z'):
        raise FrameStoreError('delivery_utc must be a UTC timestamp ending in Z')
    try:
        datetime.fromisoformat(value[:-1] + '+00:00')
    except ValueError as exc:
        raise FrameStoreError('invalid delivery_utc') from exc


def _image(data, width_px, height_px, step_bytes, encoding):
    if not isinstance(data, bytes) or any(type(x) is not int or x <= 0 for x in (width_px, height_px, step_bytes)):
        raise FrameStoreError('invalid image bytes or dimensions')
    if not isinstance(encoding, str) or not encoding.strip() or len(data) != step_bytes * height_px:
        raise FrameStoreError('invalid image encoding or byte length')
    return {'width_px': width_px, 'height_px': height_px, 'step_bytes': step_bytes, 'encoding': encoding}


def _digest(data):
    return hashlib.sha256(data).hexdigest()


class FrameStore:
    """SQLite store with immutable capture/delivery IDs and verified byte lookup."""

    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.execute('PRAGMA foreign_keys = ON')
        with self.db:
            self.db.execute('CREATE TABLE IF NOT EXISTS captures (id TEXT PRIMARY KEY, metadata TEXT NOT NULL, sha256 TEXT NOT NULL, image BLOB NOT NULL)')
            self.db.execute('CREATE TABLE IF NOT EXISTS deliveries (id TEXT PRIMARY KEY, capture_id TEXT NOT NULL REFERENCES captures(id), metadata TEXT NOT NULL, sha256 TEXT NOT NULL, image BLOB NOT NULL)')

    def close(self):
        self.db.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def record_capture(self, capture):
        if not isinstance(capture, CapturedFrame):
            raise FrameStoreError('capture identity required')
        frame = capture.frame
        _image(frame.data, frame.width_px, frame.height_px, frame.step_bytes, frame.encoding)
        if type(frame.source_time_ns) is not int or frame.source_time_ns < 0 or not isinstance(frame.source_clock, str) or not frame.source_clock.strip():
            raise FrameStoreError('source time in nanoseconds and clock domain required')
        _utc(frame.arrival_utc)
        metadata = asdict(frame)
        del metadata['data']
        with self.db:
            self.db.execute('INSERT INTO captures VALUES (?, ?, ?, ?)',
                            (capture.capture_id, json.dumps(metadata, sort_keys=True), _digest(frame.data), frame.data))

    def record_delivery(self, delivery, data, *, width_px, height_px, step_bytes, encoding, delivery_utc):
        if not isinstance(delivery, DeliveredFrame):
            raise FrameStoreError('delivery identity required')
        metadata = _image(data, width_px, height_px, step_bytes, encoding)
        _utc(delivery_utc)
        metadata.update(delivery_utc=delivery_utc, operations=list(delivery.lineage.operations))
        capture_id = delivery.lineage.capture.capture_id
        # Do not allow a delivery to point at a different capture with the same ID.
        recorded = self.get_capture(capture_id)
        original = delivery.lineage.capture.frame
        expected = asdict(original)
        del expected['data']
        if recorded['metadata'] != expected or recorded['image'] != original.data:
            raise FrameStoreError('delivery capture does not match stored capture')
        with self.db:
            self.db.execute('INSERT INTO deliveries VALUES (?, ?, ?, ?, ?)',
                            (delivery.delivery_id, capture_id, json.dumps(metadata, sort_keys=True), _digest(data), data))

    def _get(self, table, identity):
        row = self.db.execute(f'SELECT * FROM {table} WHERE id = ?', (identity,)).fetchone()
        if row is None:
            raise FrameStoreError(f'{table} record not found')
        if table == 'captures':
            record_id, metadata, digest, image = row
            result = {'capture_id': record_id}
        else:
            record_id, capture_id, metadata, digest, image = row
            result = {'delivery_id': record_id, 'capture_id': capture_id}
        if not isinstance(image, bytes) or _digest(image) != digest:
            raise FrameStoreError(f'{table} image checksum mismatch')
        try:
            metadata = json.loads(metadata)
            _image(image, metadata['width_px'], metadata['height_px'], metadata['step_bytes'], metadata['encoding'])
        except (ValueError, TypeError, KeyError) as exc:
            raise FrameStoreError(f'{table} metadata is corrupt') from exc
        result.update(metadata=metadata, sha256=digest, image=image)
        return result

    def get_capture(self, capture_id):
        return self._get('captures', capture_id)

    def get_delivery(self, delivery_id):
        result = self._get('deliveries', delivery_id)
        self.get_capture(result['capture_id'])
        return result
