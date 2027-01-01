#!/usr/bin/env python3
"""Opt-in loopback probe for an already configured MAVLink v2 SITL stream."""
import argparse
import json

from aerotrace.telemetry import MavlinkTelemetryReceiver


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=14555)
    parser.add_argument('--dialect', required=True, help='explicit pymavlink v2 dialect, e.g. common')
    parser.add_argument('--timeout', type=float, default=10.0)
    parser.add_argument('--system', type=int)
    parser.add_argument('--component', type=int)
    args = parser.parse_args()
    receiver = MavlinkTelemetryReceiver(args.port, dialect=args.dialect,
                                        source_system=args.system,
                                        source_component=args.component)
    try:
        print('listening on %s:%d; dialect=%s; waiting %.3f s' %
              (receiver.address[0], receiver.address[1], args.dialect, args.timeout))
        result = receiver.recv(timeout=args.timeout)
        if result is None:
            print(json.dumps({'status': 'no_local_position', 'stats': receiver.stats.__dict__},
                             sort_keys=True))
            return 2
        print(json.dumps({'status': result.status, 'sample': result.sample.__dict__,
                          'stats': receiver.stats.__dict__}, sort_keys=True))
        return 0
    finally:
        receiver.close()


if __name__ == '__main__':
    raise SystemExit(main())
