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
            'source_time_ns': 10, 'source_clock': 'gazebo', 'frame_id': 'camera'}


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
        self.assertEqual(result['frame_id'], 'camera')

    def test_only_fresh_live_streams_publish(self):
        arrival = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
        native = {'camera_status': {'status': 'live'}, 'telemetry_status': {'status': 'live'}, 'camera': {**frame(), 'arrival_utc': arrival},
                  'telemetry': {'arrival_utc': arrival, 'source_time_ms': 5, 'source_clock': 'px4', 'position_m': [1, 2, 3], 'velocity_m_s': [0, 0, 0]}}
        result = snapshot(native)
        self.assertEqual(result['telemetry']['frame'], 'LOCAL_NED')
        native['camera_status']['status'] = 'stale'
        with self.assertRaises(ValueError): snapshot(native)

    def test_url_policy(self):
        validate_urls('http://127.0.0.1:8765/api/native', 'https://example.com/api/live')
        with self.assertRaises(ValueError): validate_urls('http://example.com/api/native', 'https://example.com/api/live')
        with self.assertRaises(ValueError): validate_urls('http://127.0.0.1:8765/api/native', 'http://example.com/api/live')
        with self.assertRaises(ValueError): validate_urls('http://127.0.0.1:8765/other', 'https://example.com/api/live')


if __name__ == '__main__': unittest.main()
