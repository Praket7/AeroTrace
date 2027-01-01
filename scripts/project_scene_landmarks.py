#!/usr/bin/env python3
"""Project authored courtyard landmarks into the configured Gazebo camera."""
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'scene/manifests/courtyard.json'
LANDMARKS = ROOT / 'scene/fixtures/scene-landmarks.json'


def project(point_world_m, camera):
    """Return ideal pinhole (u, v, depth) using the SDFormat sensor pose.

    Camera local +X is forward; +Y is left and +Z is up. Pixel +u is right,
    +v is down. Distortion is disabled in this scene contract.
    """
    x, y, z, roll, pitch, yaw = camera['pose_m_rpy']
    dx, dy, dz = (point_world_m[i] - (x, y, z)[i] for i in range(3))
    # Inverse of Rz(yaw) * Ry(pitch) * Rx(roll), applied to world delta.
    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)
    cr, sr = math.cos(roll), math.sin(roll)
    # R^T * d, expanded to avoid an optional numerical dependency.
    cx = cy * cp * dx + sy * cp * dy - sp * dz
    left = (cy * sp * sr - sy * cr) * dx + (sy * sp * sr + cy * cr) * dy + cp * sr * dz
    up = (cy * sp * cr + sy * sr) * dx + (sy * sp * cr - cy * sr) * dy + cp * cr * dz
    if cx <= 0:
        return None
    f = camera['width_px'] / (2 * math.tan(camera['horizontal_fov_rad'] / 2))
    u = camera['width_px'] / 2 - f * left / cx
    v = camera['height_px'] / 2 - f * up / cx
    if not camera['near_clip_m'] <= cx <= camera['far_clip_m']:
        return None
    return (u, v, cx)


def main():
    data = json.loads(MANIFEST.read_text())
    fixture = json.loads(LANDMARKS.read_text())
    camera = data['gazebo_sensor']
    print('landmark,u_px,v_px,depth_m,in_frame')
    for landmark in fixture['landmarks']:
        projected = project(landmark['world_m'], camera)
        if projected is None:
            print(f"{landmark['id']},,, ,false")
            continue
        u, v, depth = projected
        inside = 0 <= u < camera['width_px'] and 0 <= v < camera['height_px']
        print(f"{landmark['id']},{u:.2f},{v:.2f},{depth:.3f},{str(inside).lower()}")


if __name__ == '__main__':
    main()
