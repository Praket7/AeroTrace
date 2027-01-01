#!/usr/bin/env python3
"""Local, bounded supervisor for the pinned PX4/Gazebo camera SITL launch."""

import argparse
import os
import signal
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class SupervisorError(RuntimeError):
    pass


def check_udp_ports(ports):
    """Fail closed if a requested loopback UDP port cannot be reserved briefly."""
    conflicts = []
    for port in ports:
        if not 1 <= port <= 65535:
            raise SupervisorError(f"invalid UDP port: {port}")
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.bind(("127.0.0.1", port))
        except OSError as exc:
            conflicts.append(f"127.0.0.1:{port}/udp ({exc})")
        finally:
            sock.close()
    if conflicts:
        raise SupervisorError("port conflict: " + ", ".join(conflicts))


def terminate_process(process, grace_seconds=5):
    if process.poll() is not None:
        return
    if os.name == "posix":
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            return
    else:
        process.terminate()
    try:
        process.wait(timeout=grace_seconds)
    except subprocess.TimeoutExpired:
        if os.name == "posix":
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        else:
            process.kill()
        process.wait()


def supervise(command, cwd, log_path, startup_timeout, shutdown_grace=5):
    if startup_timeout <= 0:
        raise SupervisorError("startup timeout must be greater than zero")
    log_path = Path(log_path).expanduser().resolve()
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("ab", buffering=0) as log:
        process = subprocess.Popen(command, cwd=cwd, stdout=log, stderr=subprocess.STDOUT,
                                   stdin=subprocess.DEVNULL, start_new_session=(os.name == "posix"))
        try:
            deadline = time.monotonic() + startup_timeout
            while time.monotonic() < deadline:
                code = process.poll()
                if code is not None:
                    raise SupervisorError(f"launch exited during startup window (status {code}); log: {log_path}")
                time.sleep(min(0.1, max(0, deadline - time.monotonic())))
            print(f"STARTED pid={process.pid}; startup window={startup_timeout:g}s; log={log_path}", flush=True)
            return process.wait()
        except KeyboardInterrupt:
            print("Stopping supervised SITL process group...", flush=True)
            terminate_process(process, shutdown_grace)
            return 130
        finally:
            if process.poll() is None:
                terminate_process(process, shutdown_grace)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--px4-dir", required=True, help="pinned PX4-Autopilot v1.16.0 checkout")
    parser.add_argument("--log", default=str(Path(tempfile.gettempdir()) / "aerotrace-sitl" / "sitl.log"),
                        help="append-only combined process log (default is outside the repository)")
    parser.add_argument("--startup-timeout", type=float, default=30,
                        help="seconds the launch must remain alive before supervision is accepted")
    parser.add_argument("--udp-port", type=int, action="append", dest="ports",
                        help="loopback UDP port to preflight before launch (repeatable; supply ports your setup must bind)")
    args = parser.parse_args(argv)
    px4_dir = Path(args.px4_dir).expanduser().resolve()
    if not (px4_dir / "Makefile").is_file():
        parser.error(f"PX4 checkout Makefile not found: {px4_dir}")
    ports = args.ports or []
    try:
        if ports:
            check_udp_ports(ports)
            print("PORTS CLEAR " + ", ".join(f"127.0.0.1:{p}/udp" for p in ports), flush=True)
        else:
            print("PORT CHECK SKIPPED; no --udp-port values supplied", flush=True)
        status = supervise(["make", "px4_sitl", "gz_x500_mono_cam"], px4_dir,
                           args.log, args.startup_timeout)
    except SupervisorError as exc:
        print(f"BLOCKED {exc}", file=sys.stderr)
        return 2
    return status


if __name__ == "__main__":
    raise SystemExit(main())
