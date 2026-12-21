"""Read-only experiments on a generated scenario or immutable measurement record."""
from functools import lru_cache
from time import perf_counter
import json
import numpy as np
import networkx as nx
from scipy.optimize import linprog, lsq_linear
from flask import Blueprint, request
from model import scenario
from placement import assign, integer
from inference import infer, evaluate, ALGORITHMS
from research import aware, timed
from fusion import records

advanced=Blueprint('advanced',__name__)


@lru_cache(maxsize=12)
def intervals(matrix, residual, eps):
    A=np.array(matrix,float)
    b=np.array(residual)
    constraints=dict(A_eq=A,b_eq=b) if not eps else dict(
        A_ub=np.vstack((A,-A)),b_ub=np.r_[b+eps,-b+eps])
    rows=[]
    for obj in np.eye(A.shape[1]):
        low=linprog(obj,**constraints)
        if low.status==2:
            raise ValueError('非负约束不可行，请检查观测或增大容差')
        high=linprog(-obj,**constraints)
        if not low.success or high.status not in (0,3):
            raise ValueError('区间求解失败')
        rows.append((low.fun,-high.fun if high.success else None))
    return rows


def weighted(paths,caps,weights,previous=None):
    graph=nx.DiGraph()
    graph.add_nodes_from(['s','t'])
    for i,path in enumerate(paths):
        graph.add_edge('s',~i,capacity=1,weight=-round(float(weights[i])*10000))
        for v in path:
            cost=0
            if previous is not None and i in previous:
                # Relative to leaving this flow unmeasured.
                cost=-1 if previous[i]==v else (1 if previous[i] is None else 0)
            graph.add_edge(~i,v,capacity=1,weight=cost)
            graph.add_edge(v,'t',capacity=caps[v],weight=0)
    flow=nx.max_flow_min_cost(graph,'s','t')
    return {i:v for i,path in enumerate(paths) for v in path if flow[~i][v]}


def estimate(d,plan,alg='NNLS',y=None):
    return infer(d['A'],d['y'] if y is None else y,
                 {i:d['truth'][i] for i in plan},alg)


def metrics(d,plan,caps,alg):
    r=estimate(d,plan,alg)
    ref=np.array(d['truth'],float)
    error=np.linalg.norm(np.array(r['est'])-ref[r['U']])
    util=[list(plan.values()).count(v)/cap for v,cap in caps.items() if cap]
    return dict(count=len(plan),identified=(len(plan)+sum(r['unique']))/len(ref),
                volume=float(sum(ref[i] for i in plan)/ref.sum()) if ref.sum() else None,
                nrmse=float(error/np.linalg.norm(ref)) if np.linalg.norm(ref) else None,
                peak=max(util,default=0),plan=plan)


def budget(nodes,p,n):
    raw=p.get('resources')
    if raw is None:return dict.fromkeys(nodes,p['c'])
    if not isinstance(raw,list) or len(raw)!=len(nodes):raise ValueError('容量数量错误')
    caps={}
    for v,row in zip(nodes,raw):
        if len(row)!=3 or any(type(i)!=int or not 0<=i<=100000 for i in row):
            raise ValueError('容量、占用和预留应为非负整数')
        caps[v]=min(n,max(0,row[0]-row[1]-row[2]))
    return caps


def bounds(d,r,eps):
    u=r['U']
    if not u:return []
    matrix=tuple(tuple(row[i] for i in u) for row in d['A'])
    limits=intervals(matrix,tuple(r['b']),eps)
    return [dict(flow=i+1,est=r['est'][j],unique=r['unique'][j],lo=l,hi=h,
                 width=None if h is None else max(0,h-l)) for j,(i,(l,h)) in enumerate(zip(u,limits))]


def compare(d,paths,caps,alg,seed,weights):
    base=estimate(d,{})
    plans={m:assign(paths,caps,m,seed) for m in ('random','greedy','short','max')}
    plans['rank']=aware(paths,caps,d['A'])
    plans['estimated']=weighted(paths,caps,base['est'])
    plans['priority']=weighted(paths,caps,weights)
    plans['oracle']=weighted(paths,caps,d['truth'])
    check=None
    if len(paths)<=24 and sorted(caps)==list(range(1,len(caps)+1)):
        check=integer(paths,len(caps),caps)
    return dict(rows={k:metrics(d,v,caps,alg) for k,v in plans.items()},milp=check,caps=caps)


