"""Single, authenticated loopback session. Only numerical arrays cross the bridge."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from time import perf_counter as now
from tempfile import TemporaryDirectory
from threading import Thread, Lock, Event
from queue import Queue
import json, os, platform, secrets, struct, subprocess, sys, traceback, webbrowser
import numpy as np
import bench


def packet(header, arrays):
    parts = []
    index = header['arrays'] = {}
    for key, arr in arrays.items():
        if arr.dtype not in (np.float32,np.int32) or not arr.flags.c_contiguous:
            raise ValueError(key)
        index[key] = [arr.size,arr.dtype.kind]
        parts.append(memoryview(arr).cast('B'))
    meta=json.dumps(header,allow_nan=False,separators=(',',':')).encode()
    meta+=b' '*(-len(meta)%4)
    return [struct.pack('<I',len(meta)),meta]+parts


class Session:
    def __init__(self,library,root,mode,adaptive):
        self.id=secrets.token_hex(12)
        self.tx,self.rx=Queue(),Queue()
        self.seq=0
        self.active=True
        self.thread=Thread(target=self.run,args=(library,root,mode,adaptive),daemon=True)
        self.thread.start()

    def request(self,op,data,count,overlap=None,**kwargs):
        self.seq+=1
        head=dict(session=self.id,seq=self.seq,op=op,**kwargs)
        signal=Event()
        parts=packet(head,data)
        self.tx.put((parts,count*4,signal))
        if overlap:
            if not signal.wait(120):raise TimeoutError('No browser read')
            overlap()
        raw,info=self.rx.get(timeout=180)
        if len(raw)!=4*count or info.get('error'):
            raise ValueError(info.get('error','Size mismatch'))
        arr=np.frombuffer(raw,'<f4')
        if not np.isfinite(arr).all():raise ArithmeticError('Nonfinite WebGPU result')
        info.update(upload=sum(map(len,parts)),download=len(raw))
        return arr,info

    def run(self,*args):
        try:
            verdict=bench.run(*args,self.request)
            end=packet(dict(op='done',**verdict),{})
        except Exception as e:
            traceback.print_exc()
            end=packet(dict(op='error',message=str(e)),{})
        self.tx.put((end,None,Event()))
        self.active=False


def start(lib,root):
    machine=dict(os=platform.system(),arch=platform.machine(),cores=os.cpu_count())
    if sys.platform=='darwin':
        for key in ['machdep.cpu.brand_string','hw.memsize','hw.perflevel0.physicalcpu']:
            r=subprocess.run(['sysctl','-n',key],capture_output=True,text=True)
            if not r.returncode: machine[key]=r.stdout.strip()
        machine['macOS']=platform.mac_ver()[0]
    token=secrets.token_hex(24)
    manifest=dict(machine=machine,token=token,fixture=Path('data/checksums').read_text(),
                  foam=bench.FOAM[:,1:4].tolist(),cycles=bench.FOAM[:,8].tolist(),
                  shaders={p.stem:p.read_text() for p in Path('shaders').glob('*.wgsl')})
    routes={'/manifest':json.dumps(manifest).encode()}
    for name in ['index.html','bridge.wasm','protocol.js','bench.js','estimate.js','solver.js']:
        routes['/'+name]=Path(name).read_bytes()
    routes['/']=routes['/index.html']
    gate=Lock()
    session=None
    class Handler(BaseHTTPRequestHandler):
        protocol_version='HTTP/1.1'
        def send_parts(self,parts,kind='application/octet-stream'):
            self.send_response(200)
            self.send_header('Content-Type',kind)
            self.send_header('Content-Length',str(sum(map(len,parts))))
            self.send_header('Cache-Control','no-store')
            self.send_header('Cross-Origin-Resource-Policy','same-origin')
            self.send_header('Cross-Origin-Opener-Policy','same-origin')
            self.send_header('Cross-Origin-Embedder-Policy','require-corp')
            self.send_header('Content-Security-Policy',"default-src 'self'; img-src 'self' data:; script-src 'self' 'wasm-unsafe-eval'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'")
            self.end_headers()
            for p in parts:self.wfile.write(p)

        def do_GET(self):
            if self.headers.get('Host')!=host or self.path not in routes:
                return self.send_error(404)
            content='text/html; charset=utf-8' if self.path in ['/','/index.html'] else 'text/javascript' if self.path.endswith('.js') else 'application/octet-stream'
            self.send_parts([routes[self.path]],content)

        def do_POST(self):
            nonlocal session
            if (self.headers.get('Host')!=host or self.headers.get('Origin')!=origin
                or self.headers.get('X-Token')!=token):
                return self.send_error(403)
            with gate:
                self.connection.settimeout(180)
                length=int(self.headers.get('Content-Length','0'))
                args=self.path.split('/')
                if len(args)!=4:return self.send_error(400)
                _,op,a,b=args
                if op=='start' and a in ('quick','full') and b in ('auto','gpu') and length==0:
                    if session and session.active:return self.send_error(409)
                    session=Session(lib,root,a,b=='auto')
                elif (op=='reply' and session and session.active and a==session.id and
                      b==str(session.seq) and length==session.expected):
                    raw=self.rfile.read(length)
                    session.rx.put((raw,json.loads(self.headers.get('X-Report','{}'))))
                elif op=='stop' and session and a==session.id and session.active and length==0:
                    session.rx.put((b'',{'error':'Stopped by browser'}))
                    return self.send_parts([])
                else:return self.send_error(409)
                parts,session.expected,signal=session.tx.get(timeout=240)
                self.send_parts(parts)
                signal.set()
        def log_message(self,*args):pass
    with ThreadingHTTPServer(('127.0.0.1',0),Handler) as server:
        host='127.0.0.1:%d'%server.server_port
        origin='http://'+host
        url=origin+'/'
        print('Open in current Chrome ·',url,'· Ctrl+C stops the local server',flush=True)
        if not os.getenv('PT_NO_OPEN'):
            if sys.platform=='darwin' and Path('/Applications/Google Chrome.app').exists():
                subprocess.Popen(['open','-a','Google Chrome',url])
            else:webbrowser.open(url)
        try:server.serve_forever()
        except KeyboardInterrupt:pass

if __name__=='__main__':
    with TemporaryDirectory() as folder:
        bench.unpack(folder)
        start(sys.argv[1],Path(folder))
