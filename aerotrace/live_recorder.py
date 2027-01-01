"""Bounded durable sink for live camera, telemetry, and policy observations."""
import hashlib
import json
import os
from pathlib import Path
from queue import Full, Queue
import threading

from aerotrace.recording_lifecycle import inspect, recover_interrupted, start, stop
from aerotrace.run_manifest import verify_run_manifest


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
            'coordinate_frame_id': getattr(frame, 'coordinate_frame_id', None),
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
        failed = False
        normal_exit = False
        fd = None
        try:
            try:
                fd = os.open(self.path / 'events.jsonl', os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o666)
            except Exception as exc:
                with self._lock:
                    self._error = exc
                failed = True
            try:
                while True:
                    item = self.queue.get()
                    try:
                        if item is None:
                            normal_exit = True
                            return
                        if failed:
                            continue
                        kind, payload = item
                        record = payload
                        if kind == 'camera':
                            data = payload['data']
                            name = payload['record']['sha256'] + '.bin'
                            target = self.path / 'camera' / name
                            created_directory = not target.parent.exists()
                            target.parent.mkdir(exist_ok=True)
                            if created_directory:
                                _fsync_directory(self.path)
                            if not _valid_camera_artifact(target, data, payload['record']['sha256']):
                                temporary = target.with_suffix('.tmp')
                                with open(temporary, 'wb') as stream:
                                    offset = 0
                                    while offset < len(data):
                                        written = stream.write(data[offset:])
                                        if written is None or written <= 0:
                                            raise OSError('camera artifact write made no progress')
                                        offset += written
                                    stream.flush()
                                    os.fsync(stream.fileno())
                                if temporary.stat().st_size != len(data) or _hash_file(temporary) != payload['record']['sha256']:
                                    raise OSError('camera artifact verification failed')
                                os.replace(temporary, target)
                                _fsync_directory(target.parent)
                            record = {**payload['record'], 'artifact': f'camera/{name}'}
                        line = json.dumps({'kind': kind, **record}, sort_keys=True,
                                          separators=(',', ':'), allow_nan=False).encode() + b'\n'
                        offset = 0
                        while offset < len(line):
                            written = os.write(fd, line[offset:])
                            if written <= 0:
                                raise OSError('event write made no progress')
                            offset += written
                        os.fsync(fd)
                    except Exception as exc:
                        if not failed:
                            with self._lock:
                                self._error = exc
                            failed = True
                    finally:
                        self.queue.task_done()
            finally:
                pass
        except Exception as exc:
            with self._lock:
                if self._error is None:
                    self._error = exc
        finally:
            # A process-level exception must escape the worker, but queued tasks
            # still need completion accounting so close() cannot wait forever.
            if not normal_exit and self._error is None:
                with self._lock:
                    if self._error is None:
                        self._error = RuntimeError('recorder writer terminated')
            while True:
                try:
                    self.queue.get_nowait()
                except Exception:
                    break
                else:
                    self.queue.task_done()
            if fd is not None:
                try:
                    os.close(fd)
                except OSError:
                    with self._lock:
                        if self._error is None:
                            self._error = OSError('event file close failed')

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
        if not (self.path / 'events.jsonl').is_file():
            raise RuntimeError('recorder event artifact is missing')
        manifest_path = self.path / 'manifest.json'
        if json.loads(manifest_path.read_text(encoding='utf-8')).get('provenance') is not None:
            verify_run_manifest(manifest_path)
        _write_status(self.path, {'status': 'finalizing', 'ended_utc': ended_utc,
                                  'dropped_queue_records': self.dropped})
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
    _fsync_directory(Path(path))


def _hash_file(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def _valid_camera_artifact(path, expected, digest):
    try:
        return path.stat().st_size == len(expected) and _hash_file(path) == digest
    except OSError:
        return False


def _fsync_directory(path):
    directory_fd = os.open(Path(path), os.O_RDONLY)
    try:
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)


def recover(path, observed_utc):
    """Finalize lifecycle after process loss, preserving all already synced events."""
    state = inspect(path)
    if state['status'] != 'incomplete':
        raise ValueError('run is not recoverable')
    recover_interrupted(path, observed_utc)
    _write_status(path, {'status': 'interrupted', 'observed_utc': observed_utc,
                         'dropped_queue_records': None,
                         'recovery_action': ('Review synced events.jsonl and referenced camera artifacts; '
                                             'treat this run as partial evidence and start a new run.')})
