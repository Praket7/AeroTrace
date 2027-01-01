"""Create and finalize isolated recording sessions; no live capture is implied."""
import re
import sqlite3
from datetime import datetime
from pathlib import Path

from aerotrace.run_manifest import validate_manifest, validate_policy_disclosure, write_manifest


class LifecycleError(ValueError):
    """A lifecycle operation or stored state is invalid."""


def _timestamp(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z", value):
        raise LifecycleError("timestamp must be UTC and end in Z")
    try:
        return datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError as exc:
        raise LifecycleError("invalid UTC timestamp") from exc


def start(root, manifest, started_utc):
    """Create a new run directory. Existing directories are never reused."""
    validate_manifest(manifest)
    validate_policy_disclosure(manifest["policy"])
    _timestamp(started_utc)
    run_id = manifest["run_id"]
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", run_id) or run_id in (".", ".."):
        raise LifecycleError("run_id must be a safe single path component")
    path = Path(root) / run_id
    path.mkdir()  # Exclusive creation reserves the ID, even if initialization fails.
    write_manifest(path / "manifest.json", manifest)
    with sqlite3.connect(path / "lifecycle.sqlite3") as db:
        db.execute("CREATE TABLE lifecycle (started_utc TEXT NOT NULL, status TEXT NOT NULL, ended_utc TEXT)")
        db.execute("INSERT INTO lifecycle VALUES (?, 'incomplete', NULL)", (started_utc,))
    return path


def inspect(path):
    """Read status without creating a database; missing initialization is incomplete."""
    path = Path(path)
    if not path.is_dir():
        raise FileNotFoundError(path)
    database = path / "lifecycle.sqlite3"
    if not database.exists():
        return {"status": "incomplete", "started_utc": None, "ended_utc": None}
    with sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True) as db:
        try:
            rows = db.execute("SELECT started_utc, status, ended_utc FROM lifecycle").fetchall()
        except sqlite3.OperationalError as exc:
            # A process may have died before the initial transaction committed.
            if str(exc) == "no such table: lifecycle":
                return {"status": "incomplete", "started_utc": None, "ended_utc": None}
            raise
    if len(rows) != 1 or rows[0][1] not in ("incomplete", "complete", "interrupted"):
        raise LifecycleError("invalid lifecycle database")
    started, status, ended = rows[0]
    return {"status": status, "started_utc": started, "ended_utc": ended}


def _finish(path, ended_utc, status):
    end = _timestamp(ended_utc)
    path = Path(path)
    state = inspect(path)
    if state["status"] != "incomplete" or state["started_utc"] is None:
        raise LifecycleError("run is not initialized and incomplete")
    if end < _timestamp(state["started_utc"]):
        raise LifecycleError("end timestamp precedes start")
    database = path / "lifecycle.sqlite3"
    with sqlite3.connect(database.resolve().as_uri() + "?mode=rw", uri=True) as db:
        result = db.execute("UPDATE lifecycle SET status = ?, ended_utc = ? WHERE status = 'incomplete'", (status, ended_utc))
        if result.rowcount != 1:
            raise LifecycleError("run is no longer incomplete")


def stop(path, stopped_utc):
    """Mark a cleanly stopped run complete after the caller closes its writers."""
    _finish(path, stopped_utc, "complete")


def recover_interrupted(path, observed_utc):
    """Mark an abandoned run interrupted at the time recovery observed it."""
    _finish(path, observed_utc, "interrupted")
