#!/usr/bin/env python3
"""Opt-in publisher for fresh loopback native camera and PX4 telemetry."""
import argparse
import base64
import json
import os
import signal
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.parse import urlparse

from PIL import Image
import io

MAX_RESPONSE = 96 * 1024 * 1024


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def validate_urls(native_url, production_url):
    local = urlparse(native_url)
    host = (local.hostname or '').lower()
    if local.scheme != 'http' or host not in ('127.0.0.1', '::1', 'localhost') or local.username or local.password or local.path != '/api/native' or local.query or local.fragment:
        raise ValueError('native URL must be loopback HTTP at /api/native')
    remote = urlparse(production_url)
    if remote.scheme != 'https' or not remote.hostname or remote.username or remote.password or remote.path != '/api/live' or remote.query or remote.fragment:
        raise ValueError('production API URL must be HTTPS at /api/live')


def encode_jpeg(frame):
    width, height, step = frame['width_px'], frame['height_px'], frame['step_bytes']
    encoding = frame['encoding']
    channels = 1 if encoding == 'mono8' else 3
    if encoding not in ('mono8', 'rgb8', 'bgr8') or not (1 <= width <= 8192 and 1 <= height <= 8192) or step < width * channels or step * height > 64 * 1024 * 1024:
        raise ValueError('unsupported or oversized camera frame')
    raw = base64.b64decode(frame['data_base64'], validate=True)
    if len(raw) != step * height:
        raise ValueError('invalid camera frame byte length')
    compact = b''.join(raw[y * step:y * step + width * channels] for y in range(height))
    if encoding == 'bgr8':
        rgb = bytearray(len(compact))
        rgb[0::3], rgb[1::3], rgb[2::3] = compact[2::3], compact[1::3], compact[0::3]
        compact = bytes(rgb)
    image = Image.frombytes('L' if channels == 1 else 'RGB', (width, height), compact)
    image.thumbnail((960, 960), Image.Resampling.LANCZOS)
    output = io.BytesIO()
    image.save(output, 'JPEG', quality=78, optimize=True)
    data = output.getvalue()
    if len(data) > 700_000:
        output = io.BytesIO(); image.save(output, 'JPEG', quality=55, optimize=True); data = output.getvalue()
    if len(data) > 700_000:
        raise ValueError('encoded JPEG exceeds publisher limit')
    return {'mime': 'image/jpeg', 'base64': base64.b64encode(data).decode('ascii'), 'width_px': image.width, 'height_px': image.height,
            'frame_id': frame.get('frame_id', ''), 'topic': frame.get('topic', ''),
            'coordinate_frame_id': frame.get('coordinate_frame_id', ''),
            'source_time_ns': frame['source_time_ns'], 'source_clock': frame['source_clock']}


def snapshot(native, now=None):
    now = time.time() if now is None else now
    camera_status, telemetry_status = native.get('camera_status', {}), native.get('telemetry_status', {})
    frame, telemetry = native.get('camera'), native.get('telemetry')
    if camera_status.get('status') != 'live' or telemetry_status.get('status') != 'live' or not frame or not telemetry:
        raise ValueError('native camera or telemetry is offline/stale')
    for item, key in ((frame, 'arrival_utc'), (telemetry, 'arrival_utc')):
        age = now - __import__('datetime').datetime.fromisoformat(item[key].replace('Z', '+00:00')).timestamp()
        if age < -2 or age > 5:
            raise ValueError('native sample is stale')
    image = encode_jpeg(frame)
    result = {'image': image, 'telemetry': {'source_time_ms': telemetry['source_time_ms'], 'source_clock': telemetry['source_clock'],
            'position_m': telemetry['position_m'], 'velocity_m_s': telemetry['velocity_m_s'], 'frame': 'LOCAL_NED'}}
    info = native.get('camera_info')
    info_status = native.get('camera_info_status', {})
    frame_topic = native.get('camera_status', {}).get('topic')
    if info and info_status.get('status') == 'live':
        try:
            arrival = __import__('datetime').datetime.fromisoformat(info['arrival_utc'].replace('Z', '+00:00')).timestamp()
        except (KeyError, TypeError, ValueError, AttributeError):
            arrival = float('-inf')
        if now - arrival <= 5 and now - arrival >= -2 and info.get('image_topic') == frame.get('topic') and info.get('frame_id') == frame.get('coordinate_frame_id') and info.get('width_px') == frame['width_px'] and info.get('height_px') == frame['height_px'] and _valid_camera_info(info):
            source_width, source_height = info['width_px'], info['height_px']
            sx, sy = image['width_px'] / source_width, image['height_px'] / source_height
            k = info['k']
            scaled = [k[0] * sx, k[1] * sx, k[2] * sx, k[3] * sy, k[4] * sy, k[5] * sy, k[6], k[7], k[8]]
            result['camera_info'] = {**info, 'k': scaled, 'width_px': image['width_px'], 'height_px': image['height_px'],
                                     'source_width_px': source_width, 'source_height_px': source_height,
                                     'published_image_topic': frame.get('topic'), 'published_frame_id': frame.get('frame_id'),
                                     'published_coordinate_frame_id': frame.get('coordinate_frame_id')}
            result['camera_info_status'] = {'status': 'live'}
        else:
            result['camera_info_status'] = {'status': 'unavailable', 'reason': 'camera_info is stale, malformed, or does not match image topic, coordinate frame, or dimensions'}
    else:
        result['camera_info_status'] = {'status': 'unavailable', 'reason': 'no fresh matching Gazebo camera_info'}
    return result


