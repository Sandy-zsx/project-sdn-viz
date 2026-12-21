import unittest
from server import solve,app
from model import scenario
from placement import assign,optimal,integer
from research import aware
from inference import infer,evaluate,ALGORITHMS

class Verification(unittest.TestCase):
    def test_swap_and_capacity_replay(self):
        import json
        from pathlib import Path
        import numpy as np
        from analysis_view import diagnostics
        data=json.loads(Path(__file__).with_name('shared-spf-max-1.json').read_text())
        report=diagnostics(data)
        before,after=report['alternatives']
        self.assertTrue(report['trace'])
        for step in report['trace']:
            plan=before['a'].copy()
            self.assertEqual(plan.pop(step['out']),step['switch'])
            self.assertEqual(plan,step['release']['a'])
            plan[step['into']]=step['switch']
            before=step['trial']
            self.assertEqual(plan,before['a'])
        self.assertEqual(before,after)
        self.assertEqual(report['scan'][0]['c'],0)
        self.assertEqual(report['feasible']['identified'],len(data['flows']))
        for point in report['scan']+[report['feasible']]:
            for i,v in point['a'].items():
                self.assertIn(v,data['flows'][i]['path'])
                self.assertLessEqual(list(point['a'].values()).count(v),point['c'])
            for z in point['relations']:
                self.assertTrue(np.allclose(np.array(data['A'])[:,point['U']]@z,0))

    def test_identification_capacity(self):
        from analysis_view import diagnostics
        for name,expected in [('three',1),('same',1)]:
            data=scenario(name)
            data['c']=1
            report=diagnostics(data)
            self.assertTrue(report['exact'])
            self.assertEqual(report['identify_capacity'],expected)
            self.assertEqual(report['curve'][-1]['rmse'],None)
            r=infer(data['A'],data['y'],{i:data['truth'][i] for i in report['witness']})
            self.assertTrue(all(r['unique']))
    def test_fusion_inputs(self):
        from fusion_worker import validate
        p=dict(capacity=1,flows=12,strategy='spf',method='max',algorithm='LS')
        validate(p)
        for change in [dict(capacity=-1),dict(flows=True),dict(strategy='unknown'),dict(algorithm='x')]:
            with self.assertRaises(ValueError):validate(dict(p,**change))
        with app.test_client() as client:
            self.assertEqual(client.post('/api/fusion/run',json=p,headers={'Origin':'https://example.com'}).status_code,403)
    def test_capacity(self):
        d=solve()
        self.assertEqual((d['best'],d['certificate'],d['milp']),(2,4,2))
    def test_tomography(self):
        for alg in ['LS','NNLS']:
            for mode in ['one','two','none']:
                r=solve('three',manual=mode,alg=alg)['current']
                self.assertEqual(r['nullity'],int(mode=='none'))
                if mode!='none':self.assertAlmostEqual(r['rmse'],0)
                else:self.assertFalse(any(r['unique']))
    def test_partial(self):
        r=infer([[1,0,0],[0,1,1]],[20,30],{})
        self.assertEqual(r['unique'],[True,False,False])
        self.assertAlmostEqual(r['groups'][0]['total'],30)
    def test_random(self):
        for seed in range(20):
            d=scenario(['grid','ring','star','barbell'][seed%4],seed+2,seed)
            P=[f['path'] for f in d['flows']];m=len(d['nodes'])
            c,_=optimal(P,m)
            self.assertEqual(c,integer(P,m))
            for k in [0,c-1,c]:
                a=aware(P,k,d['A'])
                self.assertEqual(len(a),integer(P,m,k))
                self.assertTrue(all(v in P[i] for i,v in a.items()))
                self.assertTrue(all(list(a.values()).count(v)<=k for v in d['nodes']))
    def test_api(self):
        with app.test_client() as client:
            for name in ['six','three','same','star','grid','ring','barbell']:
                r=client.get('/api/p4/solve?method=rank&name='+name)
                self.assertEqual(r.status_code,200)
            self.assertEqual(client.get('/api/p4/solve?name=bad').status_code,400)
            self.assertEqual(client.get('/api/p4/live').json['measured'],50000)

    def test_greedy_trap(self):
        d=solve('trap',c=1)
        counts={x['method']:len(x['a']) for x in d['placements']}
        self.assertEqual((counts['greedy'],counts['max']),(2,3))
        self.assertEqual(d['best'],d['milp'])
        self.assertGreater(len(d['current']['frames'][-1]['path']),4)

    def test_percentages(self):
        m=evaluate(dict(U=[0,1,2],est=[1,8,25]),[0,10,20])
        self.assertEqual(m['ape'],[None,20,25])
        self.assertEqual(m['mape'],22.5)
        self.assertIsNone(evaluate(dict(U=[],est=[]),[1])['mape'])
        self.assertIsNone(evaluate(dict(U=[0],est=[1]),[0])['mape'])

    def test_new_estimators(self):
        import numpy as np
        A=np.eye(2)
        lasso=infer(A,[2,4],{},'Lasso',0.5)
        np.testing.assert_allclose(lasso['est'],[1,3])
        bayes=infer(np.vstack([A,A]),[2,4,2,4],{},'Bayesian')
        np.testing.assert_allclose(bayes['est'],[2,4],atol=.001)
        with self.assertRaises(ValueError):
            infer(A,[2,4],{0:2,1:4},'invalid')

    def test_comparison_api(self):
        from fusion_worker import validate
        with app.test_client() as client:
            for alg in ALGORITHMS:
                validate(dict(capacity=1,flows=12,strategy='spf',method='max',algorithm=alg))
                d=client.get('/api/p4/solve?name=same&c=0&alg='+alg).get_json()
                self.assertEqual(len(d['sensitivity']),8)
                self.assertEqual(len(d['comparison']),5)
                row=next(x for x in d['comparison'] if x['alg']==alg)
                self.assertAlmostEqual(row['rmse'],d['current']['rmse'])
                self.assertEqual(row['identified']+row['unidentifiable'],4)
                self.assertGreaterEqual(row['inference_ms'],0)
            self.assertEqual(client.get('/api/p4/solve?alg=bad').status_code,400)

    def test_batch_results(self):
        import csv
        from pathlib import Path
        with Path(__file__).with_name('results.csv').open(newline='') as f:
            rows=list(csv.DictReader(f))
        groups={}
        for row in rows:
            key=tuple(row[k] for k in ('topology','seed','route','method','alg','noise'))
            groups.setdefault(key,[]).append(int(row['c']))
            self.assertLessEqual(int(row['c']),int(row['best'])+1)
        self.assertEqual(len(groups),37*4*5*len(ALGORITHMS))
        for row in rows:
            key=tuple(row[k] for k in ('topology','seed','route','method','alg','noise'))
            self.assertEqual(groups[key],list(range(min(int(row['n']),int(row['best'])+1)+1)))
        self.assertEqual({x['alg'] for x in rows},set(ALGORITHMS))
        for x in rows:
            self.assertEqual(x['best'],x['milp'])
            self.assertEqual(int(x['identified'])+int(x['unidentifiable']),int(x['n']))
            self.assertAlmostEqual(float(x['total_ms']),float(x['placement_ms'])+float(x['inference_ms']))

    def test_dynamic_capacity(self):
        d=solve('star',24)
        self.assertEqual(d['current']['c'],d['best']-1)
        self.assertEqual(d['curve'][-1]['c'],d['best']+1)
        self.assertLessEqual(d['identify_capacity'],d['best'])
        self.assertAlmostEqual(d['saving'],1-d['identify_capacity']/d['best'])
        d=solve('grid',200,c=150,scan=(0,10,5))
        self.assertEqual(len(d['flows']),200)
        self.assertEqual(d['current']['c'],150)
        self.assertEqual([p['c'] for p in d['curve']],[0,5,10])
        with app.test_client() as client:
            for query in ('c=7','start=2&end=1&step=1','start=0&end=2&step=0'):
                self.assertEqual(client.get('/api/p4/solve?'+query).status_code,400)

    def test_real_limits(self):
        from fusion_worker import validate
        params=dict(strategy='spf',method='max',algorithm='LS',flows=50)
        for c in (0,50,'auto'):
            validate(dict(params,capacity=c))
        for changes in (dict(capacity=51),dict(capacity=True),dict(capacity=0,flows=51)):
            with self.assertRaises(ValueError):
                validate(dict(params,**changes))
