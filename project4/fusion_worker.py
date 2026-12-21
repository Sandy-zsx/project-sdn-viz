"""Local Unix socket, accessible only to the web service account and root."""
import json
import os
import socketserver
from inference import ALGORITHMS
from pathlib import Path

SOCKET='/run/viz-fusion.sock'

def validate(p):
    if not isinstance(p,dict) or set(p)!={'capacity','flows','strategy','method','algorithm'}:
        raise ValueError('实验参数不完整')
    n,c=p['flows'],p['capacity']
    if type(n) is not int or not 1<=n<=50:
        raise ValueError('流数应为 1～50')
    if c!='auto' and (type(c) is not int or not 0<=c<=n):
        raise ValueError('容量应为 0～流数')
    for key,allowed in [('strategy',('spf','mst','custom')),('method',('max','rank')),('algorithm',ALGORITHMS)]:
        if p[key] not in allowed:raise ValueError('未知算法')

class Run(socketserver.StreamRequestHandler):
    def handle(self):
        try:
            self.connection.settimeout(5)
            p=json.loads(self.rfile.readline(1024))
            validate(p)
            result=sample(p['capacity'],p['strategy'],p['flows'],p['method'],fusion=True,alg=p['algorithm'])
            reply={'ok':True,'result':result}
        except Exception as exc:
            reply={'ok':False,'error':str(exc)[:500]}
        self.wfile.write(json.dumps(reply).encode())

if __name__=='__main__':
    import pwd
    from shared import sample
    Path(SOCKET).unlink(missing_ok=True)
    os.umask(0o177)
    with socketserver.UnixStreamServer(SOCKET,Run) as server:
        os.chown(SOCKET,pwd.getpwnam('nobody').pw_uid,-1)
        server.serve_forever()
