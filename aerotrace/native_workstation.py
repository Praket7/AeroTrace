"""Loopback-only static workstation and read-only native observation endpoint."""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
import json
import threading


class NativeWorkstation:
    def __init__(self, session, *, host='127.0.0.1', port=8765, public_root=None):
        if host != '127.0.0.1':
            raise ValueError('native workstation may bind only to loopback')
        self.session = session
        root = (Path(public_root) if public_root else
                Path(__file__).resolve().parents[1] / 'dist' / 'public').resolve()
        page = root / 'web' / 'index.html'
        if not page.is_file() or not (root / 'build-manifest.json').is_file():
            raise RuntimeError(f'public build is missing or incomplete at {root}; run npm run build first')

        class Handler(SimpleHTTPRequestHandler):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, directory=str(root), **kwargs)

            def do_GET(self):
                if urlsplit(self.path).path in ('/', '/index.html'):
                    body = page.read_bytes().replace(
                        b'<head>', b'<head>\n  <base href="/web/">', 1
                    ).replace(
                        b'<script type="module" src="./native-workstation.mjs"></script>',
                        b'<script type="module" src="./native-workstation.mjs?native=enabled"></script>',
                    )
                    self.send_response(200)
                    self.send_header('Content-Type', 'text/html; charset=utf-8')
                    self.send_header('Content-Length', str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
                if urlsplit(self.path).path == '/api/native':
                    query = parse_qs(urlsplit(self.path).query)
                    raw_generation = query.get('after_camera_generation', [None])[0]
                    generation = int(raw_generation) if raw_generation is not None and raw_generation.isdecimal() else None
                    payload = json.dumps(session.workstation_snapshot(after_camera_generation=generation),
                                         separators=(',', ':')).encode()
                    self.send_response(200)
                    self.send_header('Content-Type', 'application/json; charset=utf-8')
                    self.send_header('Cache-Control', 'no-store')
                    self.send_header('Content-Length', str(len(payload)))
                    self.end_headers()
                    self.wfile.write(payload)
                    return
                super().do_GET()

            def log_message(self, *_args):
                pass

        self.server = ThreadingHTTPServer((host, port), Handler)
        self.server.daemon_threads = True
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    @property
    def address(self):
        return self.server.server_address

    def start(self):
        self.thread.start()
        return self

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
