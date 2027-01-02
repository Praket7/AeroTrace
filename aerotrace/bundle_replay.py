"""Build deterministic simulation-time seeks from a verified bundle snapshot."""
import hashlib
import json

from aerotrace.bundle import BundleError, replay_bundle
from aerotrace.replay_index import IndexedSample, ReplayIndex


DEFAULT_REPLAY_MAX_BYTES = 64 * 1024 * 1024


def _validate_max_bytes(max_bytes):
    if type(max_bytes) is not int or max_bytes < 1:
        raise ValueError("max_bytes must be a positive integer")


def open_bundle_replay(directory, *, max_bytes=DEFAULT_REPLAY_MAX_BYTES):
    """Return a replay only when each declared stream uses the run simulation clock."""
    _validate_max_bytes(max_bytes)
    bundle = replay_bundle(directory, max_bytes=max_bytes)
    manifest = bundle["manifest"]
    clock = manifest.get("clock", {})
    simulation_clock = clock.get("simulation_clock_id")
    if not isinstance(simulation_clock, str) or not simulation_clock.strip():
        simulation_clock = {"Gazebo simulation time, nanoseconds since simulation start": "gazebo_sim_time_ns"}.get(clock.get("simulation"))
    if simulation_clock is None:
        raise BundleError("manifest has no recognized machine-readable simulation clock identity")
    if bundle["errors"]:
        raise BundleError("replay has unavailable referenced artifacts: " + "; ".join(
            f"{name}: {error}" for name, error in sorted(bundle["errors"].items())))
    samples = []
    camera_index = bundle["artifacts"].get("camera-index.json")
    if camera_index is not None:
        try:
            camera_rows = json.loads(camera_index)
        except (ValueError, UnicodeError) as exc:
            raise BundleError("camera-index.json is invalid") from exc
        if not isinstance(camera_rows, list):
            raise BundleError("camera-index.json must contain an array")
        for camera in camera_rows:
            if not isinstance(camera, dict) or camera.get("path") not in bundle["artifacts"]:
                raise BundleError("camera index references unavailable artifact")
            if (not isinstance(camera.get("sha256"), str) or
                    hashlib.sha256(bundle["artifacts"][camera["path"]]).hexdigest() != camera["sha256"]):
                raise BundleError("camera index digest does not match frame artifact")
            if camera.get("clock") != simulation_clock:
                raise BundleError("camera clock is incompatible with manifest simulation clock")
            if type(camera.get("source_time_ns")) is not int or camera["source_time_ns"] < 0:
                raise BundleError("camera source_time_ns must be a nonnegative integer")
            samples.append(IndexedSample(camera["source_time_ns"], "camera", camera))
    camera = manifest.get("camera")
    if camera is not None and camera_index is None:
        if not isinstance(camera, dict):
            raise BundleError("manifest camera reference must be an object")
        path = camera.get("path")
        if path not in bundle["artifacts"]:
            raise BundleError(f"manifest camera references unavailable artifact {path!r}")
        if camera.get("clock") != simulation_clock:
            raise BundleError("camera clock is incompatible with manifest simulation clock")
        if type(camera.get("source_time_ns")) is not int or camera["source_time_ns"] < 0:
            raise BundleError("camera source_time_ns must be a nonnegative integer")
        samples.append(IndexedSample(camera["source_time_ns"], "camera", {
            "path": path, "encoding": camera.get("encoding"),
            "width_px": camera.get("width_px"), "height_px": camera.get("height_px"),
        }))
    for record in bundle["records"]:
        source_time = record.get("source_time", {})
        if source_time.get("unit") != "ns" or type(source_time.get("value")) is not int or source_time["value"] < 0:
            raise BundleError("replay record time must be nonnegative integer nanoseconds")
        if source_time.get("clock") != simulation_clock:
            raise BundleError(f"{record['kind']} clock is incompatible with manifest simulation clock")
        samples.append(IndexedSample(source_time["value"], record["kind"], record))
    if not samples:
        raise BundleError("replay bundle has no timed camera or telemetry samples")
    return bundle, ReplayIndex(samples)


def seek(directory, time_ns, *, max_bytes=DEFAULT_REPLAY_MAX_BYTES):
    """Return all verified stream samples at or before an inclusive cursor."""
    bundle, index = open_bundle_replay(directory, max_bytes=max_bytes)
    return {
        "run_id": bundle["manifest"]["run_id"],
        "cursor_ns": time_ns,
        "samples": [
            {"time_ns": sample.sim_time_ns, "stream": sample.stream, "payload": sample.payload}
            for sample in index.between(0, time_ns)
        ],
        "errors": bundle["errors"],
    }


class BundleReplaySession:
    """Paused-by-default cursor over one verified bundle snapshot."""

    def __init__(self, directory, *, max_bytes=DEFAULT_REPLAY_MAX_BYTES):
        self.bundle, self.index = open_bundle_replay(directory, max_bytes=max_bytes)
        self.cursor_ns = 0
        self.playing = False

    def pause(self):
        self.playing = False
        return self.state()

    def seek(self, time_ns):
        if type(time_ns) is not int or time_ns < 0:
            raise ValueError("cursor must be nonnegative integer nanoseconds")
        self.cursor_ns = time_ns
        return self.state()

    def state(self):
        return {"run_id": self.bundle["manifest"]["run_id"],
                "cursor_ns": self.cursor_ns, "playing": self.playing,
                "samples": [{"time_ns": sample.sim_time_ns, "stream": sample.stream,
                             "payload": sample.payload}
                            for sample in self.index.between(0, self.cursor_ns)]}
