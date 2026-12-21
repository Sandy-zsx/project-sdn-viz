import numpy as np
from placement import assign, optimal, integer
from inference import infer,evaluate,ALGORITHMS
from model import scenario
from time import perf_counter
import csv,json,hashlib
from pathlib import Path

def aware(P,c,A,trace=None):
    base=assign(P,c)
    if len(base) in (0,len(P)):return base
    def score(a):
        U=[i for i in range(len(P)) if i not in a]
        B=np.asarray(A)[:,U]
        r=infer(A,[0]*len(A),dict.fromkeys(a,0),'LS')
        return (r['rank'],sum(r['unique']),-np.linalg.cond(B))
    best=score(base)
    # Bound the number of SVD evaluations in interactive large scenarios.
    budget=48 if len(P)>40 else None
    for _ in range(3):
        changed=False
        for i,v in list(base.items()):
            for j,p in enumerate(P):
                if j in base or v not in p:continue
                trial=base.copy();del trial[i];trial[j]=v
                if budget is not None:
                    if not budget:return base
                    budget-=1
                s=score(trial)
                if s>best:
                    if trace is not None:
                        trace.append((i,j,v,trial.copy()))
                    best=s;base=trial;changed=True;break
        if not changed:break
    return base

def timed(fn,*args):
    start=perf_counter()
    value=fn(*args)
    return value,(perf_counter()-start)*1000


def benchmark(data,y,known,alg,alpha=0.01):
    result,elapsed=timed(infer,data['A'],y,known,alg,alpha)
    metrics=evaluate(result,data['truth'])
    unique=sum(result['unique'])
    n=len(data['flows'])
    return dict(alg=alg,alpha=alpha if alg in ('Ridge','Lasso') else None,
                inference_ms=elapsed,unique_count=unique,unidentifiable=n-len(known)-unique,
                identified=len(known)+unique,identified_rate=(len(known)+unique)/n,
                **{k:metrics[k] for k in ('mae','rmse','mape','nre')})


def experiments():
    target=Path(__file__).with_name('results.csv')
    temp=target.with_suffix('.csv.tmp')
    writer=None
    with temp.open('w',newline='') as f:
        for name in ['grid','barbell','star','ring','trap']:
            for route in (['spf'] if name=='trap' else ['spf','mst','weighted']):
                for seed in ([42] if name=='trap' else [42,43,44]):
                    d=scenario(name,24,seed,route)
                    paths=[z['path'] for z in d['flows']]
                    m=len(d['nodes'])
                    (best,_),optimal_ms=timed(optimal,paths,m)
                    milp,milp_ms=timed(integer,paths,m)
                    if best!=milp:
                        raise ValueError((name,route,seed,best,milp))
                    digest=hashlib.sha256(json.dumps(d).encode()).hexdigest()
                    for method in ['greedy','random','max','rank']:
                        for c in range(min(len(paths),best+1)+1):
                            if method=='rank':
                                a,ms=timed(aware,paths,c,d['A'])
                            else:
                                a,ms=timed(assign,paths,c,method,seed)
                            known={i:d['truth'][i] for i in a}
                            for noise in [0,.01,.03,.05,.1]:
                                y=np.array(d['y'])*(1+np.random.default_rng(seed).normal(size=len(d['y']))*noise)
                                for alg in ALGORITHMS:
                                    stats=benchmark(d,y,known,alg)
                                    row=dict(topology=name,seed=seed,route=route,n=len(paths),c=c,relative_capacity=c/best,
                                             method=method,noise=noise,measured=len(a),coverage=len(a)/len(paths),
                                             best=best,milp=milp,optimal_ms=optimal_ms,milp_ms=milp_ms,
                                             placement_ms=ms,ms=ms,total_ms=ms+stats['inference_ms'],
                                             hash=digest,**stats)
                                    if writer is None:
                                        writer=csv.DictWriter(f,fieldnames=list(row))
                                        writer.writeheader()
                                    writer.writerow(row)
    temp.replace(target)


if __name__=='__main__':
    experiments()
