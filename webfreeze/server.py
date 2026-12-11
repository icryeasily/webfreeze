import json, secrets, threading, webbrowser, base64
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from .engine import capture
from .collection import collect, archive_zip

STATIC=Path(__file__).resolve().parent.parent/'static'
TOKEN=secrets.token_urlsafe(32)
LOCK=threading.Lock()
PORT=8765
class Handler(BaseHTTPRequestHandler):
    def send(self,status,data,mime):
        if isinstance(data,str): data=data.encode()
        self.send_response(status); self.send_header('Content-Type',mime); self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('Referrer-Policy','no-referrer'); self.send_header('X-Frame-Options','DENY'); self.end_headers(); self.wfile.write(data)
    def js(self,status,data): self.send(status,json.dumps(data,ensure_ascii=False),'application/json; charset=utf-8')
    def local(self): return self.headers.get('Host')==f'127.0.0.1:{PORT}'
    def do_GET(self):
        if not self.local(): return self.js(403,{'error':'Invalid host'})
        files={'/':('index.html','text/html; charset=utf-8'),'/app.css':('app.css','text/css; charset=utf-8'),'/app.js':('app.js','application/javascript; charset=utf-8')}
        if self.path not in files: return self.js(404,{'error':'Not found'})
        name,mime=files[self.path]; body=(STATIC/name).read_text()
        if name=='index.html': body=body.replace('__TOKEN__',TOKEN)
        self.send(200,body,mime)
    def do_POST(self):
        if self.path!='/api/capture' or not self.local() or self.headers.get('Origin')!=f'http://127.0.0.1:{PORT}' or self.headers.get('X-Webfreeze-Token')!=TOKEN: return self.js(403,{'error':'Request denied'})
        if not LOCK.acquire(blocking=False): return self.js(409,{'error':'Another capture is already running.'})
        try:
            length=int(self.headers.get('Content-Length','0'))
            if not 0<length<8192: raise ValueError('Invalid request size.')
            body=json.loads(self.rfile.read(length)); url=body.get('url','').strip()
            if body.get('authorized') is not True: raise ValueError('Confirm permission to archive the page.')
            if len(url)>2048: raise ValueError('URL is too long.')
            width=body.get('width',1440); visual=body.get('visual',True) is True; deep=body.get('deep',True) is True
            if body.get('mode')=='collection':
                html,stats,preview=collect(url,width,visual,body.get('limit',12),deep)
            else:
                html,stats=capture(url,width,visual,deep=deep); preview=None; stats['mode']='page'
            stats.pop('links',None)
            payload={'html':html,'stats':stats,'preview':None}
            if body.get('zip') is True: payload['zip']=base64.b64encode(archive_zip(html,stats)).decode('ascii')
            self.js(200,payload)
        except Exception as e: self.js(400,{'error':str(e)[:350]})
        finally: LOCK.release()
    def log_message(self,format,*args): pass

def main():
    import argparse
    global PORT
    p=argparse.ArgumentParser(description='WEBFREEZE local archive studio'); p.add_argument('--port',type=int,default=8765); p.add_argument('--no-open',action='store_true'); a=p.parse_args(); PORT=a.port
    server=ThreadingHTTPServer(('127.0.0.1',PORT),Handler)
    address=f'http://127.0.0.1:{PORT}'; print(f'WEBFREEZE running at {address} — Ctrl+C to stop.',flush=True)
    if not a.no_open: webbrowser.open(address)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()
if __name__=='__main__': main()
