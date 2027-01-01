"""Bounded durable sink for live camera, telemetry, and policy observations."""
import hashlib
import json
import os
from pathlib import Path
from queue import Full, Queue
import threading

from aerotrace.recording_lifecycle import inspect, recover_interrupted, start, stop


class LiveRecorder:
    """Persist source observations through a bounded queue; overflow is counted."""
    def __init__(self, root, manifest, started_utc, *, capacity=128):
        if type(capacity) is not int or capacity < 1:
            raise ValueError('capacity must be a positive integer')
        self.path = start(root, manifest, started_utc)
        self.queue = Queue(maxsize=capacity)
        self._lock = threading.Lock()
        self._dropped = 0
        self._error = None
        self._closed = False
        self._worker = threading.Thread(target=self._write_loop, daemon=True)
        self._worker.start()

    def submit(self, kind, payload):
        if kind not in ('camera', 'telemetry', 'policy'):
            raise ValueError('unsupported recording kind')
        with self._lock:
            if self._closed:
                raise RuntimeError('recorder is closed')
            if self._error:
                raise RuntimeError('recorder writer failed') from self._error
            try:
                self.queue.put_nowait((kind, payload))
                return True
            except Full:
                self._dropped += 1
                return False

    def record_camera(self, frame):
        data = bytes(frame.data)
        digest = hashlib.sha256(data).hexdigest()
        return self.submit('camera', {'data': data, 'record': {
            'topic': frame.topic, 'frame_id': frame.frame_id,
            'source_time_ns': frame.source_time_ns, 'source_clock': frame.source_clock,
            'arrival_utc': frame.arrival_utc, 'provenance': frame.provenance,
            'width_px': frame.width_px, 'height_px': frame.height_px,
            'step_bytes': frame.step_bytes, 'encoding': frame.encoding,
            'sha256': digest}})

    def record_telemetry(self, sample):
        return self.submit('telemetry', dict(vars(sample)))

    def record_policy(self, *, timestamp_utc, request, response, provenance='policy_adapter'):
        return self.submit('policy', {'timestamp_utc': timestamp_utc, 'request': request,
                                      'response': response, 'provenance': provenance})

    def _write_loop(self):
        try:
            with (self.path / 'events.jsonl').open('ab', buffering=0) as events:
                while True:
                    item = self.queue.get()
                    try:
                        if item is None:
                            return
                        kind, payload = item
                        record = payload
                        if kind == 'camera':
                            data = payload['data']
                            name = payload['record']['sha256'] + '.bin'
                            target = self.path / 'camera' / name
                            target.parent.mkdir(exist_ok=True)
                            if not target.exists():
                                with target.open('xb') as stream:
                                    stream.write(data)
                                    os.fsync(stream.fileno())
                            record = {**payload['record'], 'artifact': f'camera/{name}'}
                        line = json.dumps({'kind': kind, **record}, sort_keys=True,
                                          separators=(',', ':'), allow_nan=False).encode() + b'\n'
                        events.write(line)
                        os.fsync(events.fileno())
                    finally:
                        self.queue.task_done()
        except BaseException as exc:
            with self._lock:
                self._error = exc

    @property
    def dropped(self):
        with self._lock:
            return self._dropped

    def close(self, ended_utc):
        with self._lock:
            if self._closed:
                raise RuntimeError('recorder is closed')
            self._closed = True
        self.queue.join()
        self.queue.put(None)
        self._worker.join()
        if self._error:
            raise RuntimeError('recorder writer failed') from self._error
        stop(self.path, ended_utc)
        _write_status(self.path, {'status': 'complete', 'ended_utc': ended_utc,
                                  'dropped_queue_records': self.dropped})


def _write_status(path, status):
    target = Path(path) / 'recording-status.json'
    temporary = target.with_suffix('.tmp')
    with temporary.open('w', encoding='utf-8') as stream:
        json.dump(status, stream, sort_keys=True)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, target)


def recover(path, observed_utc):
    """Finalize lifecycle after process loss, preserving all already synced events."""
    state = inspect(path)
    if state['status'] != 'incomplete':
        raise ValueError('run is not recoverable')
    recover_interrupted(path, observed_utc)
    _write_status(path, {'status': 'interrupted', 'observed_utc': observed_utc,
                         'dropped_queue_records': None})
