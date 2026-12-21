import json
import time
import uuid
from analysis_view import diagnostics
import socket
import threading
import requests
from flask import Blueprint,request
from pathlib import Path

lab=Blueprint('fusion',__name__)
gate=threading.Lock()
archive=Path(__file__).parent/'runs'

def records():
    return {p.stem:p for p in [*Path(__file__).parent.glob('shared-*.json'),*archive.glob('run-*.json')]}

@lab.get('/api/fusion/history')
def history():
    files=records()
    labels={}
    for k,p in files.items():
        d=json.loads(p.read_text())
        labels[k]=f"{d.get('topology') or '历史网格'} · {d['strategy']} · {len(d['flows'])} 流 · C={d['c']}"
    return {'labels':labels,'runs':sorted(files,key=lambda k:(k.startswith('run-'),k),reverse=True)}

@lab.get('/api/fusion/history/<key>')
def replay(key):
    path=records().get(key)
    if path is None:return {'error':'未知记录'},404
    data=json.loads(path.read_text())
    if not data.get('layout'):
        root=Path(__file__).resolve().parents[1]/'sdn-viz'/'topology_specs'
        for file in root.glob('*.json'):
            spec=json.loads(file.read_text())
            if spec['name']!=(data.get('topology') or 'p3_grid4x4'):continue
            ids={s['name']:s['dpid'] for s in spec['switches']}
            edges={tuple(sorted((ids[e['a']],ids[e['b']]))) for e in spec['links'] if e['a'] in ids and e['b'] in ids}
            if edges=={tuple(sorted(e)) for e in data['links']}:
                data.update(layout=spec,reconstructed=True)
                break
    return {'result':data,'analysis':diagnostics(data)}

@lab.get('/api/fusion/state')
def state():
    try:
        health=requests.get('http://127.0.0.1:8000/api/health',timeout=4).json()
        return dict(name=health['agent'].get('spec'),ready=health['topology_ready'] and health['agent']['online'] and not health['agent']['rebuilding'],
                    switches=health['p3']['switches'],hosts=health['p3']['hosts'],busy=gate.locked() or health['engine']['running'])
    except (ValueError,KeyError,requests.RequestException):
        return {'ready':False,'name':'等待控制器','busy':False}

@lab.post('/api/fusion/run')
def run():
    if request.host.split(':')[0] not in ('localhost','127.0.0.1') or request.headers.get('Origin') not in (None,request.host_url.rstrip('/')) or not request.is_json:
        return {'error':'仅接受本机同源 JSON 请求'},403
    if not gate.acquire(blocking=False):return {'error':'已有实验正在运行'},409
    try:
        payload=json.dumps(request.get_json()).encode()
        if len(payload)>900:return {'error':'参数过长'},400
        with socket.socket(socket.AF_UNIX) as worker:
            worker.settimeout(120)
            worker.connect('/run/viz-fusion.sock')
            worker.sendall(payload+b'\n')
            with worker.makefile('rb') as file:reply=json.load(file)
        if reply['ok']:
            archive.mkdir(exist_ok=True)
            key=f'run-{time.time_ns()}-{uuid.uuid4().hex[:6]}'
            path=archive/(key+'.json')
            temp=path.with_suffix('.tmp')
            temp.write_text(json.dumps(reply['result']))
            temp.replace(path)
            reply.update(key=key,analysis=diagnostics(reply['result']))
        return reply,200 if reply['ok'] else 422
    except (OSError,ValueError) as exc:return {'error':str(exc)},503
    finally:gate.release()
