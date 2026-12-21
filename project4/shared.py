"""Run from WSL as root on an idle P3 topology. No global Mininet cleanup."""
import argparse,subprocess as sp,time,re,json,requests,os,fcntl
from pathlib import Path
from placement import assign,optimal
from inference import infer,evaluate
from model import build
from research import aware

ROOT=Path(__file__).resolve().parent
def api(path,body=None,verb=None):
    r=requests.request(verb or ('POST' if body else 'GET'),'http://127.0.0.1:8080/api/'+path,json=body,timeout=8)
    if not r.ok:raise RuntimeError(r.text[:240])
    return r.json()
def of(cmd,v,*args):
    return sp.check_output(['ovs-ofctl','-O','OpenFlow13',cmd,'s'+str(v),*args],text=True,timeout=4)
def ports():
    return {(a,b):str(p) for e in api('topology')['links'] if e['type']=='switch' for a,b,p in [(e['src_dpid'],e['dst_dpid'],e['src_port']),(e['dst_dpid'],e['src_dpid'],e['dst_port'])]}
def host(i,code):
    pid=sp.check_output(['pgrep','-f',f'^bash .* mininet:h{i}$'],text=True).strip()
    if not pid.isdigit():raise ValueError('ambiguous host namespace')
    return sp.Popen(['nsenter','-t',pid,'-n','/usr/bin/python3','-c',code],stdout=sp.PIPE)
