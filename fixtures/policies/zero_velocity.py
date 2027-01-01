"""Synthetic stateless example, not a flight controller."""


def policy(request):
    return {'version': 1, 'velocity_ned_m_s': {'x': 0, 'y': 0, 'z': 0},
            'diagnostics': {'source': 'synthetic fixture'}}