def recommend(d,paths,alg,targets):
    n=len(paths)
    for c in range(n+1):
        caps=dict.fromkeys(d['nodes'],c)
        plan=assign(paths,caps)
        if max((list(plan.values()).count(v) for v in caps),default=0)>targets[2]*c+1e-9:continue
        row=metrics(d,plan,caps,alg)
        if row['identified']>=targets[0] and row['nrmse'] is not None and row['nrmse']<=targets[1]:
            return dict(c=c,**row)
    return dict(c=None)


def robustness(d,plan,seed,mode,repeats,lam):
    a=np.array(d['A'])
    y=np.array(d['y'],float)
    ref=np.array(d['truth'],float)
    previous=np.array(estimate(d,plan)['est'])
    rows=[]
    for scale in (0,.01,.03,.05,.1):
        scores={name:[] for name in (*ALGORITHMS,'History')}
        timings={name:[] for name in scores}
        for k in range(repeats):
            rng=np.random.default_rng([seed%2**32,k])
            obs=y.copy()
            truth=ref.copy()
            if mode=='burst':
                truth[k%len(ref)]*=1+scale*20
                obs+=a@(truth-ref)
            elif mode=='bias':obs*=1+scale
            elif mode=='outlier':obs[rng.integers(len(y))]+=scale*10*max(y)
            elif mode=='skew':obs*=1+np.linspace(-scale,scale,len(y))
            elif mode=='gaussian':obs*=1+rng.normal(size=len(y))*scale
            keep=rng.random(len(y))>=scale if mode=='loss' else np.ones(len(y),bool)
            if not keep.any():keep[0]=True
            for name in scores:
                start=perf_counter()
                r=infer(a[keep],obs[keep],{i:truth[i] for i in plan},'LS' if name=='History' else name)
                if name=='History' and len(previous):
                    B=a[keep][:,r['U']]
                    r['est']=lsq_linear(np.vstack((B,np.sqrt(lam)*np.eye(len(previous)))),
                                         np.r_[r['b'],np.sqrt(lam)*previous],bounds=(0,np.inf)).x
                timings[name].append(1000*(perf_counter()-start))
                scores[name].append(evaluate(r,truth)['rmse'])
        for name,values in scores.items():
            rows.append([scale,name,float(np.mean(values)),float(np.std(values)),max(values),float(np.mean(timings[name]))])
    return rows

