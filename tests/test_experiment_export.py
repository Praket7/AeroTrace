import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from aerotrace.experiment_export import ExportError, dumps, loads

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts/experiment_export.py'
BUNDLE = ROOT / 'tests/fixtures/synthetic_run'


class InterchangeTests(unittest.TestCase):
    def test_append_notes_and_round_trip_escaping(self):
        base = {'format': 'aerotrace-experiment-export', 'version': 1, 'run_id': 'run-1',
                'report_html': '<p>report</p>', 'annotations': []}
        note = 'café "quoted" \\ path\n<script>alert(1)</script> &'
        with tempfile.TemporaryDirectory() as tmp:
            source, first, second, copy = (Path(tmp) / name for name in ('in.json', 'one.json', 'two.json', 'copy.json'))
            source.write_text(dumps(base), encoding='utf-8')
            command = [sys.executable, str(SCRIPT), 'annotate']
            subprocess.run(command + [str(source), str(first), '--author', 'A', '--text', note,
                                      '--time', '123', '--unit', 'ms', '--clock', 'sim'], check=True)
            subprocess.run(command + [str(first), str(second), '--author', 'B', '--text', 'next',
                                      '--time', '124', '--unit', 'ms', '--clock', 'sim'], check=True)
            subprocess.run([sys.executable, str(SCRIPT), 'reimport', str(second), str(copy)], check=True)
            doc = loads(copy.read_text(encoding='utf-8'))
            self.assertEqual(doc['annotations'][0], {'run_id': 'run-1', 'author': 'A', 'text': note,
                                                     'time': {'value': 123, 'unit': 'ms', 'clock': 'sim'}})
            self.assertEqual(doc['annotations'][1]['text'], 'next')
            self.assertEqual(second.read_bytes(), copy.read_bytes())
            self.assertEqual(loads(source.read_text(encoding='utf-8')), base)
            bad = Path(tmp) / 'bad.json'
            result = subprocess.run(command + [str(source), str(bad), '--author', 'A', '--text', 'x',
                                              '--time', '-1', '--unit', 's', '--clock', 'sim'], capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(bad.exists())

    def test_cli_round_trip(self):
        notes = [{'run_id': 'synthetic-fixture-001', 'author': 'Reviewer',
                  'text': 'Unicode: café <script> & "quoted"\nsecond line',
                  'time': {'value': 123, 'unit': 'ms', 'clock': 'synthetic_sim'}}]
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / 'notes.json').write_text(json.dumps(notes), encoding='utf-8')
            first, second = tmp / 'first.json', tmp / 'second.json'
            subprocess.run([sys.executable, str(SCRIPT), 'export', str(BUNDLE), str(tmp / 'notes.json'), str(first)], check=True)
            subprocess.run([sys.executable, str(SCRIPT), 'reimport', str(first), str(second)], check=True)
            self.assertEqual(first.read_bytes(), second.read_bytes())
            doc = loads(first.read_text(encoding='utf-8'))
            self.assertEqual(doc['annotations'], notes)
            self.assertIn('hand-authored', doc['report_html'])
            self.assertEqual(loads(dumps(doc)), doc)

    def test_rejections(self):
        base = {'format': 'aerotrace-experiment-export', 'version': 1, 'run_id': 'run',
                'report_html': '<p>report</p>', 'annotations': []}
        for version in (0, 2, '1', True, None):
            with self.subTest(version=version), self.assertRaises(ExportError):
                loads(json.dumps(dict(base, version=version)))
        with self.assertRaises(ExportError):
            loads('{"version":1,"version":1}')
        for time in ({'value': -1, 'unit': 's', 'clock': 'sim'},
                     {'value': 2**53, 'unit': 's', 'clock': 'sim'},
                     {'value': 1, 'unit': 'minutes', 'clock': 'sim'}):
            note = {'run_id': 'run', 'author': 'a', 'text': 'x', 'time': time}
            with self.assertRaises(ExportError):
                dumps(dict(base, annotations=[note]))
        with self.assertRaises(ExportError):
            dumps(dict(base, annotations=[{'run_id': 'other', 'author': 'a', 'text': 'x',
                                           'time': {'value': 0, 'unit': 's', 'clock': 'sim'}}]))

    def test_unsupported_version_does_not_create_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, output = Path(tmp) / 'in.json', Path(tmp) / 'out.json'
            source.write_text('{"version": 2}')
            result = subprocess.run([sys.executable, str(SCRIPT), 'reimport', str(source), str(output)], capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b'unsupported experiment export version', result.stderr)
            self.assertFalse(output.exists())


if __name__ == '__main__':
    unittest.main()
