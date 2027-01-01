import importlib.util
import socket
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("sitl_supervisor", ROOT / "scripts/sitl_supervisor.py")
supervisor = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(supervisor)


class SitlSupervisorTests(unittest.TestCase):
    def test_port_probe_reports_existing_udp_listener(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.bind(("127.0.0.1", 0))
        try:
            port = sock.getsockname()[1]
            with self.assertRaisesRegex(supervisor.SupervisorError, "port conflict"):
                supervisor.check_udp_ports([port])
        finally:
            sock.close()

    def test_invalid_port_is_rejected(self):
        with self.assertRaisesRegex(supervisor.SupervisorError, "invalid UDP port"):
            supervisor.check_udp_ports([65536])

    def test_fake_process_survives_startup_window_and_log_is_captured(self):
        with tempfile.TemporaryDirectory() as directory:
            log = Path(directory) / "logs" / "fake.log"
            command = [sys.executable, "-c", "import time; print('fake SITL ready', flush=True); time.sleep(.3)"]
            self.assertEqual(supervisor.supervise(command, directory, log, .1), 0)
            self.assertIn("fake SITL ready", log.read_text())

    def test_early_exit_fails_and_preserves_log(self):
        with tempfile.TemporaryDirectory() as directory:
            log = Path(directory) / "fake.log"
            command = [sys.executable, "-c", "import sys; print('fake failure', flush=True); sys.exit(7)"]
            with self.assertRaisesRegex(supervisor.SupervisorError, "status 7"):
                supervisor.supervise(command, directory, log, 1)
            self.assertIn("fake failure", log.read_text())

    def test_supervisor_cleans_up_process_after_interrupted_wait(self):
        from unittest.mock import patch
        class FakeProcess:
            pid = 123
            def __init__(self):
                self.code = None
                self.terminated = False
            def poll(self):
                return self.code
            def wait(self, timeout=None):
                if not self.terminated:
                    raise KeyboardInterrupt
                self.code = -15
                return self.code
        fake = FakeProcess()
        def terminate(process, grace_seconds=5):
            process.terminated = True
            process.code = -15
        with tempfile.TemporaryDirectory() as directory, \
                patch.object(supervisor.subprocess, "Popen", return_value=fake), \
                patch.object(supervisor, "terminate_process", side_effect=terminate):
            self.assertEqual(supervisor.supervise(["fake"], directory, Path(directory) / "x.log", 1), 130)
            self.assertTrue(fake.terminated)


if __name__ == "__main__":
    unittest.main()
