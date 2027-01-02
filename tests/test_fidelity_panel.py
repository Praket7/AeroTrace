"""Guard the visible fidelity boundaries and their local evidence links."""
from html.parser import HTMLParser
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class PanelParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.depth = 0
        self.text = []
        self.links = []
        self.hidden = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'section' and attrs.get('aria-labelledby') == 'fidelity-title':
            self.depth = 1
        elif self.depth:
            if tag == 'section':
                self.depth += 1
            if 'hidden' in attrs or attrs.get('aria-hidden') == 'true' or 'display:none' in attrs.get('style', '').replace(' ', ''):
                self.hidden.append(tag)
            if tag == 'a':
                self.links.append(attrs.get('href', ''))

    def handle_endtag(self, tag):
        if self.depth and tag == 'section':
            self.depth -= 1

    def handle_data(self, data):
        if self.depth:
            self.text.append(data)


class FidelityPanelTest(unittest.TestCase):
    def test_boundaries_and_evidence_are_visible(self):
        panel = PanelParser()
        panel.feed((ROOT / 'web/tools.html').read_text())
        text = ' '.join(panel.text)
        for required in ('Fidelity status', 'Scene', 'Sensor', 'Dynamics', 'Physical validation',
                         'rendered motion', 'actual sensor images', 'closed-loop flight',
                         'physical flight validation', 'not a validation'):
            self.assertIn(required.lower(), text.lower())
        self.assertGreaterEqual(text.count('Unsupported'), 3)
        self.assertFalse(panel.hidden)
        self.assertEqual(len(panel.links), 4)
        for link in panel.links:
            self.assertTrue((ROOT / 'web' / link.split('#')[0]).is_file(), link)

    def test_main_page_links_to_fidelity_status(self):
        main = (ROOT / 'web/index.html').read_text()
        self.assertIn('href="./tools.html#fidelity-title"', main)
        self.assertIn('Evidence status', main)


if __name__ == '__main__':
    unittest.main()
