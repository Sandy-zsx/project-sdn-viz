"""Isolated OF1.3 lab. Run with system Python as root, never clean other networks."""
import subprocess as sp,json,time,re,sys
from mininet.net import Mininet
from mininet.node import OVSSwitch
from pathlib import Path
def run(*args):
    return sp.check_output(args,text=True)
def of(cmd,s,*args):
    return run('ovs-ofctl','-O','OpenFlow13',cmd,s.name,*args)
def count(s):
    return int(re.search(r'tx pkts=\d+, bytes=(\d+)',of('dump-ports',s,'2')).group(1))
def experiment():
    names=['p4s1','p4s2','p4s3']
    if set(names)&set(run('ovs-vsctl','list-br').split()):raise RuntimeError('lab already running')
    net=Mininet(controller=None,build=False,autoSetMacs=False,ipBase='10.44.0.0/24')
    try:
        sw=[net.addSwitch(name,cls=OVSSwitch,dpid='%016x'%(900+i),protocols='OpenFlow13',inband=False) for i,name in enumerate(names)]
        h=[net.addHost('p4h'+str(i),ip='10.44.0.%d/24'%i,mac='02:44:00:00:00:0%d'%i) for i in (1,2,3)]
        for host,s in zip(h,sw): net.addLink(host,s,port2=1)
        net.addLink(sw[0],sw[1],port1=2,port2=3)
        net.addLink(sw[1],sw[2],port1=2,port2=3)
        net.build();net.start()
        for host in h:
            host.cmd('sysctl -qw net.ipv6.conf.all.disable_ipv6=1')
            for dst in h:
                if dst!=host:host.setARP(dst.IP(),dst.MAC())
        for i,s in enumerate(sw):
            of('add-flow',s,'table=0,priority=0,actions=goto_table:1')
            for j in range(i,3):
                of('add-flow',s,'table=1,priority=50,udp,nw_dst='+h[j].IP()+',actions=output:'+str(1 if i==j else 2))
        cookie='0x50440001'
        of('add-flow',sw[0],'cookie='+cookie+',table=0,priority=200,udp,nw_src=10.44.0.1,nw_dst=10.44.0.2,tp_src=30000,tp_dst=5001,actions=goto_table:1')
        time.sleep(2)
        before=[count(s) for s in sw[:2]]
        receivers=[];senders=[]
        for i,(a,b,n) in enumerate([(0,1,50),(0,2,50),(1,2,40)]):
            receivers.append(h[b].popen(['python3','-c',f'import socket;s=socket.socket(2,2);s.settimeout(5);s.bind(("",{5001+i}));print(sum(len(s.recv(2000))+42 for _ in range({n})))'],stdout=sp.PIPE))
        time.sleep(.5)
        for i,(a,b,n) in enumerate([(0,1,50),(0,2,50),(1,2,40)]):
            senders.append(h[a].popen(['python3','-c',f'import socket,time;s=socket.socket(2,2);s.bind(("",{30000+i}));[(s.sendto(bytes(958),("{h[b].IP()}",{5001+i})),time.sleep(.01)) for _ in range({n})]']))
        truth=[int(p.communicate(timeout=8)[0]) for p in receivers]
        for p in senders:assert p.wait()==0
        time.sleep(2)
        y=[count(s)-x for s,x in zip(sw,before)]
        rules=of('dump-flows',sw[0],'cookie='+cookie+'/-1')
        measured=int(re.search(r'n_bytes=(\d+)',rules).group(1))
        of('del-flows',sw[0],'cookie='+cookie+'/-1')
        assert 'n_bytes=' not in of('dump-flows',sw[0],'cookie='+cookie+'/-1')
        result=dict(y=y,truth=truth,measured=measured,time=time.time(),source='Mininet / OVS OpenFlow 1.3 / UDP',cookie=cookie)
        print(result,flush=True)
        Path(__file__).with_name('live.json').write_text(json.dumps(result))
    finally:net.stop()
if __name__=='__main__':experiment()
