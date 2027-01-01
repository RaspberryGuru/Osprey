"""Read-only local test server and native baseline."""
import json,os,sys,webbrowser,platform,subprocess
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from cpu import load,benchmark

def start():
    meta,raw=load()
    machine=dict(os=platform.system(),arch=platform.machine(),cores=os.cpu_count())
    if sys.platform=='darwin':
        for key in ['machdep.cpu.brand_string','hw.memsize','hw.perflevel0.physicalcpu']:
            r=subprocess.run(['sysctl','-n',key],capture_output=True,text=True)
            if not r.returncode: machine[key]=r.stdout.strip()
        machine['macOS']=platform.mac_ver()[0]
    timing,out=benchmark(sys.argv[1],meta,raw) if len(sys.argv)>1 else (None,b'')
    manifest=dict(meta=meta,machine=machine,native=timing,shaders={p.stem:p.read_text() for p in Path('shaders').glob('*.wgsl')})
    routes={'/manifest':json.dumps(manifest).encode(),'/native':out,'/pressure.bin':raw}
    for name in ['index.html','bridge.wasm','protocol.js','bench.js','solver.js']:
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
