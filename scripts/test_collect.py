import unittest
from collect import summarize_checks, valid_pr, commit_statuses, discovery, collect

def repo(owner,name,id=1,private=False,**kwargs):
    return dict(owner={'login':owner},name=name,id=id,private=private,**kwargs)

def pr(number=8, fork='demo', private=False, merged=False):
    return dict(number=number,base={'repo':repo('OCA','demo',1),'ref':'19.0'},head={'repo':repo('validatus-labs',fork,2,private),'sha':'a'*40,'label':'validatus-labs:19.0-fix-demo'},title='[19.0][FIX] demo: fix',state='closed' if merged else 'open',merged=merged,created_at='2026-11-01T00:00:00Z',merged_at='2026-11-02T00:00:00Z' if merged else None)

class TestCollector(unittest.TestCase):
    def test_matrix_and_missing(self):
        rows=[{'id':i,'status':'completed','conclusion':'success','name':'test'} for i in (1,2)]
        self.assertEqual(summarize_checks(rows+rows)['success'],2)
        self.assertEqual(summarize_checks([])['state'],'missing')
        self.assertEqual(summarize_checks(rows+[{'id':3,'status':'completed','conclusion':'skipped'}])['state'],'unknown')
        self.assertEqual(summarize_checks(rows+[{'id':3,'status':'completed','conclusion':'failure'}])['state'],'failure')
    def test_identity(self):
        self.assertTrue(valid_pr(pr(),'demo','demo',2))
        self.assertFalse(valid_pr(pr(private=True),'demo','demo',2))
        self.assertFalse(valid_pr(pr(),'demo','demo',3))
        p=pr(merged=True);p['head']['repo']=None
        self.assertFalse(valid_pr(p,'demo','demo'))
        self.assertTrue(valid_pr(p,'demo','demo',historical=True))
    def test_commit_status_latest_and_missing(self):
        class API:
            def pages(self,*a,**k):return [{'context':'CLA Signing','state':'failure','id':1,'updated_at':'2026-01-01'},{'context':'CLA Signing','state':'success','id':2,'updated_at':'2026-01-02'}]
        self.assertEqual(commit_statuses(API(),'demo','a'*40),('success','missing'))
    def test_discovery_public_only(self):
        class API:
            def pages(self,path,**kwargs):
                if path.startswith('/orgs/'):return [repo('validatus-labs','demo',2,fork=True),repo('validatus-labs','not-public',3,True,fork=True),repo('validatus-labs','odoo',4,fork=True)]
                if path.endswith('/branches'):return [{'name':'19.0'},{'name':'19.0-fix-demo'}]
                if path.endswith('/pulls'):return [pr(),pr(9,private=True)]
                raise AssertionError(path)
            def get(self,path):
                name=path.rsplit('/',1)[-1];parent=repo('OCA' if name=='demo' else 'odoo',name,1)
                return repo('validatus-labs',name,2,fork=True,parent=parent,source=parent)
        self.assertEqual(list(discovery(API(),{})),[('demo',8)])
    def test_collect_exact_public_state(self):
        class API:
            def get(self,path):return pr(merged=True)
            def pages(self,path,**kwargs):
                if path.endswith('/check-runs'):return [{'id':1,'status':'completed','conclusion':'success'}]
                if path.endswith('/statuses'):return [{'id':1,'context':'runboat/build','state':'success'}]
                raise AssertionError(path)
        snap,index=collect(API(),{('demo',8):{'repo':'demo','number':8,'fork':'demo'}})
        row=snap['contributions'][0]
        self.assertEqual((row['state'],row['cla'],row['runboat'],row['ci']['success']),('merged','missing','success',1))
        self.assertEqual(index[0]['fork_id'],2)
if __name__=='__main__':unittest.main()
