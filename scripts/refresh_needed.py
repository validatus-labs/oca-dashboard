#!/usr/bin/env python3
"""Refresh the public Needed snapshot directly from GitHub using the migrated watch scope."""
import argparse
from collections import defaultdict
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import re
from urllib.parse import quote, urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

NAME = re.compile(r'^[A-Za-z0-9_.-]+$')
MODULE = re.compile(r'^[a-z][a-z0-9_]*$')
VERSION = re.compile(r'(?<!\d)((?:1[0-9]|2[0-9])\.0)(?!\d)')
MAX_SEARCH_PAGES = 10
MAX_FILE_PAGES = 30

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError('GitHub API redirect refused')

class Client:
    def __init__(self, token):
        if not token:
            raise ValueError('GITHUB_TOKEN is required')
        self.token = token
        self.opener = build_opener(NoRedirect())
    def request(self, path, params=None, payload=None):
        if not path.startswith('/') or '..' in path or '\\' in path or '://' in path:
            raise ValueError('Unsafe GitHub API path')
        url = 'https://api.github.com' + path + ('?' + urlencode(params) if params else '')
        headers = {'Accept':'application/vnd.github+json','User-Agent':'Validatus-Needed-Daily','Authorization':'Bearer '+self.token,'X-GitHub-Api-Version':'2022-11-28'}
        body = json.dumps(payload).encode() if payload is not None else None
        if body is not None: headers['Content-Type'] = 'application/json'
        with self.opener.open(Request(url, headers=headers, data=body), timeout=45) as response:
            value = json.load(response)
        if isinstance(value, dict) and value.get('errors'):
            raise ValueError('GitHub GraphQL returned errors; previous snapshot retained')
        return value
    def verify_public(self, repository):
        value = self.request('/repos/' + repository)
        if not isinstance(value,dict) or value.get('private') is not False or str(value.get('full_name','')).lower() != repository.lower():
            raise ValueError('Watched repository is not verified public')
    def search(self, repository, start, end):
        query = f'repo:{repository} updated:{format_time(start)}..{format_time(end)}'
        first = self.request('/search/issues', {'q':query, 'per_page':100, 'page':1, 'sort':'updated', 'order':'asc'})
        total = first.get('total_count')
        if first.get('incomplete_results') or not isinstance(total, int) or not isinstance(first.get('items'), list):
            raise ValueError('Incomplete GitHub search; previous snapshot retained')
        if total > 1000:
            seconds = int((end-start).total_seconds())
            if seconds < 2: raise ValueError('Search window too dense to enumerate safely')
            middle = start + timedelta(seconds=seconds//2)
            return self.search(repository,start,middle) + self.search(repository,middle,end)
        rows = list(first['items'])
        for page in range(2, (total + 99)//100 + 1):
            if page > MAX_SEARCH_PAGES: raise ValueError('Search page limit exceeded')
            result = self.request('/search/issues', {'q':query, 'per_page':100, 'page':page, 'sort':'updated', 'order':'asc'})
            if result.get('incomplete_results') or not isinstance(result.get('items'), list):
                raise ValueError('Incomplete GitHub search page')
            rows.extend(result['items'])
        if len(rows) < total:
            raise ValueError('Search results changed during pagination; previous snapshot retained')
        return rows
    def pull_files(self, repository, numbers, watched_branch):
        owner, repo = repository.split('/')
        found = {}
        for offset in range(0, len(numbers), 20):
            batch = numbers[offset:offset+20]
            selections = ' '.join(f'p{n}:pullRequest(number:{n}){{baseRefName changedFiles files(first:100){{nodes{{path changeType}} pageInfo{{hasNextPage endCursor}}}}}}' for n in batch)
            query = 'query($owner:String!,$repo:String!){repository(owner:$owner,name:$repo){'+selections+'}}'
            data = self.request('/graphql', payload={'query':query,'variables':{'owner':owner,'repo':repo}}).get('data',{}).get('repository')
            if not isinstance(data,dict): raise ValueError('Public repository not available')
            for n in batch:
                pr = data.get(f'p{n}')
                if not isinstance(pr,dict) or not isinstance(pr.get('changedFiles'),int): raise ValueError('PR file evidence unavailable')
                if pr.get('baseRefName') != watched_branch:
                    found[n] = {'branch':pr.get('baseRefName'),'paths':[]}
                    continue
                file_connection = pr.get('files')
                files = file_connection.get('nodes') if isinstance(file_connection,dict) else None
                info = file_connection.get('pageInfo') if isinstance(file_connection,dict) else None
                pages = 1
                if isinstance(files,list) and isinstance(info,dict):
                    while info.get('hasNextPage'):
                        pages += 1
                        if pages > MAX_FILE_PAGES: raise ValueError('PR file evidence exceeds safety limit')
                        query2 = 'query($owner:String!,$repo:String!,$number:Int!,$cursor:String!){repository(owner:$owner,name:$repo){pullRequest(number:$number){files(first:100,after:$cursor){nodes{path changeType} pageInfo{hasNextPage endCursor}}}}}'
                        res = self.request('/graphql',payload={'query':query2,'variables':{'owner':owner,'repo':repo,'number':n,'cursor':info['endCursor']}})
                        next_files = res['data']['repository']['pullRequest']['files']
                        if not isinstance(next_files,dict):
                            files = None
                            break
                        files += next_files['nodes']; info = next_files['pageInfo']
                # GraphQL can omit file connections, and does not provide prior paths for renames.
                if files is None or any(f.get('changeType') == 'RENAMED' for f in files):
                    rest = []
                    for p in range(1, MAX_FILE_PAGES+1):
                        rows = self.request(f'/repos/{owner}/{repo}/pulls/{n}/files', {'per_page':100,'page':p})
                        if not isinstance(rows,list): raise ValueError('Invalid PR file response')
                        rest.extend(rows)
                        if len(rows)<100: break
                    if len(rest) != pr['changedFiles']: raise ValueError(f'Incomplete file evidence for {repository}#{n}')
                    paths = [v for f in rest for v in (f.get('filename'),f.get('previous_filename')) if v]
                else:
                    if len(files) != pr['changedFiles']: raise ValueError(f'Incomplete file evidence for {repository}#{n}')
                    paths = [f['path'] for f in files]
                found[n] = {'branch':pr['baseRefName'],'paths':paths}
        return found

def format_time(value):
    return value.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace('+00:00','Z')

def parse_time(value):
    d = datetime.fromisoformat(value.replace('Z','+00:00'))
    if d.tzinfo is None: raise ValueError('Timestamp must include a timezone')
    return d.astimezone(timezone.utc)

def valid_config(config):
    if config.get('schema') != 1 or not isinstance(config.get('repositories'),list): raise ValueError('Invalid watch config')
    seen=set()
    for r in config['repositories']:
        parts = r.get('repository','').split('/')
        if len(parts)!=2 or not all(NAME.fullmatch(v) and v not in ('.','..') for v in parts) or r['repository'].lower() in seen:
            raise ValueError('Invalid or duplicate watched repository')
        if not NAME.fullmatch(r.get('branch','')) or not isinstance(r.get('modules'),list) or any(not MODULE.fullmatch(m) for m in r['modules']): raise ValueError('Invalid watch branch or module')
        seen.add(r['repository'].lower())
    return config

def normalized(text):
    return re.sub(r'[^a-z0-9]+','_',text.lower()).strip('_')

def issue_versions(item):
    def versions(text):
        found=set(VERSION.findall(text))
        for a,b in re.findall(r'(\d{2})\.0\s*[-–]\s*(\d{2})\.0',text): found.update(f'{i}.0' for i in range(int(a),int(b)+1))
        return sorted(found)
    title=item.get('title') or ''; result=versions(title)
    if not result: result=sorted({v+'.0' for v in re.findall(r'\bOdoo\s+(1[0-9]|2[0-9])\b',title,re.I)})
    if result: return result
    body=item.get('body') or ''
    selected=' '.join(re.findall(r'^\s*[-*]\s*\[[xX]\]\s*(.+)$',body,re.M)); result=versions(selected)
    if result: return result
    section=re.search(r'^#{1,6}\s*Odoo Version\s*\n(.*?)(?=^#{1,6}\s|\Z)',body,re.M|re.S|re.I)
    if section:
        result=versions(re.sub(r'^\s*[-*]\s*\[ \].*$','',section[1],flags=re.M))
        if result:return result
    return versions(' '.join(x.get('name','') for x in item.get('labels',[]) if isinstance(x,dict)))

def matched_paths(paths, repo_id, modules):
    found=set()
    for path in paths:
        parts=path.split('/')
        if repo_id in ('odoo-core','oca-ocb'):
            candidate=parts[1] if len(parts)>2 and parts[0]=='addons' else (parts[2] if len(parts)>3 and parts[:2]==['odoo','addons'] else None)
        elif repo_id=='oca-openupgrade':
            candidate=parts[1] if len(parts)>2 and parts[0]=='openupgrade_scripts' else None
            if candidate=='scripts' and len(parts)>3: candidate=parts[2]
        else: candidate=parts[0] if len(parts)>1 else None
        if candidate in modules: found.add(candidate)
    return sorted(found)

def update_snapshot(client, config, previous, now):
    valid_config(config)
    if previous.get('schema')!=1 or not isinstance(previous.get('items'),list): raise ValueError('A verified baseline snapshot is required')
    fingerprint=hashlib.sha256(json.dumps(config,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    if previous.get('watch_config_sha256') not in (None,fingerprint): raise ValueError('Watch configuration changed; explicit reindex required')
    start=parse_time(previous.get('scanned_until') or previous['source_collected_at'])-timedelta(minutes=5)
    end=now.astimezone(timezone.utc).replace(microsecond=0)-timedelta(minutes=10)
    if start>=end: raise ValueError('No safe time window available')
    records={item['url']:dict(item) for item in previous['items']}
    for item in records.values():
        if item.get('type')=='issue': item['linked_pr']='not_checked'
    for watch in config['repositories']:
        repository=watch['repository']; owner,repo=repository.split('/')
        if not watch['modules']: continue
        client.verify_public(repository)
        print(f'Checking public updates in {repository}...', flush=True)
        changes=client.search(repository,start,end)
        print(f'{repository}: {len(changes)} updated search records.', flush=True)
        by_number={}
        for item in changes:
            number=item.get('number'); url=item.get('html_url'); kind='pull' if 'pull_request' in item else 'issues'
            if not isinstance(number,int) or number<=0 or url!=f'https://github.com/{repository}/{kind}/{number}' or item.get('state') not in ('open','closed'):
                raise ValueError('Unexpected public search result')
            by_number[(kind,number)]=item
        open_pulls=sorted(n for (kind,n),v in by_number.items() if kind=='pull' and v['state']=='open')
        print(f'{repository}: checking file evidence for {len(open_pulls)} open PRs.', flush=True)
        evidence=client.pull_files(repository,open_pulls,watch['branch'])
        for (kind,number), item in by_number.items():
            url=item['html_url']
            if item['state']!='open': records.pop(url,None); continue
            if kind=='pull':
                detail=evidence[number]
                if detail['branch']!=watch['branch']:
                    records.pop(url,None);continue
                modules=matched_paths(detail['paths'],watch['id'],set(watch['modules']))
                version=detail['branch']+' target branch'; link_status='not_applicable'
            else:
                versions=issue_versions(item)
                if versions and re.fullmatch(r'\d+\.0',watch['branch']) and not set(versions).intersection({'18.0','19.0',watch['branch']}):
                    records.pop(url,None);continue
                text=normalized(' '.join([item.get('title') or '',item.get('body') or '']+[l.get('name','') for l in item.get('labels',[]) if isinstance(l,dict)]))
                modules=sorted(m for m in watch['modules'] if re.search(r'(?:^|_)'+re.escape(normalized(m))+r'(?:_|$)',text))
                version=', '.join(versions) if versions else 'Unknown'; link_status='not_checked'
            if not modules:
                records.pop(url,None);continue
            records[url]={'title':str(item.get('title') or '')[:400], 'repository':repository,'number':number,'type':'issue' if kind=='issues' else 'pull_request','url':url,'version':version,'modules':', '.join(modules),'linked_pr':link_status,'updated':str(item.get('updated_at') or '')[:100]}
    return {'schema':1,'source':'GitHub daily watch matching','source_collected_at':format_time(end),'exported_at':format_time(now),'scanned_until':format_time(end),'watch_config_sha256':fingerprint,'items':sorted(records.values(),key=lambda x:(x['title'].casefold(),x['url']))}

def main():
    p=argparse.ArgumentParser();p.add_argument('--config',default='config/needed-watch.json');p.add_argument('--history',required=True);p.add_argument('--output',required=True);a=p.parse_args()
    config=json.loads(Path(a.config).read_text()); history=json.loads(Path(a.history).read_text())
    result=update_snapshot(Client(os.getenv('GITHUB_TOKEN')),config,history,datetime.now(timezone.utc))
    Path(a.output).write_text(json.dumps(result,ensure_ascii=True,indent=2)+'\n')
    print(f"Daily GitHub matching completed through {result['scanned_until']}; {len(result['items'])} open items.")

if __name__=='__main__':main()
