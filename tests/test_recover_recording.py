import json
import io
from contextlib import redirect_stdout
import tempfile
import unittest
from pathlib import Path

from aerotrace.live_recorder import LiveRecorder
from scripts.recover_recording import inspect_run, main, recover_copy
from test_run_manifest import example


class RecordingRecoveryCliTests(unittest.TestCase):
    def interrupted_run(self, root):
        recorder = LiveRecorder(root, example(), '2027-01-01T00:00:01Z')
        recorder.record_policy(timestamp_utc='2027-01-01T00:00:02Z',
                               request={'fixture': True}, response={'action': [0]})
        recorder.queue.join()
        recorder.queue.put(None)
        recorder._worker.join()  # stop the writer without finalizing the lifecycle
        return recorder.path

    def test_inspection_is_read_only_and_copy_recovery_preserves_source(self):
        with tempfile.TemporaryDirectory() as root:
            source = self.interrupted_run(root)
            original_events = (source / 'events.jsonl').read_bytes()
            original_database = (source / 'lifecycle.sqlite3').read_bytes()
            state = inspect_run(source)
            self.assertEqual(state['status'], 'incomplete')
            self.assertEqual(state['event_lines'], 1)
            self.assertEqual((source / 'events.jsonl').read_bytes(), original_events)
            destination = Path(root) / 'recovered-copy'
            recover_copy(source, destination, '2027-01-01T00:01:00Z')
            self.assertEqual((source / 'events.jsonl').read_bytes(), original_events)
            self.assertEqual((source / 'lifecycle.sqlite3').read_bytes(), original_database)
            self.assertEqual(json.loads((destination / 'recording-status.json').read_text())['status'], 'interrupted')
            self.assertEqual((destination / 'events.jsonl').read_bytes(), original_events)

    def test_recovery_refuses_existing_destination_and_source_destination_alias(self):
        with tempfile.TemporaryDirectory() as root:
            source = self.interrupted_run(root)
            destination = Path(root) / 'occupied'
            destination.mkdir()
            with self.assertRaises(FileExistsError):
                recover_copy(source, destination, '2027-01-01T00:01:00Z')
            with self.assertRaisesRegex(ValueError, 'differ from source'):
                recover_copy(source, source, '2027-01-01T00:01:00Z')

    def test_cli_inspect_and_recover_commands(self):
        with tempfile.TemporaryDirectory() as root:
            source = self.interrupted_run(root)
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(main(['inspect', str(source)]), 0)
            self.assertEqual(json.loads(output.getvalue())['status'], 'incomplete')
            output = io.StringIO()
            destination = Path(root) / 'cli-copy'
            with redirect_stdout(output):
                self.assertEqual(main(['recover', str(source), '--output', str(destination),
                                       '--observed-utc', '2027-01-01T00:01:00Z']), 0)
            self.assertEqual(json.loads(output.getvalue())['status'], 'interrupted')


if __name__ == '__main__':
    unittest.main()
