"""Read-only time-indexed views over live and recorded samples."""
from dataclasses import dataclass

from aerotrace.replay_index import ReplayIndex


@dataclass(frozen=True)
class SampleView:
    """A query result; missing data has no timestamp or payload."""
    mode: str
    origin: str
    stream: str
    requested_sim_time_ns: int
    status: str
    sample_sim_time_ns: int | None
    payloads: tuple


class SampleAdapter:
    """Snapshot of aligned samples, queried identically for live and replay.

    A camera sample with payload None is an explicit missing-frame marker.
    The adapter does not infer losses between observed samples.
    """

    def __init__(self, samples, *, mode, origin):
        if mode not in ('live', 'recorded'):
            raise ValueError('mode must be live or recorded')
        if not isinstance(origin, str) or not origin.strip():
            raise ValueError('origin must be a nonempty provenance label')
        self._mode = mode
        self._origin = origin
        self._index = ReplayIndex(samples)

    def read(self, stream, sim_time_ns, *, max_age_ns):
        """Read latest samples at or before time within the freshness limit.

        Ties retain input order. Missing markers are returned as missing rather
        than falling back to an older image. Results are detached snapshots.
        """
        if not isinstance(stream, str) or not stream.strip():
            raise ValueError('stream must be a nonempty string')
        samples = self._index.seek(stream, sim_time_ns, max_age_ns=max_age_ns)
        if not samples:
            return SampleView(self._mode, self._origin, stream, sim_time_ns,
                              'missing', None, ())
        # A mixed tie would otherwise let a consumer accidentally show an image
        # at a timestamp explicitly marked missing.
        if any(sample.payload is None for sample in samples):
            return SampleView(self._mode, self._origin, stream, sim_time_ns,
                              'missing', samples[0].sim_time_ns, ())
        return SampleView(self._mode, self._origin, stream, sim_time_ns,
                          'available', samples[0].sim_time_ns,
                          tuple(sample.payload for sample in samples))
