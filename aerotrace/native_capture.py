"""Join native camera and PX4 receiver samples to the durable run recorder.

The adapters expose separate source clocks. This module preserves those clocks
and reports freshness; it deliberately does not align timestamps or coordinates.
"""
import time


class NativeCaptureSession:
    def __init__(self, camera, telemetry, recorder, *, stale_after_s=1.0,
                 monotonic=time.monotonic):
        if type(stale_after_s) not in (int, float) or stale_after_s <= 0:
            raise ValueError('stale_after_s must be positive')
        self.camera = camera
        self.telemetry = telemetry
        self.recorder = recorder
        self.stale_after_s = float(stale_after_s)
        self._monotonic = monotonic
        self._last_camera = None
        self._last_telemetry = None
        self._started = False

    def start(self):
        if self._started:
            raise RuntimeError('capture session already started')
        self.camera.start()
        self._started = True
        return self

    def poll(self):
        if not self._started:
            raise RuntimeError('capture session is not started')
        now = self._monotonic()
        frame = self.camera.receive(timeout=0)
        if frame is not None:
            self.recorder.record_camera(frame)
            self._last_camera = now
        result = self.telemetry.recv(timeout=0.001)
        sample = getattr(result, 'sample', None)
        if sample is not None:
            self.recorder.record_telemetry(sample)
            self._last_telemetry = now
        return self.status(now=now)

    def status(self, *, now=None):
        now = self._monotonic() if now is None else now
        camera_stats = self.camera.stats()
        return {
            'camera': _freshness(camera_stats.status, camera_stats.reason,
                                 self._last_camera, now, self.stale_after_s),
            'telemetry': _freshness('receiving', None, self._last_telemetry,
                                    now, self.stale_after_s),
            'clock_mapping': 'unavailable',
            'coordinate_calibration': 'unavailable',
            'policy_input_verified': False,
        }

    def close(self):
        if self._started:
            self.camera.close()
            self._started = False


def _freshness(transport, reason, last, now, stale_after_s):
    if transport in ('disconnected', 'stopped'):
        return {'status': 'disconnected', 'reason': reason}
    if last is None:
        return {'status': 'waiting', 'age_s': None}
    age = max(0.0, now - last)
    return {'status': 'live' if age <= stale_after_s else 'stale', 'age_s': age}
