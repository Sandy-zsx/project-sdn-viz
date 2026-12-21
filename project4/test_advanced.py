import unittest
from server import app
from advanced import intervals, weighted, budget
from placement import assign,integer
from model import scenario
from fusion import records


class Advanced(unittest.TestCase):
    def test_limits(self):
        self.assertEqual(intervals(((1,1),),(10,),0),[(0,10),(0,10)])
        self.assertEqual(intervals(((1,),),(10,),2),[(8,12)])
        with self.assertRaises(ValueError):
            intervals(((1,),),(-1,),0)

    def test_capacity(self):
        caps=budget([1,2],dict(resources=[[1,1,0],[4,1,2]]),2)
        paths=[[1,2],[1,2]]
        self.assertEqual(caps,{1:0,2:1})
        self.assertEqual(weighted(paths,caps,[1,99]),{1:2})
        self.assertEqual(integer(paths,2,caps),1)
        self.assertEqual(weighted(paths,{1:0,2:0},[1,1]),{})
        for method in ['random','greedy','short','max']:
            self.assertEqual(list(assign(paths,caps,method).values()),[2])

    def test_preserve(self):
        paths=[[1,2],[1,2]]
        self.assertEqual(weighted(paths,{1:1,2:1},[0,0],{0:2,1:1}),{0:2,1:1})

    def test_endpoints(self):
        client=app.test_client()
        params=dict(name='campus',n=6,c=1,alg='NNLS',seed=42,route='spf',eps=0,
                    weights=[1]*6,targets=[1,0,1],repeats=2,lam=.1,mode='loss')
        for action in ['bounds','compare','recommend','noise','route','dynamic']:
            res=client.post('/api/p4/advanced',json=dict(params,action=action))
            self.assertEqual(res.status_code,200,(action,res.data[:200]))
            x=res.json
            if action=='compare':
                self.assertEqual(x['rows']['max']['count'],x['milp'])
                self.assertGreaterEqual(x['rows']['oracle']['volume'],x['rows']['max']['volume'])
            if action=='noise':self.assertEqual(len(x['rows']),30)
            if action=='route':self.assertTrue(x['rows'][0][-1])
            if action=='recommend':self.assertLessEqual(x['c'],2)
            if action=='dynamic':self.assertEqual(len(x['rows']),15)

    def test_history(self):
        client=app.test_client()
        for action in ['route','bounds','compare']:
            import json
            d=json.loads(records()['shared-spf-max-1'].read_text())
            res=client.post('/api/p4/advanced',json=dict(record='shared-spf-max-1',c=1,
                    alg='NNLS',action=action,eps=1e6,weights=[1]*len(d['flows'])))
            self.assertEqual(res.status_code,200,res.data[:200])