def dynamic(paths,caps):
    n=len(paths)
    ids=list(range(n))
    events=[('初始',ids[:max(1,n//2)]),('到达',ids),('结束',ids[n//4:]),
            ('缩容',ids[n//4:]),('恢复',ids)]
    rows=[]
    for strategy in ('full','incremental','stable'):
        old={}
        for tick,(label,active) in enumerate(events):
            cap={v:max(0,x-int(tick==3)) for v,x in caps.items()}
            sub=[paths[i] for i in active]
            def update():
                if strategy=='stable':
                    prev={j:old[i] for j,i in enumerate(active) if i in old}
                    return weighted(sub,cap,[0]*len(sub),prev)
                if strategy=='full':return assign(sub,cap)
                # Preserve feasible assignments, then fill remaining slots.
                free=cap.copy()
                fixed={}
                for j,i in enumerate(active):
                    v=old.get(i)
                    if v and free[v]:
                        fixed[j]=v
                        free[v]-=1
                missing=[j for j in range(len(sub)) if j not in fixed]
                extra=assign([sub[j] for j in missing],free) if missing else {}
                return {**fixed,**{missing[j]:v for j,v in extra.items()}}
            plan,ms=timed(update)
            new={i:plan.get(j) for j,i in enumerate(active)}
            removed=sum(v is not None and new.get(i)!=v for i,v in old.items())
            added=sum(v is not None and old.get(i)!=v for i,v in new.items())
            moved=sum(old[i]!=new[i] for i in old.keys()&new.keys())
            rows.append([tick*10,label,strategy,len(active),len(plan),removed,added,moved,added+removed,ms])
            old=new
    return rows


def congestion(data,paths,plan,result):
    amounts=dict(zip(result['U'],result['est']))
    amounts.update({i:(data['known'][str(i)] if 'known' in data else data['truth'][i]) for i in plan})
    j=int(np.argmax(data['y']))
    a,b=data['edges'][j]
    candidates=sorted((i for i in amounts if data['A'][j][i]),key=amounts.get,reverse=True)
    g=nx.Graph(data['links'])
    g.remove_edge(a,b)
    rows=[]
    for i in candidates[:10]:
        path=paths[i]
        alt=nx.shortest_path(g,path[0],path[-1]) if nx.has_path(g,path[0],path[-1]) else []
        rows.append([i+1,amounts[i],i in plan,path,alt])
    return dict(edge=[a,b],load=data['y'][j],rows=rows)


@advanced.post('/api/p4/advanced')
def analyze():
    try:
        p=request.get_json()
        if not isinstance(p,dict):raise ValueError('参数错误')
        if p.get('record'):
            d=json.loads(records()[p['record']].read_text())
        else:
            d=scenario(p['name'],max(1,min(200,int(p['n']))),int(p['seed']),p['route'])
        paths=[f['path'] for f in d['flows']]
        n=len(paths)
        c=p['c']
        if type(c)!=int or not 0<=c<=n:raise ValueError('容量超限')
        caps=budget(d['nodes'],p,n)
        alg=p['alg']
        seed=int(p.get('seed',42))
        action=p['action']
        if alg not in ALGORITHMS:raise ValueError('未知算法')
        if action=='compare':
            weights=p['weights']
            if len(weights)!=n or any(not 0<=x<=1e6 for x in weights):raise ValueError('请为每条流设置 0～1000000 的权重')
            return compare(d,paths,caps,alg,seed,weights)
        if action=='recommend':
            targets=p['targets']
            if len(targets)!=3 or any(not 0<=x<=1 for x in targets):raise ValueError('目标应在 0～100%')
            return recommend(d,paths,alg,targets)
        if action=='dynamic':return dict(rows=dynamic(paths,caps))
        plan=assign(paths,caps)
        if action=='noise':
            if not 1<=p['repeats']<=10 or not 0<=p['lam']<=100:raise ValueError('检查重复次数和正则化参数')
            if n==len(plan):raise ValueError('请降低容量，当前已全部直接测量')
            return dict(rows=robustness(d,plan,seed,p['mode'],p['repeats'],p['lam']))
        if p.get('record') and action in ('bounds','route'):
            plan={int(i):v for i,v in d['a'].items()}
            # Preserve observed counts, including actual measurement discrepancies.
            r=infer(d['A'],d['y'],{int(k):v for k,v in d['known'].items()},alg)
        else:
            if action=='bounds':
                method=p.get('method','max')
                plan=aware(paths,caps,d['A']) if method=='rank' else assign(paths,caps,method,seed)
                if p['name']=='three' and c and p.get('manual','auto')!='auto':
                    plan={'none':{},'one':{0:1},'two':{0:1,2:3}}[p['manual']]
            r=estimate(d,plan,alg)
        if action=='route':return congestion(d,paths,plan,r)
        if action=='bounds':
            if not 0<=p['eps']<=1e12:raise ValueError('容差应为非负数')
            rows=bounds(d,r,p['eps'])
            widths=[0]*n
            for row in rows:
                widths[row['flow']-1]=row['width'] if row['width'] is not None else 1e15
            next_plan=weighted(paths,caps,widths) if max(widths)>1e-8 else plan
            return dict(rows=rows,next_plan=next_plan,changed=next_plan!=plan)
        raise ValueError('未知分析')
    except (KeyError,TypeError,ValueError,IndexError,OverflowError) as exc:
        return dict(error=str(exc)),400