def _valid_camera_info(info):
    try:
        return (isinstance(info.get('topic'), str) and info['topic'].startswith('/') and
                isinstance(info.get('k'), list) and len(info['k']) == 9 and
                all(isinstance(x, (int, float)) and __import__('math').isfinite(x) for x in info['k']) and
                info['k'][0] > 0 and info['k'][4] > 0 and
                isinstance(info.get('distortion'), list) and
                all(isinstance(x, (int, float)) and __import__('math').isfinite(x) for x in info['distortion']))
    except (AttributeError, TypeError):
        return False


def fetch_json(opener, url, timeout):
    with opener.open(Request(url, headers={'Accept': 'application/json'}), timeout=timeout) as response:
        if response.status != 200:
            raise ValueError(f'native endpoint returned HTTP {response.status}')
        raw = response.read(MAX_RESPONSE + 1)
        if len(raw) > MAX_RESPONSE:
            raise ValueError('native response exceeded 96 MiB')
        return json.loads(raw)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--native-url', default='http://127.0.0.1:8765/api/native')
    parser.add_argument('--production-url', default=os.environ.get('AEROTRACE_LIVE_API_URL'))
    parser.add_argument('--rate', type=float, default=1.0, help='publish frequency, 0.1..2 Hz')
    args = parser.parse_args()
    if not args.production_url or not 0.1 <= args.rate <= 2:
        parser.error('set AEROTRACE_LIVE_API_URL to the production /api/live URL and choose rate 0.1..2 Hz')
    key = os.environ.get('AEROTRACE_INGEST_KEY')
    if not key:
        parser.error('AEROTRACE_INGEST_KEY environment variable is required')
    try:
        validate_urls(args.native_url, args.production_url)
    except ValueError as exc:
        parser.error(str(exc))
    opener = build_opener(NoRedirect())
    stopping = False
    def stop(_signum, _frame):
        nonlocal stopping
        stopping = True
    signal.signal(signal.SIGINT, stop); signal.signal(signal.SIGTERM, stop)
    interval, backoff = 1 / args.rate, 1
    print('Live publisher started; Ctrl-C stops publishing.', flush=True)
    while not stopping:
        started = time.monotonic()
        try:
            native = fetch_json(opener, args.native_url, 2.0)
            payload = snapshot(native)
            request = Request(args.production_url, data=json.dumps(payload, separators=(',', ':')).encode(), method='POST', headers={'Authorization': f'Bearer {key}', 'Content-Type': 'application/json', 'Content-Length': str(len(json.dumps(payload, separators=(',', ':')).encode()))})
            with opener.open(request, timeout=4.0) as response:
                if response.status != 202: raise ValueError(f'hosted API returned HTTP {response.status}')
            print('Published fresh camera and PX4 snapshot.', flush=True); backoff = 1
        except (OSError, ValueError, KeyError, TypeError, HTTPError, URLError, json.JSONDecodeError) as exc:
            print(f'Publish skipped: {type(exc).__name__}: {exc}', file=sys.stderr, flush=True)
            backoff = min(10, max(1, backoff * 2))
        delay = max(0, max(interval, backoff if backoff > 1 else interval) - (time.monotonic() - started))
        end = time.monotonic() + delay
        while not stopping and time.monotonic() < end: time.sleep(min(0.1, end - time.monotonic()))
    print('Live publisher stopped.', flush=True)


if __name__ == '__main__':
    main()