def sample(c,strategy,n,method,*,fusion=False,alg='NNLS'):
    lock=open('/run/p4-sample.lock','a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    health=requests.get('http://127.0.0.1:8000/api/health',timeout=5).json()
    if health['engine']['running'] or health['p3']['active_flows'] or not health['topology_ready']:raise RuntimeError('P3 busy or unavailable')
    layout=requests.get('http://127.0.0.1:8000/api/spec',timeout=5).json()['spec']
    port=ports();rules=[];ids=[];procs=[];paths=[];tuples=[]
    initial_topology=api('topology')
    capacities={f"{a}-{b}":edge.get('capacity_mbps') for edge in initial_topology['links'] if edge['type']=='switch' for a,b in [(edge['src_dpid'],edge['dst_dpid']),(edge['dst_dpid'],edge['src_dpid'])]}
    pairs=[(1,4),(1,3),(2,4),(2,3),(1,2),(3,4)]
    if fusion:
        discovered=api('topology')['hosts']
        locations={int(h['id'][1:]):h['dpid'] for h in discovered if h['id'] in ('h1','h2','h3','h4') and h.get('ip')=='10.0.0.'+h['id'][1:]}
        pairs=[(a,b) for a,b in pairs if locations.get(a) and locations.get(b) and locations[a]!=locations[b]]
        if not pairs:raise ValueError('至少需要两台已发现的标准地址主机 h1～h4，且接在不同交换机上。请先应用拓扑并执行 pingall。')
    try:
        for i in range(n):
            a,b=pairs[i%len(pairs)]
            flow='p4test'+str(i);dst=5700+i
            res=api('route',dict(src='h'+str(a),dst='h'+str(b),flow_id=flow,udp_dst=dst,rate_mbps=.2,duration_s=55,strategy=strategy))
            ids.append(flow)
            paths.append([int(str(x).lstrip('s')) for x in res['switch_path']])
            tuples.append([f'10.0.0.{a}',f'10.0.0.{b}',34000+i,dst,'UDP'])
        nodes=sorted(set(v for e in port for v in e))
        d=build(nodes,[e for e in port if e[0]<e[1]],paths,[0]*n)
        for f,t in zip(d['flows'],tuples):f['tuple']=t
        best=optimal(paths,len(nodes))[0]
        if c=='auto':c=best-1
        alloc=aware(paths,c,d['A']) if method=='rank' else assign(paths,c)
        for i,v in alloc.items():
            src,dst,x,y,_=tuples[i];cookie=hex(0x50440000+i)
            if 'goto_table:1' not in of('dump-flows',v,'table=0'):raise RuntimeError('P4 pipeline unavailable')
            rules.append((i,v,cookie))
            of('add-flow',v,f'cookie={cookie},table=0,hard_timeout=60,priority=350,udp,nw_src={src},nw_dst={dst},tp_src={x},tp_dst={y},actions=goto_table:1')
        def snapshot():
            started=time.monotonic()
            values=[int(re.search(r'tx pkts=\d+, bytes=(\d+)',of('dump-ports',u,port[u,v])).group(1)) for u,v in d['edges']]
            ended=time.monotonic()
            return dict(t=(started+ended)/2,skew=ended-started,counts=values)
        def read():
            return {i:int(re.search(r'n_bytes=(\d+)',of('dump-flows',v,'cookie='+cookie+'/-1')).group(1)) for i,v,cookie in rules}
        read()
        for i,t in enumerate(tuples):
            a,b=pairs[i%len(pairs)];num=30+i
            procs.append(host(b,f'import socket;s=socket.socket(2,2);s.settimeout(8);s.bind(("",{t[3]}));print(sum(len(s.recv(2000))+42 for _ in range({num})))'))
        time.sleep(.6)
        idle=snapshot()
        time.sleep(.4)
        series=[snapshot()]
        measured_start=read()
        if port!=ports():raise RuntimeError('安装规则期间拓扑变化，请重新测量')
        send_start=time.monotonic()
        for i,t in enumerate(tuples):
            a,b=pairs[i%len(pairs)]
            procs.append(host(a,f'import socket,time;s=socket.socket(2,2);s.bind(("",{t[2]}));[(s.sendto(bytes(958),("{t[1]}",{t[3]})),time.sleep(.04)) for _ in range({30+i})]'))
        while any(p.poll() is None for p in procs[n:]):
            series.append(snapshot())
            time.sleep(.2)
        send_end=time.monotonic()
        for p in procs:
            if p.wait(timeout=12):raise RuntimeError('UDP failed or lost packets')
        time.sleep(2)
        series.append(snapshot())
        d['y']=[v-u for u,v in zip(series[0]['counts'],series[-1]['counts'])]
        known={i:v-measured_start[i] for i,v in read().items()}
        if port!=ports() or min(d['y'])<0 or any(x<=0 for x in known.values()):raise RuntimeError('invalid snapshot')
        r=infer(d['A'],d['y'],known,alg)
        d['truth']=[int(p.stdout.read()) for p in procs[:n]]
        result=dict(**d,**r,**evaluate(r,d['truth']),known=known,a=alloc,c=c,best=best,strategy=strategy,method=method,time=time.time(),
                    samples=series,idle_sample=idle,send_interval=[send_start-series[0]['t'],send_end-series[0]['t']],
                    window_seconds=series[-1]['t']-series[0]['t'],capacities=capacities)
    finally:
        for p in procs:
            if p.poll() is None:p.kill();p.wait()
        for i,v,cookie in rules:
            of('del-flows',v,'cookie='+cookie+'/-1')
        for flow in ids:api('route/'+flow,verb='DELETE')
    print(strategy,n,len(alloc),result['best'],result['rmse'],result['known'])
    if fusion:
        if requests.get('http://127.0.0.1:8000/api/spec',timeout=5).json()['spec']!=layout:
            raise RuntimeError('测量期间网络发生变化，已丢弃结果')
        result.update(topology=layout['name'],layout=layout,algorithm=alg)
        return result
    path=ROOT/f'shared-{strategy}-{method}-{c}.json'
    path.write_text(json.dumps(result))
    (ROOT/'shared.tmp').write_text(json.dumps(result))
    (ROOT/'shared.tmp').replace(ROOT/'shared.json')
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--capacity',type=int,choices=range(0,51),default=1)
    p.add_argument('--strategy',choices=['spf','mst','custom'],default='spf')
    p.add_argument('--method',choices=['max','rank'],default='max')
    p.add_argument('--flows',type=int,choices=range(1,51),default=18)
    a=p.parse_args()
    if a.capacity>a.flows:p.error('capacity exceeds flow count')
    sample(a.capacity,a.strategy,a.flows,a.method)
