"""Native baseline and read-only loopback transport. No package dependencies."""
import ctypes as c
import hashlib, json, platform, statistics, subprocess, sys, time, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import os
import gzip
from array import array

def native(path, meta, raw):
    lib=c.CDLL(path)
    n=meta['n']
    buf=(c.c_char*len(raw)).from_buffer(raw)
    args={k:(c.c_void_p(c.addressof(buf)+base),c.c_size_t(size)) for k,(base,size,_) in meta['arrays'].items()}
    args['p']=(args['field'][0],c.c_size_t(n))
    outputs={k:(c.c_float*(4*n if k=='gradient' else n))() for k in 'gradient ap x r z d ad'.split()}
    args.update({k:(c.cast(a,c.c_void_p),c.c_size_t(len(a))) for k,a in outputs.items()})
    lib.pt_dot.restype=c.c_float
    signed=(c.c_float*n).from_buffer_copy(raw,meta['arrays']['field'][0])
    for i in range(1,n,2): signed[i]=-signed[i]
    args['signed']=(c.cast(signed,c.c_void_p),c.c_size_t(n))
    result={}
    for op,keys in [('dot','p p'),('signed','p signed'),('apply','row col weight ground p ap'),('grad','off edge faces cells field gradient'),
                    ('pcg','row col weight ground inv rhs x r z d ad')]:
        params=[item for k in keys.split() for item in args[k]]
        if op=='pcg': params.append(c.c_int32(8))
        call=getattr(lib,'pt_'+('dot' if op=='signed' else op))
        samples=[]
        print('Native Blood FP32 ·',op,flush=True)
        for _ in range(13):
            t=time.perf_counter()
            code=call(*params)
            samples.append((time.perf_counter()-t)*1000)
            if op not in ('dot','signed') and code!=1: raise RuntimeError((op,code))
        result[op]=samples[2:]
        if op in ('dot','signed'): result[op+'_value']=code
        print('  %.3f ms median'%statistics.median(samples[2:]),flush=True)
    length=4194304
    vector=(array('f',range(-190,201))*(length//391+1))[:length]
    b=array('f',vector)
    y=array('f',[0])*length
    params=[item for a in (vector,b,y) for item in (c.c_void_p(a.buffer_info()[0]),c.c_size_t(length))]
    samples=[]
    for _ in range(13):
        t=time.perf_counter()
        for j in range(4):
            if lib.pt_triad(*params)!=1: raise RuntimeError('triad')
        samples.append((time.perf_counter()-t)*1000)
    if any(v!=w*1.5 for v,w in zip(y,vector)): raise ArithmeticError('Native triad')
    result['triad']=samples[2:]
    return result, b''.join(bytes(outputs[k]) for k in ('ap','gradient','x'))

def start():
    meta=json.loads(Path('G025.json').read_text())
    raw=bytearray()
    if Path('G025.bin').is_file():
        raw.extend(Path('G025.bin').read_bytes())
    else:
        for part in sorted(Path('data').glob('G025.*.gz')):
            with gzip.open(part,'rb') as f:
                raw.extend(f.read())
    if hashlib.sha256(raw).hexdigest()!=meta['sha256']: raise ValueError('Corrupt G025 input')
    machine=dict(os=platform.system(),arch=platform.machine(),cores=os.cpu_count())
    if sys.platform=='darwin':
        for key in ['machdep.cpu.brand_string','hw.memsize','hw.perflevel0.physicalcpu']:
            r=subprocess.run(['sysctl','-n',key],capture_output=True,text=True)
            if not r.returncode: machine[key]=r.stdout.strip()
        machine['macOS']=platform.mac_ver()[0]
    timing,out=native(sys.argv[1],meta,raw) if len(sys.argv)>1 else (None,b'')
    manifest=dict(meta=meta,machine=machine,native=timing,shaders={p.stem:p.read_text() for p in Path('shaders').glob('*.wgsl')})
    routes={'/manifest':json.dumps(manifest).encode(),'/native':out,'/G025.bin':raw}
    for name in ['index.html','bridge.wasm','protocol.js','bench.js','duct.json']:
        routes['/'+name]=Path(name).read_bytes()
    routes['/']=routes['/index.html']
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.headers.get('Host')!=host or self.path not in routes:
                self.send_error(404)
                return
            data=routes[self.path]
            content='text/html; charset=utf-8' if self.path in ['/','/index.html'] else 'text/javascript' if self.path.endswith('.js') else 'application/octet-stream'
            self.send_response(200)
            self.send_header('Content-Type',content)
            self.send_header('Content-Length',str(len(data)))
            self.send_header('Cache-Control','no-store')
            self.send_header('Cross-Origin-Opener-Policy','same-origin')
            self.send_header('Cross-Origin-Embedder-Policy','require-corp')
            self.send_header('Content-Security-Policy',"default-src 'self'; img-src 'self' data:; script-src 'self' 'wasm-unsafe-eval'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(data)
        def log_message(self,*args): pass
    with ThreadingHTTPServer(('127.0.0.1',0),Handler) as server:
        host='127.0.0.1:%d'%server.server_port
        url='http://'+host+'/'
        print('Open in current Chrome ·',url,'· Ctrl+C stops the local server',flush=True)
        if not os.getenv('PT_NO_OPEN'):
            if sys.platform=='darwin' and Path('/Applications/Google Chrome.app').exists():
                subprocess.Popen(['open','-a','Google Chrome',url])
            else: webbrowser.open(url)
        try: server.serve_forever()
        except KeyboardInterrupt: pass

if __name__=='__main__': start()
