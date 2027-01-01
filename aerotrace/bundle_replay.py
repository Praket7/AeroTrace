"""Build deterministic simulation-time seeks from a verified bundle snapshot."""
from aerotrace.bundle import replay_bundle
from aerotrace.replay_index import IndexedSample, ReplayIndex


def open_bundle_replay(directory):
    """Return verified bundle metadata and an index of explicitly timed samples."""
    bundle = replay_bundle(directory)
    samples = []
    camera = bundle["manifest"].get("camera")
    if isinstance(camera, dict) and type(camera.get("source_time_ns")) is int:
        samples.append(IndexedSample(camera["source_time_ns"], "camera", {
            "path": camera.get("path"), "encoding": camera.get("encoding"),
            "width_px": camera.get("width_px"), "height_px": camera.get("height_px"),
        }))
    for record in bundle["records"]:
        source_time = record.get("source_time", {})
        if source_time.get("unit") != "ns" or type(source_time.get("value")) is not int:
            continue
        samples.append(IndexedSample(source_time["value"], record["kind"], record))
    return bundle, ReplayIndex(samples)


def seek(directory, time_ns):
    """Return all verified stream samples at or before an inclusive cursor."""
    bundle, index = open_bundle_replay(directory)
    return {
        "run_id": bundle["manifest"]["run_id"],
        "cursor_ns": time_ns,
        "samples": [
            {"time_ns": sample.sim_time_ns, "stream": sample.stream, "payload": sample.payload}
            for sample in index.between(0, time_ns)
        ],
        "errors": bundle["errors"],
    }
