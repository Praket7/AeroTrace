import base64
import unittest
from datetime import datetime, timezone

from PIL import Image
import io
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

from scripts.publish_live import encode_jpeg, fetch_json, snapshot, validate_urls


def frame():
    raw = bytes([255, 0, 0] * 4)
    return {'width_px': 2, 'height_px': 2, 'step_bytes': 6, 'encoding': 'rgb8', 'data_base64': base64.b64encode(raw).decode(),
            'source_time_ns': 10, 'source_clock': 'gazebo', 'frame_id': 'topic@sample-1042', 'topic': '/world/default/model/x500/link/camera_link/sensor/mono_cam/image', 'coordinate_frame_id': 'camera_optical'}


class PublisherTests(unittest.TestCase):
    def test_reads_fake_loopback_native_http(self):
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                payload = json.dumps({'camera_status': {'status': 'live'}}).encode()
                self.send_response(200); self.send_header('Content-Length', str(len(payload))); self.end_headers(); self.wfile.write(payload)
            def log_message(self, *_args): pass
        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        worker = Thread(target=server.serve_forever, daemon=True); worker.start()
        try:
            import urllib.request
            result = fetch_json(urllib.request.build_opener(), f'http://127.0.0.1:{server.server_port}/api/native', 1)
            self.assertEqual(result['camera_status']['status'], 'live')
        finally:
            server.shutdown(); worker.join(); server.server_close()

    def test_encodes_rgb_and_caps_dimensions(self):
        result = encode_jpeg(frame())
        image = Image.open(io.BytesIO(base64.b64decode(result['base64'])))
        self.assertEqual(image.format, 'JPEG')
        self.assertEqual((result['width_px'], result['height_px']), (2, 2))
        self.assertEqual(result['frame_id'], 'topic@sample-1042')
        self.assertEqual(result['topic'], frame()['topic'])
        self.assertEqual(result['coordinate_frame_id'], 'camera_optical')

    def test_only_fresh_live_streams_publish(self):
        arrival = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
        native = {'camera_status': {'status': 'live'}, 'telemetry_status': {'status': 'live'}, 'camera': {**frame(), 'arrival_utc': arrival},
                  'telemetry': {'arrival_utc': arrival, 'source_time_ms': 5, 'source_clock': 'px4', 'position_m': [1, 2, 3], 'velocity_m_s': [0, 0, 0]}}
        result = snapshot(native)
        self.assertEqual(result['telemetry']['frame'], 'LOCAL_NED')
        native['camera_status']['status'] = 'stale'
        with self.assertRaises(ValueError): snapshot(native)

    def test_matching_camera_info_scales_to_published_dimensions(self):
        arrival = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
        f = {**frame(), 'width_px': 2000, 'height_px': 1000, 'step_bytes': 6000, 'topic': '/cam/image',
             'data_base64': base64.b64encode(bytes([80, 90, 100]) * 2000 * 1000).decode(), 'topic': '/cam/image'}
        info = {'topic': '/cam/info', 'image_topic': '/cam/image', 'width_px': 2000, 'height_px': 1000, 'frame_id': 'camera_optical',
                'k': [1000, 0, 1000, 0, 900, 500, 0, 0, 1], 'distortion': [0.1], 'arrival_utc': arrival, 'provenance': 'gazebo_transport'}
        native = {'camera_status': {'status': 'live', 'topic': '/cam/image'}, 'telemetry_status': {'status': 'live'}, 'camera': {**f, 'arrival_utc': arrival},
                  'camera_info': info, 'camera_info_status': {'status': 'live'},
                  'telemetry': {'arrival_utc': arrival, 'source_time_ms': 5, 'source_clock': 'px4', 'position_m': [1, 2, 3], 'velocity_m_s': [0, 0, 0]}}
        result = snapshot(native)
        self.assertEqual((result['image']['width_px'], result['image']['height_px']), (960, 480))
        self.assertEqual(result['image']['frame_id'], 'topic@sample-1042')
        self.assertEqual(result['image']['coordinate_frame_id'], 'camera_optical')
        self.assertEqual(result['camera_info']['k'][0:6], [480, 0, 480, 0, 432, 240])
        self.assertEqual(result['camera_info']['published_frame_id'], 'topic@sample-1042')
        self.assertEqual(result['camera_info']['published_coordinate_frame_id'], 'camera_optical')
        for bad in [dict(info, frame_id='other'), dict(info, image_topic='/wrong'), dict(info, k=[1]), dict(info, arrival_utc='bad')]:
            degraded = snapshot({**native, 'camera_info': bad})
            self.assertEqual(degraded['image']['frame_id'], 'topic@sample-1042')
            self.assertEqual(degraded['telemetry']['frame'], 'LOCAL_NED')
            self.assertEqual(degraded['camera_info_status']['status'], 'unavailable')

    def test_stale_or_missing_camera_info_does_not_stop_image_or_telemetry(self):
        arrival = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
        f = {**frame(), 'arrival_utc': arrival}
        native = {'camera_status': {'status': 'live', 'topic': f['topic']}, 'telemetry_status': {'status': 'live'}, 'camera': f,
                  'telemetry': {'arrival_utc': arrival, 'source_time_ms': 5, 'source_clock': 'px4', 'position_m': [1, 2, 3], 'velocity_m_s': [0, 0, 0]}}
        for sample in [native, {**native, 'camera_info': {'arrival_utc': '2000-01-01T00:00:00Z'}, 'camera_info_status': {'status': 'live'}}]:
            result = snapshot(sample)
            self.assertEqual(result['image']['frame_id'], f['frame_id'])
            self.assertEqual(result['camera_info_status']['status'], 'unavailable')

    def test_url_policy(self):
        validate_urls('http://127.0.0.1:8765/api/native', 'https://example.com/api/live')
        with self.assertRaises(ValueError): validate_urls('http://example.com/api/native', 'https://example.com/api/live')
        with self.assertRaises(ValueError): validate_urls('http://127.0.0.1:8765/api/native', 'http://example.com/api/live')
        with self.assertRaises(ValueError): validate_urls('http://127.0.0.1:8765/other', 'https://example.com/api/live')


if __name__ == '__main__': unittest.main()
