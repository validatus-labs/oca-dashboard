import unittest
from datetime import datetime, timezone
from refresh_needed import update_snapshot, matched_paths, issue_versions

CONFIG={'schema':1,'repositories':[{'id':'oca-helpdesk','repository':'OCA/helpdesk','branch':'19.0','modules':['helpdesk_mgmt']}]}
NOW=datetime(2026,12,12,8,0,tzinfo=timezone.utc)
def issue(number,state='open',title='[19.0] helpdesk_mgmt: broken'):
    return {'number':number,'state':state,'title':title,'body':'','labels':[],'html_url':f'https://github.com/OCA/helpdesk/issues/{number}','updated_at':'2026-12-12T07:30:00Z'}
def pr(number,state='open'):
    return {'number':number,'state':state,'title':'Fix helpdesk','body':'','labels':[],'html_url':f'https://github.com/OCA/helpdesk/pull/{number}','pull_request':{},'updated_at':'2026-12-12T07:30:00Z'}
def baseline():
    return {'schema':1,'source_collected_at':'2026-12-12T07:00:00Z','items':[{'title':'Old','url':'https://github.com/OCA/helpdesk/issues/1','repository':'OCA/helpdesk','number':1,'type':'issue','linked_pr':'none'}]}
class Fake:
    def verify_public(self,repo): pass
    def search(self,repo,start,end): return [issue(1,'closed'),issue(2),issue(3,title='unrelated'),pr(4)]
    def pull_files(self,repo,numbers,watched_branch): return {4:{'branch':'19.0','paths':['helpdesk_mgmt/models/ticket.py']}}
class RefreshTests(unittest.TestCase):
    def test_migrated_scope_refreshes_and_preserves_no_false_link_claims(self):
        x=update_snapshot(Fake(),CONFIG,baseline(),NOW)
        self.assertEqual({i['number'] for i in x['items']},{2,4})
        self.assertEqual(next(i for i in x['items'] if i['number']==2)['linked_pr'],'not_checked')
        self.assertEqual(x['scanned_until'],'2026-12-12T07:50:00Z')
        self.assertEqual(x['source'],'GitHub daily watch matching')
    def test_config_change_fails_closed(self):
        old=baseline();old['watch_config_sha256']='bad'
        with self.assertRaises(ValueError):update_snapshot(Fake(),CONFIG,old,NOW)
    def test_empty_or_future_cursor_fails_closed(self):
        old=baseline();old['source_collected_at']='2026-12-13T00:00:00Z'
        with self.assertRaises(ValueError):update_snapshot(Fake(),CONFIG,old,NOW)
    def test_paths_and_reported_versions(self):
        self.assertEqual(matched_paths(['addons/web/x.js','odoo/addons/base/x.py'],'odoo-core',{'web','base'}),['base','web'])
        self.assertEqual(matched_paths(['openupgrade_scripts/scripts/account/upgrade.py'],'oca-openupgrade',{'account'}),['account'])
        self.assertEqual(issue_versions({'title':'Odoo 18 error','body':'','labels':[]}),['18.0'])
        self.assertEqual(issue_versions({'title':'error','body':'- [ ] 17.0\n- [x] 19.0','labels':[]}),['19.0'])
if __name__=='__main__':unittest.main()
