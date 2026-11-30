#!/usr/bin/env python3
"""Build a public-only OCA contribution snapshot. No upstream writes or PR execution."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
from urllib.parse import urlencode, quote
from urllib.request import Request, build_opener, HTTPRedirectHandler

LABS = 'validatus-labs'
REPO_RE = re.compile(r'^[A-Za-z0-9_.-]+$')
SHA_RE = re.compile(r'^[0-9a-f]{40}$')
TOPIC_RE = re.compile(r'^\d+\.\d+[-_/].+$')
MODULE_RE = re.compile(r'^(?:\[[^\]]+\]\s*)+([a-z][a-z0-9_]+)\s*:')
MAX_PAGES = 20

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise RuntimeError('Unexpected API redirect')

class API:
    def __init__(self, token):
        self.token = token
        self.opener = build_opener(NoRedirect())
        self.remaining = None
    def get(self, path, **params):
        if not path.startswith('/') or '://' in path or '..' in path or '\\' in path:
            raise ValueError('Unsafe API path')
        if self.remaining is not None and self.remaining < 5:
            raise RuntimeError('GitHub API rate budget exhausted; keep the last deployment')
        url = 'https://api.github.com' + path + ('?' + urlencode(params) if params else '')
        headers = {'Accept':'application/vnd.github+json','User-Agent':'Validatus-OCA-Tracker','X-GitHub-Api-Version':'2022-11-28'}
        if self.token:
            headers['Authorization'] = 'Bearer ' + self.token
        with self.opener.open(Request(url, headers=headers, method='GET'), timeout=30) as response:
            self.remaining = int(response.headers.get('X-RateLimit-Remaining', '5000'))
            return json.load(response)
    def pages(self, path, *, key=None, **params):
        rows = []
        for page in range(1, MAX_PAGES+1):
            value = self.get(path, per_page=100, page=page, **params)
            batch = value[key] if key else value
            if not isinstance(batch, list):
                raise ValueError('Unexpected pagination response')
            rows.extend(batch)
            if len(batch) < 100:
                if key and value.get('total_count', len(rows)) != len(rows):
                    raise ValueError('Incomplete check run response')
                return rows
        raise RuntimeError('Pagination safety limit reached; snapshot not published')

def safe_repo(s):
    if not isinstance(s,str) or not REPO_RE.fullmatch(s) or s in ('.','..'):
        raise ValueError('Invalid public repository name')
    return s

def validate_ref(row):
    return (safe_repo(row['repo']), int(row['number']))

def repo_owner(repo):
    return ((repo or {}).get('owner') or {}).get('login','').lower()

def is_public_oca(repo):
    return bool(repo) and repo.get('private') is False and repo_owner(repo) == 'oca'

def public_forks(api):
    result = []
    for listing in api.pages('/orgs/'+LABS+'/repos', type='public', sort='full_name'):
        if listing.get('private') is not False or listing.get('fork') is not True or repo_owner(listing)!=LABS:
            continue
        name = safe_repo(listing['name'])
        detail = api.get('/repos/'+LABS+'/'+name)
        parent = detail.get('parent')
        source = detail.get('source')
        # A genuine direct OCA fork only; native Odoo and other projects are excluded.
        if (repo_owner(detail)==LABS and detail.get('private') is False and detail.get('fork') is True
            and is_public_oca(parent) and is_public_oca(source)
            and parent.get('id')==source.get('id')):
            result.append((safe_repo(parent['name']), name, detail['id']))
    return sorted(set(result))

def valid_pr(pr, upstream, fork, fork_id=None, historical=False):
    base = pr.get('base') or {}; head = pr.get('head') or {}
    br = base.get('repo'); hr = head.get('repo')
    if not is_public_oca(br) or br.get('name')!=upstream:
        return False
    if hr is not None:
        return (hr.get('private') is False and repo_owner(hr)==LABS and hr.get('name')==fork
                and (fork_id is None or hr.get('id')==fork_id))
    # A previously verified catalog entry remains trackable after fork deletion.
    # New discoveries never rely only on a text label.
    return historical and pr.get('state')=='closed' and head.get('label','').startswith(LABS+':')

def discovery(api, known):
    entries = dict(known)
    for upstream,fork,fork_id in public_forks(api):
        for branch in api.pages('/repos/'+LABS+'/'+fork+'/branches'):
            ref=branch.get('name','')
            if not TOPIC_RE.fullmatch(ref):
                continue
            for pr in api.pages('/repos/OCA/'+upstream+'/pulls', state='all', head=LABS+':'+ref):
                if valid_pr(pr, upstream, fork, fork_id):
                    key=(upstream,int(pr['number']))
                    if key not in entries:
                        entries[key]={'repo':upstream,'number':key[1],'fork':fork,'fork_id':fork_id}
    return entries

def summarize_checks(runs):
    # Matrix jobs may share names. Deduplicate by check run ID, not display name.
    counts=Counter()
    seen=set()
    for row in runs:
        identifier=row['id']
        if identifier in seen:
            continue
        seen.add(identifier)
        status=row.get('conclusion') if row.get('status')=='completed' else 'pending'
        counts[status or 'unknown']+=1
    total=sum(counts.values())
    if not total:
        state='missing'
    elif any(counts[k] for k in ('failure','timed_out','cancelled','action_required','startup_failure','stale')):
        state='failure'
    elif counts['pending']:
        state='pending'
    elif counts['success']==total:
        state='success'
    else:
        state='unknown'  # neutral / skipped are not successful checks
    return {'total':total,'success':counts['success'],'counts':dict(sorted((k,v) for k,v in counts.items() if v)),'state':state}

def commit_statuses(api, repo, sha):
    rows=api.pages('/repos/OCA/'+repo+'/commits/'+sha+'/statuses')
    latest={}
    for row in rows:
        context=row.get('context','')
        key=(row.get('updated_at') or row.get('created_at') or '', int(row.get('id') or 0))
        if context not in latest or key>latest[context][0]:
            latest[context]=(key,row.get('state','unknown'))
    def state(name):
        v=latest.get(name,(None,'missing'))[1]
        return v if v in ('success','failure','error','pending','missing') else 'unknown'
    return state('CLA Signing'),state('runboat/build')

def collect(api, entries):
    result=[]; index=[]
    for (repo,number), prior in sorted(entries.items()):
        fork=safe_repo(prior['fork'])
        pr=api.get('/repos/OCA/'+repo+'/pulls/'+str(number))
        if pr.get('number')!=number or not valid_pr(pr, repo, fork, prior.get('fork_id'), historical=True):
            raise ValueError(f'Public PR identity could not be verified: OCA/{repo}#{number}')
        head=pr['head']; sha=head['sha']
        if not SHA_RE.fullmatch(sha):
            raise ValueError('Invalid public commit SHA')
        fork_id=(head.get('repo') or {}).get('id') or prior.get('fork_id')
        version=pr['base']['ref']
        title=pr['title']
        match=MODULE_RE.match(title)
        module=prior.get('module') or (match.group(1) if match else None)
        name=prior.get('name') or (module.replace('_',' ').title() if module else title)
        ci=summarize_checks(api.pages('/repos/OCA/'+repo+'/commits/'+sha+'/check-runs',key='check_runs',filter='latest'))
        cla,runboat=commit_statuses(api,repo,sha)
        state='merged' if pr.get('merged') is True else ('open' if pr['state']=='open' else 'closed')
        if state=='open' and pr.get('merged_at'):
            raise ValueError('Inconsistent upstream PR state')
        # Re-read identity after status collection, preventing evidence from an outdated head.
        fresh=api.get('/repos/OCA/'+repo+'/pulls/'+str(number))
        if (fresh['head']['sha']!=sha or fresh['state']!=pr['state'] or fresh.get('merged')!=pr.get('merged')
            or not valid_pr(fresh,repo,fork,fork_id,historical=True)):
            raise RuntimeError(f'Upstream PR changed during collection: OCA/{repo}#{number}')
        row={'repo':repo,'number':number,'fork':fork,'name':name,'module':module,'title':title,
             'version':version,'state':state,'sha':sha,'created_at':pr.get('created_at'),'merged_at':pr.get('merged_at'),
             'ci':ci,'cla':cla,'runboat':runboat}
        result.append(row)
        index.append({'repo':repo,'number':number,'fork':fork,'fork_id':fork_id,'module':module,'name':name})
    return {'schema':1,'observed_at':datetime.now(timezone.utc).isoformat(),'contributions':result},index

def read_index(*paths):
    result={}
    for path in paths:
        if path and Path(path).is_file():
            for row in json.loads(Path(path).read_text()):
                key=validate_ref(row)
                if key[1]<=0: raise ValueError('Invalid PR number')
                safe_repo(row['fork'])
                # Only the public identifier and module labels enter the catalog.
                allowed={k:row[k] for k in ('repo','number','fork','fork_id','module','name') if k in row}
                result[key]=allowed
    return result

def main():
    p=argparse.ArgumentParser();p.add_argument('--seed',default='seed.json');p.add_argument('--history');p.add_argument('--index',required=True);p.add_argument('--site',default='site');args=p.parse_args()
    api=API(os.environ.get('GITHUB_TOKEN'))
    known=read_index(args.seed,args.history)
    snapshot,index=collect(api,discovery(api,known))
    out=Path(args.site);out.mkdir(parents=True,exist_ok=True)
    # JSON encoding, not executable API content or HTML. Client uses textContent.
    (out/'data.json').write_text(json.dumps(snapshot,ensure_ascii=True,indent=2)+'\n')
    (out/'data.js').write_text('window.OCA_DATA = '+json.dumps(snapshot,ensure_ascii=True,separators=(',',':'))+';\n')
    Path(args.index).write_text(json.dumps(index,ensure_ascii=True,sort_keys=True,indent=2)+'\n')
    print(f'Collected {len(index)} verified public OCA PRs.')
if __name__=='__main__': main()
