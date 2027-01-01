"""Repeatable synthetic replay-index memory and seek benchmark."""
import argparse
import json
import statistics
import time
import tracemalloc

from aerotrace.replay_index import IndexedSample, ReplayIndex


def run(sample_count, payload_bytes, cap, seek_count):
    payload = bytearray(payload_bytes)
    samples = [IndexedSample(i * 50_000_000, 'camera', payload)
               for i in range(sample_count)]
    tracemalloc.start()
    started = time.perf_counter()
    index = ReplayIndex(samples, max_samples=cap)
    build_seconds = time.perf_counter() - started
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    timings = []
    first_time = (sample_count - min(sample_count, cap)) * 50_000_000 if cap else 0
    retained = min(sample_count, cap)
    for i in range(seek_count):
        started = time.perf_counter_ns()
        if retained:
            index.seek('camera', first_time + (i % retained) * 50_000_000,
                       max_age_ns=50_000_000)
        timings.append((time.perf_counter_ns() - started) / 1_000_000)
    ordered = index.ordered()
    return {
        'input_samples': sample_count,
        'retained_samples': len(ordered),
        'payload_bytes_each': payload_bytes,
        'cap': cap,
        'build_seconds': round(build_seconds, 6),
        'traced_peak_bytes': peak,
        'seek_median_ms': round(statistics.median(timings), 6) if timings else None,
        'seek_p95_ms': round(sorted(timings)[int(.95 * len(timings))], 6) if timings else None,
        'retained_time_range_ns': [ordered[0].sim_time_ns, ordered[-1].sim_time_ns] if ordered else None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--samples', type=int, default=9000)
    parser.add_argument('--payload-bytes', type=int, default=16384)
    parser.add_argument('--cap', type=int, default=1200)
    parser.add_argument('--seeks', type=int, default=3000)
    args = parser.parse_args()
    if min(args.samples, args.payload_bytes, args.cap, args.seeks) < 0 or args.samples == 0:
        parser.error('samples must be positive; other values must be nonnegative')
    print(json.dumps(run(args.samples, args.payload_bytes, args.cap, args.seeks), sort_keys=True))


if __name__ == '__main__':
    main()
