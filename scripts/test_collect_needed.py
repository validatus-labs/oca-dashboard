import unittest
import json
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch
import collect_needed
from collect_needed import parse_report

HEADERS = ['Title', 'Type', 'Reported version / PR target', 'Linked PR evidence', 'Opened (UTC)', 'Upstream modules / remaining work', 'Our potentially connected modules', 'State / last scan', 'Why it is shown', 'Last updated (UTC)']

def report(url='https://github.com/OCA/helpdesk/issues/123', state='open', kind='issue', extra=''):
    header = ''.join('<th>'+v+'</th>' for v in HEADERS)
    cells = [f'<a href="{url}">A &amp; B</a>', 'Issue', '19.0', 'No linked PR found', 'date', 'helpdesk', 'PRIVATE_LOCAL_MODULE', 'open', 'hint', 'date']
    return 'Last delta: 12 Dec 2026, 07:52 UTC. <table id="activity-table"><tr>'+header+'</tr><tr data-state="'+state+'" data-type="'+kind+'" data-pr="none">'+''.join('<td>'+v+'</td>' for v in cells)+'</tr></table>'+extra

class NeededTests(unittest.TestCase):
    def test_only_allowlisted_fields_exported(self):
        data = parse_report(report())
        self.assertEqual(len(data['items']), 1)
        self.assertEqual(data['items'][0]['title'], 'A & B')
        self.assertEqual(data['items'][0]['repository'], 'OCA/helpdesk')
        self.assertNotIn('PRIVATE_LOCAL_MODULE', str(data))
        self.assertEqual(data['source_collected_at'], '2026-12-12T07:52:00+00:00')

    def test_closed_items_are_not_needed(self):
        self.assertEqual(parse_report(report(state='closed'))['items'], [])

    def test_rejects_untrusted_or_mismatched_links(self):
        for url in ['https://evil.example/OCA/helpdesk/issues/123', 'https://github.com.evil.example/OCA/helpdesk/issues/123', 'https://github.com/OCA/helpdesk/pull/123', 'https://github.com/OCA/helpdesk/issues/123?token=x']:
            with self.subTest(url=url), self.assertRaises(ValueError):
                parse_report(report(url=url))

    def test_changed_or_ambiguous_source_schema_fails_closed(self):
        with self.assertRaises(ValueError):
            parse_report(report().replace('Upstream modules / remaining work', 'Changed heading'))
        with self.assertRaises(ValueError):
            parse_report(report(extra=report()))
        with self.assertRaises(ValueError):
            parse_report(report().replace('Last delta:', 'No timestamp:'))

    def test_outage_retains_last_known_snapshot(self):
        data = parse_report(report())
        with tempfile.TemporaryDirectory() as tmp:
            history = Path(tmp) / 'history.json'
            history.write_text(json.dumps(data))
            target = Path(tmp) / 'site'
            with patch.object(sys, 'argv', ['collect_needed.py', '--site', str(target), '--fallback', str(history)]), patch.object(collect_needed, 'build_opener', side_effect=OSError('offline')):
                collect_needed.main()
            self.assertEqual(json.loads((target / 'needed-data.json').read_text()), data)
            self.assertIn('window.NEEDED_DATA', (target / 'needed-data.js').read_text())

    def test_outage_without_history_does_not_claim_empty_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / 'site'
            with patch.object(sys, 'argv', ['collect_needed.py', '--site', str(target)]), patch.object(collect_needed, 'build_opener', side_effect=OSError('offline')):
                collect_needed.main()
            self.assertFalse((target / 'needed-data.json').exists())

if __name__ == '__main__':
    unittest.main()
