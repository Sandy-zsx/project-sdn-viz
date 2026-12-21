from flask import Flask,request,jsonify
from model import scenario
from placement import assign,optimal,integer
from inference import infer,evaluate
import math,os
from pathlib import Path
import json
from research import aware,timed,benchmark,ALGORITHMS
from analysis_view import identify_limit
from threadpoolctl import threadpool_limits

# Small routing matrices are faster without per-request BLAS thread fan-out.
_blas_limit=threadpool_limits(limits=1,user_api='blas')
ROOT=Path(__file__).parent

app=Flask(__name__,static_folder='web',static_url_path='/web')
from fusion import lab
app.register_blueprint(lab)
from advanced import advanced
app.register_blueprint(advanced)

@app.get('/fusion')
def fusion():return app.send_static_file('fusion.html')

@app.get('/')
def index():return app.send_static_file('index.html')

@app.get('/api/p4/health')
def health():return {'ok':True}

def solve(name='six',n=12,seed=42,route='spf',method='max',alg='NNLS',c=None,manual='auto',scan=None):
    d=scenario(name,n,seed,route)
    P=[f['path'] for f in d['flows']];m=len(d['nodes']);N=len(P)
    (best,steps),optimal_ms=timed(optimal,P,m)
    milp,milp_ms=timed(integer,P,m) if N<=16 else (None,None)
    upper,exact,witness,_=identify_limit(d,P,best)
    if c is None:
        c=1 if name in ('three','six','same','trap') else best-1
    if not 0<=c<=N:raise ValueError('capacity')
    start,end,step=scan or (0,min(N,best+1),1)
    if not 0<=start<=end<=N or not 1<=step<=N:raise ValueError('scan')
    def point(k,override=False):
        frames=[] if override and method=='max' and not (override and name=='three' and manual!='auto') else None
        a=aware(P,k,d['A']) if method=='rank' else assign(P,k,method,seed,frames)
        if override and name=='three' and manual!='auto':
            a={'none':{},'one':{0:1},'two':{0:1,2:3}}[manual] if k else {}
        r=infer(d['A'],d['y'],{i:d['truth'][i] for i in a},alg)
        return dict(c=k,a=a,frames=frames if override else None,coverage=len(a)/N,identified=(len(a)+sum(r['unique']))/N,**r,**evaluate(r,d['truth']))
    curve=[]
    for k in range(start,end+1,step):
        pt=point(k)
        curve.append({key:pt[key] for key in ('c','coverage','identified','rmse','mae','mape')})
    current=point(c,True)
    known={i:d['truth'][i] for i in current['a']}
    comparison=[benchmark(d,d['y'],known,a) for a in ALGORITHMS]
    sensitivity=[benchmark(d,d['y'],known,a,x) for a in ('Ridge','Lasso')
                 for x in (.001,.1,1)] + [row for row in comparison if row['alpha']]
    placements=[]
    for strategy in ('random','greedy','max','rank'):
        if strategy=='rank':
            plan,ms=timed(aware,P,c,d['A'])
        else:
            plan,ms=timed(assign,P,c,strategy,seed)
        placements.append(dict(method=strategy,a=plan,coverage=len(plan)/N,placement_ms=ms))
    return dict(**d,comparison=comparison,sensitivity=sensitivity,placements=placements,
      optimal_ms=optimal_ms,milp_ms=milp_ms,config=dict(name=name,n=n,seed=seed,route=route,method=method,alg=alg,c=c,manual=manual),lower=math.ceil(N/m),best=best,steps=steps,certificate=len(assign(P,best-1)),
      optimum=assign(P,best),current=current,curve=curve,
      identify_capacity=upper,exact=exact,witness=witness,saving=1-upper/best,
      milp=milp)

@app.get('/api/p4/solve')
def api():
    q=request.args
    try:
        return jsonify(solve(q.get('name','six'),max(1,min(200,int(q.get('n',24)))),int(q.get('seed',42)),
         q.get('route','spf'),q.get('method','max'),q.get('alg','NNLS'),int(q['c']) if 'c' in q else None,q.get('manual','auto'),
         tuple(int(q[k]) for k in ('start','end','step')) if 'start' in q else None))
    except (KeyError,ValueError,OverflowError):return {'error':'invalid parameters'},400

@app.get('/api/p4/live')
def live():
    d=json.loads((ROOT/'live.json').read_text())
    r=infer(scenario('three')['A'],d['y'],{0:d['measured']})
    return dict(**d,**r,**evaluate(r,d['truth']))

@app.get('/api/p4/results')
def results():
    from flask import send_file
    filename='performance.csv' if request.args.get('mode')=='performance' else 'results.csv'
    return send_file(ROOT/filename,as_attachment=True)

@app.get('/api/p4/shared')
def shared():
    files={p.stem:p for p in ROOT.glob('shared-*.json')}
    selected=request.args.get('run')
    if selected is None:return {'runs':sorted(files)}
    if selected not in files:return {'error':'unknown run'},404
    return jsonify(json.loads(files[selected].read_text()))

if __name__=='__main__':app.run(host='127.0.0.1',port=8100)
