#!/usr/bin/env python3
"""Publish the most recent validated public Needed snapshot, without collecting data."""
import argparse
import json
from pathlib import Path
from collect_needed import read_history

def main():
    p=argparse.ArgumentParser();p.add_argument('--history',required=True);p.add_argument('--site',default='site');a=p.parse_args()
    snapshot=read_history(a.history)
    if snapshot is None:
        print('No saved Needed snapshot; page will show unavailable.')
        return
    out=Path(a.site);out.mkdir(parents=True,exist_ok=True)
    (out/'needed-data.js').write_text('window.NEEDED_DATA = '+json.dumps(snapshot,ensure_ascii=True,separators=(',',':'))+';\n')
    (out/'needed-data.json').write_text(json.dumps(snapshot,ensure_ascii=True,indent=2)+'\n')
    print(f"Published {len(snapshot['items'])} open Needed items from the last successful collection.")

if __name__=='__main__': main()
