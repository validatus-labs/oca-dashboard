#!/usr/bin/env python3
"""Export the public-facing, open activity rows from the configured Radar report."""
import argparse
from datetime import datetime, timezone
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

RADAR_URL = 'https://lab.odoo-radar.validatus.com/'
MAX_BYTES = 30_000_000
MAX_ROWS = 20_000
GITHUB_PATH = re.compile(r'^/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)/(issues|pull)/([1-9][0-9]*)/?$')
STAMP = re.compile(r'Last delta:\s*(\d{1,2} [A-Z][a-z]{2} \d{4}, \d{2}:\d{2} UTC)')

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError('Radar redirect is not allowed')

class ActivityParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.in_table = False
        self.tables = 0
        self.row = None
        self.cell = None
        self.rows = []
        self.anchor = None
        self.headers = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'table' and attrs.get('id') == 'activity-table':
            self.tables += 1
            self.in_table = True
        if not self.in_table:
            return
        if tag == 'tr':
            if self.row is not None:
                raise ValueError('Unexpected nested activity row')
            self.row = {'attrs': attrs, 'cells': []}
        elif tag in ('td', 'th') and self.row is not None:
            self.cell = {'tag': tag, 'text': [], 'links': []}
        elif tag == 'a' and self.cell is not None:
            self.anchor = {'href': attrs.get('href', ''), 'text': []}
            self.cell['links'].append(self.anchor)

    def handle_data(self, data):
        if self.cell is not None:
            self.cell['text'].append(data)
        if self.anchor is not None:
            self.anchor['text'].append(data)

    def handle_endtag(self, tag):
        if not self.in_table:
            return
        if tag == 'a':
            self.anchor = None
        elif tag in ('td', 'th') and self.cell is not None:
            self.row['cells'].append(self.cell)
            self.cell = None
        elif tag == 'tr' and self.row is not None:
            if len(self.rows) >= MAX_ROWS:
                raise ValueError('Radar row limit exceeded')
            self.rows.append(self.row)
            self.row = None
        elif tag == 'table':
            self.in_table = False

def clean_text(parts, limit):
    return ' '.join(' '.join(parts).split())[:limit]

def parse_report(html):
    if len(html) > MAX_BYTES:
        raise ValueError('Radar report is too large')
    stamp = STAMP.search(html)
    if not stamp:
        raise ValueError('Radar collection timestamp missing')
    source_at = datetime.strptime(stamp.group(1), '%d %b %Y, %H:%M UTC').replace(tzinfo=timezone.utc).isoformat()
    parser = ActivityParser()
    parser.feed(html)
    if parser.tables != 1 or not parser.rows:
        raise ValueError('Radar activity table missing or ambiguous')
    header = [clean_text(c['text'], 200) for c in parser.rows[0]['cells']]
    expected = ['Title', 'Type', 'Reported version / PR target', 'Linked PR evidence', 'Opened (UTC)', 'Upstream modules / remaining work', 'Our potentially connected modules', 'State / last scan', 'Why it is shown', 'Last updated (UTC)']
    if header != expected:
        raise ValueError('Radar activity table schema changed')
    items = []
    seen = set()
    for row in parser.rows[1:]:
        attrs, cells = row['attrs'], row['cells']
        if len(cells) != len(expected) or attrs.get('data-state') not in ('open', 'closed') or attrs.get('data-type') not in ('issue', 'pull_request'):
            raise ValueError('Unexpected Radar activity row')
        if attrs['data-state'] != 'open':
            continue
        links = cells[0]['links']
        if not links:
            raise ValueError('Activity item has no source link')
        url = urlsplit(links[0]['href'])
        match = GITHUB_PATH.fullmatch(url.path)
        if (url.scheme != 'https' or url.hostname != 'github.com' or url.port is not None or url.username or url.password or url.query or url.fragment or not match):
            raise ValueError('Unexpected upstream GitHub link')
        owner, repo, kind, number = match.groups()
        if (kind == 'issues') != (attrs['data-type'] == 'issue'):
            raise ValueError('Activity type and GitHub link disagree')
        key = (owner.lower(), repo.lower(), kind, int(number))
        if key in seen:
            raise ValueError('Duplicate activity item')
        seen.add(key)
        title = clean_text(links[0]['text'], 400)
        if not title:
            raise ValueError('Activity item title missing')
        linked_pr = attrs.get('data-pr', 'unknown')
        if linked_pr not in ('open', 'closed', 'none', 'not_checked', 'not_applicable', 'unknown'):
            raise ValueError('Unexpected linked PR status')
        items.append({'title': title, 'repository': owner + '/' + repo, 'number': int(number),
                      'type': attrs['data-type'], 'url': 'https://github.com' + url.path.rstrip('/'),
                      'version': clean_text(cells[2]['text'], 120),
                      'modules': clean_text(cells[5]['text'], 400),
                      'linked_pr': linked_pr,
                      'updated': clean_text(cells[9]['text'], 100)})
    return {'schema': 1, 'source': 'Odoo Radar activity report', 'source_collected_at': source_at,
            'exported_at': datetime.now(timezone.utc).isoformat(), 'items': items}

def read_history(path):
    if not path or not Path(path).is_file():
        return None
    snapshot = json.loads(Path(path).read_text())
    if (not isinstance(snapshot, dict) or snapshot.get('schema') != 1 or
        not isinstance(snapshot.get('items'), list) or not isinstance(snapshot.get('source_collected_at'), str) or
        not isinstance(snapshot.get('exported_at'), str)):
        raise ValueError('Invalid saved Radar snapshot')
    return snapshot

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--site', default='site')
    p.add_argument('--fallback', help='Last successfully exported public snapshot')
    args = p.parse_args()
    history = read_history(args.fallback)
    try:
        opener = build_opener(NoRedirect())
        with opener.open(Request(RADAR_URL, headers={'User-Agent': 'Validatus-OCA-Needed-Export'}), timeout=30) as response:
            if response.geturl() != RADAR_URL:
                raise ValueError('Unexpected Radar endpoint')
            raw = response.read(MAX_BYTES + 1)
        snapshot = parse_report(raw.decode('utf-8'))
        if history and all(snapshot[k] == history.get(k) for k in ('schema', 'source', 'source_collected_at', 'items')):
            snapshot = history
    except (OSError, ValueError, UnicodeError) as error:
        # Never publish an empty list as if a failed collection found no work.
        print(f'Radar export unavailable ({type(error).__name__}); using last saved snapshot if available.')
        snapshot = history
    if snapshot is None:
        print('No saved Radar snapshot; the Needed page will show unavailable.')
        return
    out = Path(args.site)
    out.mkdir(parents=True, exist_ok=True)
    (out / 'needed-data.js').write_text('window.NEEDED_DATA = ' + json.dumps(snapshot, ensure_ascii=True, separators=(',', ':')) + ';\n')
    (out / 'needed-data.json').write_text(json.dumps(snapshot, ensure_ascii=True, indent=2) + '\n')
    print(f"Exported {len(snapshot['items'])} open Radar activity items; latest delta {snapshot['source_collected_at']}.")

if __name__ == '__main__':
    main()
