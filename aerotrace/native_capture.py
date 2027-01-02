"""Join native camera and PX4 receiver samples to the durable run recorder.

The adapters expose separate source clocks. This module preserves those clocks
and reports freshness; it deliberately does not align timestamps or coordinates.
"""
import time
import base64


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
        self._latest_frame = None
        self._latest_sample = None
        self._latest_frame_recorded = False
        self._latest_telemetry_recorded = False
        self._frame_generation = 0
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
            accepted = self.recorder.record_camera(frame)
            self._last_camera = now
            self._latest_frame = frame
            self._latest_frame_recorded = accepted is not False
            self._frame_generation += 1
        result = self.telemetry.recv(timeout=0.001)
        sample = getattr(result, 'sample', None)
        if sample is not None:
            accepted = self.recorder.record_telemetry(sample)
            self._last_telemetry = now
            self._latest_sample = sample
            self._latest_telemetry_recorded = accepted is not False
        return self.status(now=now)

    def status(self, *, now=None):
        now = self._monotonic() if now is None else now
        camera_stats = self.camera.stats()
        camera = _freshness(camera_stats.status, camera_stats.reason,
                            self._last_camera, now, self.stale_after_s)
        telemetry = _freshness('receiving', None, self._last_telemetry,
                               now, self.stale_after_s)
        if camera['status'] == 'disconnected':
            camera['recovery'] = ('Check that Gazebo is running and the configured topic has a '
                                  'gz.msgs.Image publisher, then restart capture with the verified topic.')
        elif camera['status'] == 'waiting':
            camera['recovery'] = 'Verify the configured topic and wait for its first image message.'
        if telemetry['status'] == 'waiting':
            telemetry['recovery'] = ('Verify PX4 is sending MAVLink v2 LOCAL_POSITION_NED to the '
                                     'configured loopback UDP port and that the dialect is correct.')
        return {
            'camera': camera,
            'telemetry': telemetry,
            'clock_mapping': 'unavailable',
            'coordinate_calibration': 'unavailable',
            'policy_input_verified': False,
        }

    def workstation_snapshot(self, *, now=None, after_camera_generation=None):
        """JSON-safe latest native observations; source clocks remain unmapped."""
        state = self.status(now=now)
        frame = self._latest_frame
        sample = self._latest_sample
        snapshot = {
            'version': 1,
            'source': 'native_transport',
            'policy_input': {'status': 'unavailable',
                             'reason': 'No mapped and recorded policy delivery is available'},
            'camera_generation': self._frame_generation,
            'camera_status': state['camera'],
            'telemetry': None if sample is None else {
                'status': state['telemetry'], 'source': f'MAVLink {sample.source_system}/{sample.source_component}',
                'source_time_ms': sample.source_time_ms, 'source_clock': sample.source_clock,
                'received_monotonic_s': getattr(sample, 'received_monotonic_s', None),
                'source_age_s': getattr(sample, 'source_age_s', None),
                'arrival_utc': sample.arrival_utc, 'provenance': sample.provenance,
                'frame': sample.frame, 'position_m': list(sample.position_m),
                'velocity_m_s': list(sample.velocity_m_s),
                'recorder_accepted': self._latest_telemetry_recorded,
            },
            'telemetry_status': state['telemetry'],
            'telemetry_recorded': self._latest_telemetry_recorded if sample is not None else False,
            'clock_mapping': 'unavailable',
            'coordinate_calibration': 'unavailable',
        }
        if after_camera_generation != self._frame_generation:
            snapshot['camera'] = None if frame is None else {
                'status': state['camera']['status'], 'topic': frame.topic,
                'frame_id': frame.frame_id, 'source_time_ns': frame.source_time_ns,
                'source_clock': frame.source_clock, 'arrival_utc': frame.arrival_utc,
                'width_px': frame.width_px, 'height_px': frame.height_px,
                'step_bytes': frame.step_bytes, 'encoding': frame.encoding,
                'data_base64': base64.b64encode(frame.data).decode('ascii'),
                'provenance': frame.provenance,
                'recorder_accepted': self._latest_frame_recorded,
            }
        return snapshot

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
