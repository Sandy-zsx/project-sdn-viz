import networkx as nx
import random, math
import numpy as np
from scipy.optimize import milp,LinearConstraint,Bounds
from collections import Counter

def assign(P,C,method='max',seed=42,trace=None):
    cap=lambda v:C[v] if isinstance(C,dict) else C
    if method in ('random','greedy','short'):
        rng=random.Random(seed);load=Counter();out={}
        order=sorted(range(len(P)),key=lambda i:len(P[i])) if method=='short' else range(len(P))
        for i in order:
            opts=[v for v in P[i] if load[v]<cap(v)]
            if opts:
                v=rng.choice(opts) if method=='random' else min(opts,key=lambda v:load[v])
                out[i]=v;load[v]+=1
        return out
    G=nx.DiGraph()
    for i,p in enumerate(P):
        G.add_edge('s',~i,capacity=1)
        for v in p:
            G.add_edge(~i,v,capacity=1);G.add_edge(v,'t',capacity=cap(v))
    if trace is not None:
        # Successive shortest augmenting paths, including reverse arcs.
        from collections import deque
        R=nx.algorithms.flow.build_residual_network(G,'capacity')
        for u,v in R.edges:R[u][v]['flow']=0
        while True:
            prev={'s':None};queue=deque(['s'])
            while queue and 't' not in prev:
                u=queue.popleft()
                for v,e in R[u].items():
                    if v not in prev and e['capacity']>e['flow']:
                        prev[v]=u;queue.append(v)
            if 't' not in prev:break
            v='t';path=[v]
            while v!='s':
                u=prev[v];R[u][v]['flow']+=1;R[v][u]['flow']-=1
                path.append(u);v=u
            trace.append(dict(path=path[::-1],a={i:v for i,p in enumerate(P) for v in p if R[~i][v]['flow']}))
        return trace[-1]['a'] if trace else {}
    _,f=nx.maximum_flow(G,'s','t',flow_func=nx.algorithms.flow.dinitz)
    return {i:v for i,p in enumerate(P) for v in p if f[~i][v]}

def optimal(P,m):
    lo=math.ceil(len(P)/m);hi=len(P);steps=[]
    while lo<=hi:
        c=(lo+hi)//2; a=assign(P,c)
        steps.append([c,len(a)])
        if len(a)==len(P):hi=c-1
        else:lo=c+1
    return lo,steps

def integer(P,m,C=None):
    edges=[(i,v) for i,p in enumerate(P) for v in p]
    n=len(P);k=len(edges)
    mat=np.zeros((n+m,k+1))
    for j,(i,v) in enumerate(edges):mat[i,j]=mat[n+v-1,j]=1
    limits=np.zeros(m)
    if isinstance(C,dict):
        limits=[C[i+1] for i in range(m)]
    else:
        mat[n:,-1]=-1
    obj=[0]*k+[1] if C is None else [-1]*k+[0]
    res=milp(obj,integrality=1,bounds=Bounds(0,[1]*k+[n if C is None else (0 if isinstance(C,dict) else C)]),
        constraints=LinearConstraint(mat,[int(C is None)]*n+[-np.inf]*m,[1]*n+list(limits)))
    if not res.success:raise ValueError(res.message)
    return round(abs(res.fun))
