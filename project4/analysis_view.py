"""Capacity and identifiability diagnostics on one immutable experiment."""
from itertools import combinations
import numpy as np
from scipy.linalg import null_space
from placement import assign, optimal
from inference import infer,evaluate
from research import aware

def point(data, paths, c, allocation, method):
    # This is a counterfactual replay. Reference bytes emulate selected meters.
    known={i:data['truth'][i] for i in allocation}
    r=infer(data['A'],data['y'],known,method)
    Z=null_space(np.asarray(data['A'],float)[:,r['U']]) if r['U'] else np.empty((0,0))
    return dict(a=allocation,U=r['U'],rank=r['rank'],est=r['est'],relations=Z.T.tolist(),c=c,measured=len(known),identified=len(known)+sum(r['unique']),
                selected=sorted(known),unique=[i for i,b in zip(r['U'],r['unique']) if b],
                rmse=evaluate(r,data['truth'])['rmse'] if r['U'] else None)

def identify_limit(data,paths,best,curve=None):
    n=len(paths)
    A=np.array(data['A'])
    rank=int(np.linalg.matrix_rank(A))
    lower=(n-rank+len(data['nodes'])-1)//len(data['nodes'])
    if curve is None:
        for upper in range(lower,best+1):
            plan=assign(paths,upper)
            unknown=[i for i in range(n) if i not in plan]
            if not unknown or np.linalg.matrix_rank(A[:,unknown])==len(unknown):
                witness=list(plan)
                break
    else:
        upper=next(p['c'] for p in curve if p['identified']==n)
        witness=curve[upper]['selected']
    exact=n<=12 or upper==lower
    if n<=12:
        # Every independent unknown set extends to a column basis. Extra
        # measurements can be dropped without increasing capacity.
        for unknown in combinations(range(n),rank):
            if rank and np.linalg.matrix_rank(A[:,unknown])<rank:continue
            direct=sorted(set(range(n))-set(unknown))
            cap=optimal([paths[i] for i in direct],len(data['nodes']))[0] if direct else 0
            if cap<upper:upper,witness=cap,direct
            if upper==0:break
    return upper,exact,witness,rank


def diagnostics(data):
    paths=[f['path'] for f in data['flows']]
    n=len(paths)
    best,steps=optimal(paths,len(data['nodes']))
    algorithm=data.get('algorithm','NNLS')
    curve=[point(data,paths,c,assign(paths,c),algorithm) for c in range(min(n,best+1)+1)]
    c=data['c']
    swaps=[]
    alternatives=[point(data,paths,c,a,algorithm) for a in (assign(paths,c),aware(paths,c,data['A'],swaps))]
    upper,exact,witness,rank=identify_limit(data,paths,best,curve)
    def replay(cap,plan):
        return point(data,paths,cap,plan,algorithm)
    trace=[]
    previous=alternatives[0]['a']
    for i,j,v,trial in swaps:
        released=previous.copy()
        del released[i]
        trace.append(dict(out=i,into=j,switch=v,release=replay(c,released),trial=replay(c,trial)))
        previous=trial
    plan={witness[k]:v for k,v in assign([paths[i] for i in witness],upper).items()} if witness else {}
    feasible=replay(upper,plan)
    # Keep the plain maximum-flow curve for comparison. Reuse the verified
    # witness whenever increasing capacity changes the maximum-flow tie break.
    scan=[replay(p['c'],plan) if p['c']>=upper and p['identified']<n else p for p in curve]
    return dict(trace=trace,scan=scan,feasible=feasible,rank=rank,curve=curve,alternatives=alternatives,saving=1-upper/best,identify_capacity=upper,witness=witness,exact=exact,
                best=best,lower=(n+len(data['nodes'])-1)//len(data['nodes']),certificate=len(assign(paths,best-1)),steps=steps)
