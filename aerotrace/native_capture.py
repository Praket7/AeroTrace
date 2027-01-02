"""Join native camera and PX4 receiver samples to the durable run recorder.

The adapters expose separate source clocks. This module preserves those clocks
and reports freshness; it deliberately does not align timestamps or coordinates.
"""
import time
import base64
import threading
from datetime import datetime, timezone


class NativeCaptureSession:
    def __init__(self, camera, telemetry, recorder, *, camera_info=None, registration=None, stale_after_s=1.0,
                 monotonic=time.monotonic):
        if type(stale_after_s) not in (int, float) or stale_after_s <= 0:
            raise ValueError('stale_after_s must be positive')
        self.camera = camera
        self.telemetry = telemetry
        self.recorder = recorder
        self.camera_info = camera_info
        self.registration = registration
        self.stale_after_s = float(stale_after_s)
        self._monotonic = monotonic
        self._last_camera = None
        self._last_telemetry = None
        self._latest_frame = None
        self._latest_camera_info = None
        self._last_camera_info = None
        self._latest_sample = None
        self._latest_frame_recorded = False
        self._latest_telemetry_recorded = False
        self._frame_generation = 0
        self._started = False
        self._camera_info_starter = None

    def start(self):
        if self._started:
            raise RuntimeError('capture session already started')
        self.camera.start()
        if self.camera_info is not None:
            self._camera_info_starter = threading.Thread(target=self.camera_info.start,
                                                         name='aerotrace-camera-info-start', daemon=True)
            self._camera_info_starter.start()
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
        if self.camera_info is not None:
            info = self.camera_info.receive(timeout=0)
            if info is not None:
                self._latest_camera_info = info
                self._last_camera_info = now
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
        camera_info = _freshness(self.camera_info.stats().status, self.camera_info.stats().reason,
                                 self._last_camera_info, now, self.stale_after_s) if self.camera_info else {'status': 'unavailable'}
        if camera['status'] == 'disconnected':
            camera['recovery'] = ('Check that Gazebo is running and the configured topic has a '
                                  'gz.msgs.Image publisher, then restart capture with the verified topic.')
        elif camera['status'] == 'waiting':
            camera['recovery'] = 'Verify the configured topic and wait for its first image message.'
        if telemetry['status'] == 'waiting':
            telemetry['recovery'] = ('Verify PX4 is sending MAVLink v2 LOCAL_POSITION_NED to the '
                                     'configured loopback UDP port and that the dialect is correct.')
        registration = self.registration
        if registration is None:
            registration_state = {'status': 'unavailable', 'reason': 'no validated registration supplied'}
        else:
            instant = datetime.now(timezone.utc)
            try:
                start = datetime.fromisoformat(registration['valid_from_utc'].replace('Z', '+00:00'))
                end = datetime.fromisoformat(registration['valid_until_utc'].replace('Z', '+00:00')) if registration.get('valid_until_utc') else None
                valid = start <= instant and (end is None or instant < end)
            except (KeyError, TypeError, ValueError):
                valid = False
            registration_state = ({'status': 'valid', **registration} if valid else
                                  {'status': 'unavailable', 'reason': 'registration is outside its validity interval'})
        return {
            'camera': camera,
            'telemetry': telemetry,
            'camera_info': camera_info,
            'clock_mapping': 'unavailable',
            'coordinate_calibration': registration_state,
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
            'camera_info_status': state['camera_info'],
            'camera_info': None if self._latest_camera_info is None else {
                'topic': self._latest_camera_info.topic, 'image_topic': getattr(self.camera, 'topic', None),
                'width_px': self._latest_camera_info.width_px,
                'height_px': self._latest_camera_info.height_px, 'frame_id': self._latest_camera_info.frame_id,
                'k': list(self._latest_camera_info.intrinsic_matrix),
                'distortion': list(self._latest_camera_info.distortion),
                'arrival_utc': self._latest_camera_info.arrival_utc,
                'provenance': self._latest_camera_info.provenance,
            },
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
            'coordinate_calibration': state['coordinate_calibration'],
        }
        if after_camera_generation != self._frame_generation:
            snapshot['camera'] = None if frame is None else {
                'status': state['camera']['status'], 'topic': frame.topic,
                'frame_id': frame.frame_id, 'source_time_ns': frame.source_time_ns,
                'coordinate_frame_id': getattr(frame, 'coordinate_frame_id', None),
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
            if self.camera_info is not None:
                self.camera_info.close()
                if self._camera_info_starter is not None:
                    self._camera_info_starter.join(timeout=getattr(self.camera_info, 'timeout_s', 5) + 1)
                    self.camera_info.close()
            self._started = False


def _freshness(transport, reason, last, now, stale_after_s):
    if transport in ('disconnected', 'stopped'):
        return {'status': 'disconnected', 'reason': reason}
    if last is None:
        return {'status': 'waiting', 'age_s': None}
    age = max(0.0, now - last)
    return {'status': 'live' if age <= stale_after_s else 'stale', 'age_s': age}
