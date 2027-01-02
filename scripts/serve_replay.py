#!/usr/bin/env python3
"""Serve only the generated public build on loopback."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8766)
    args = parser.parse_args(argv)
    if not 0 <= args.port <= 65535:
        parser.error('--port must be in [0, 65535]')
    root = Path(__file__).resolve().parents[1] / 'dist' / 'public'
    if not (root / 'web' / 'index.html').is_file():
        parser.error('public build is missing; run npm run build first')
    handler = partial(SimpleHTTPRequestHandler, directory=str(root))
    server = ThreadingHTTPServer(('127.0.0.1', args.port), handler)
    print(f'Replay workstation: http://127.0.0.1:{server.server_port}/web/', flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == '__main__':
    main()
