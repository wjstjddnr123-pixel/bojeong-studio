"""Mac local preview. Only the review directory is served."""
import json, subprocess, webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote
import sys
from dates import ready,norm
from urllib.parse import unquote,urlsplit
import html
from workspace import ROOT as root
projects=ready(root)

psds={name: json.loads((day/'HTML/자료/psd.json').read_text(encoding='utf-8')) for name,day in projects.items()}
def target(name,key):
    day=projects[name]
    path=(day/psds[name][key]).resolve(strict=True)
    if path.parents[1] != (day/'PSD').resolve() or path.suffix!='.psd' or not path.is_file():
        raise ValueError
    return path
def link(name):return '/'+quote(name+'/HTML/검수.html')
def landing():
    links=''.join('<a href="'+link(k)+'">'+html.escape(k.replace('_',' · '))+' <b>'+str(len(psds[k]))+'컷 ↗</b></a>' for k in projects)
    return ('<!doctype html><html lang="ko"><meta charset="utf-8"><title>보정 검수</title><style>body{font:17px -apple-system,BlinkMacSystemFont,sans-serif;background:#141719;color:#eee;max-width:660px;margin:12vh auto;padding:25px}h1{font-size:27px;margin-bottom:32px}a{color:white;display:flex;justify-content:space-between;text-decoration:none;border-top:1px solid #464a4f;padding:24px 4px}a:hover,b{color:#a8dfca}</style><h1>보정 검수</h1>'+links+'</html>').encode()
import os, threading, tempfile
from urllib.parse import parse_qs
status_lock=threading.Lock()
def review_status(handler,write):
    if not handler.valid():
        return handler.send_error(403)
    if write and (not handler.valid_origin() or handler.headers.get_content_type()!='application/json'):
        return handler.send_error(403)
    try:
        name=norm(parse_qs(urlsplit(handler.path).query)['project'][0])
        valid_keys=psds[name]
        directory=root/'설정'/'검수상태'
        path=directory/(name+'.json')
        if directory.is_symlink() or path.is_symlink():raise ValueError
        with status_lock,mutex('검수'):
            data=json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
            if not isinstance(data,dict):raise ValueError
            if write:
                length=int(handler.headers.get('Content-Length',0))
                if not 0<length<=512:raise ValueError
                req=json.loads(handler.rfile.read(length))
                key,state,at=req['id'],req['state'],req['at']
                if key not in valid_keys or state not in ('open','done','') or type(at)!=int or not 0<at<10**15:raise ValueError
                if at>data.get(key,{}).get('at',0):
                    data[key]={'state':state,'at':at,'file':valid_keys[key]}
                    directory.mkdir(parents=True,exist_ok=True)
                    with tempfile.NamedTemporaryFile('w',dir=directory,encoding='utf-8',delete=False) as f:
                        json.dump(data,f,ensure_ascii=False,indent=2)
                    os.replace(f.name,path)
                data={key:data[key]}
        body=json.dumps(data,ensure_ascii=False).encode()
    except (IndexError,TypeError,ValueError,KeyError,OSError,AttributeError):
        return handler.send_error(400)
    handler.send_response(200)
    handler.send_header('Cache-Control','no-store')
    handler.send_header('Content-Type','application/json; charset=utf-8')
    handler.send_header('Content-Length',str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)

from records import records
from workspace import SUP, need, mutex
import traceback
def endpoint(h,write=False):
    uri=urlsplit(h.path)
    if uri.path not in ('/records','/venus2/pen','/liq/state','/liq/save','/liq/apply','/review-ready'):return False
    if not h.valid() or (write and (not h.valid_origin() or h.headers.get_content_type()!='application/json')):
        h.send_error(403);return True
    try:
        status=200
        query=parse_qs(uri.query)
        name='1219_비너스_2' if uri.path=='/venus2/pen' else norm(query.get('project',[''])[0])
        req=None
        if write:
            size=int(h.headers.get('Content-Length','0'))
            need(0<size<=4194304)
            req=json.loads(h.rfile.read(size));need(type(req) is dict)
        if uri.path=='/review-ready':
            result={'workspace':'review-local-2','projects':list(projects)}
        elif uri.path in ('/records','/venus2/pen'):
            result=records(name,req)
        else:
            action=uri.path.split('/')[-1]
            need(write==(action!='state'))
            from liquid import handle
            result=handle(action,name,req if write else dict(key=query['key'][0]))
    except ImportError:
        status=503;result={'error':'설정의 실행환경 설치 후 검수 서버를 다시 실행하세요.'}
    except (ValueError,KeyError,IndexError,TypeError,AttributeError,OverflowError) as e:
        status=409;result={'error':str(e) if type(e)==ValueError else '해당 사진과 저장 정보를 확인하세요.'}
    except Exception:
        traceback.print_exc()
        status=500;result={'error':'반영하지 못했습니다. 저장된 시안과 파일을 확인하세요.'}
    body=json.dumps(result,ensure_ascii=False,allow_nan=False).encode()
    h.send_response(status);h.send_header('Content-Type','application/json; charset=utf-8')
    h.send_header('Content-Length',str(len(body)));h.end_headers();h.wfile.write(body)
    return True

class Review(SimpleHTTPRequestHandler):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,directory=str(root),**kwargs)
    def valid_origin(self):
        return self.headers.get('Origin')=='http://'+self.headers['Host']
    def valid(self):
        return self.headers.get('Host')=='127.0.0.1:'+str(self.server.server_port)
    def end_headers(self):
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Frame-Options","DENY")
        super().end_headers()
    def do_GET(self):
        if endpoint(self):return
        if self.valid() and urlsplit(self.path).path in ['/liquid.mjs','/wf-warp.mjs']:
            data=(SUP/urlsplit(self.path).path[1:]).read_bytes()
            self.send_response(200);self.send_header('Content-Type','text/javascript')
            self.send_header('Content-Length',str(len(data)));self.end_headers()
            self.wfile.write(data);return
        if urlsplit(self.path).path=='/review-status':return review_status(self,False)
        if self.valid() and self.path=='/':
            data=landing()
            self.send_response(200)
            self.send_header('Content-Type','text/html; charset=utf-8')
            self.send_header('Content-Length',str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        if unquote(urlsplit(self.path).path).endswith(('/portable.js','/review-flow.js')) and hasattr(self,'send'):
            p=Path(self.translate_path(self.path)).resolve()
            if self.valid() and any((d/'HTML').resolve() in p.parents for d in projects.values()) and p.is_file() and p.name in ('portable.js','review-flow.js'):
                return self.send(p,'text/javascript; charset=utf-8')
        super().do_GET()
    def send_head(self):
        p=Path(self.translate_path(self.path)).resolve()
        if not self.valid() or not any((d/'HTML').resolve() in p.parents for d in projects.values()) or not p.is_file() or p.suffix not in {'.html','.js','.jpg','.csv'}:
            self.send_error(404)
            return
        return super().send_head()
    def do_POST(self):
        if endpoint(self,True):return
        if urlsplit(self.path).path=='/review-status':return review_status(self,True)
        if not self.valid() or self.path!='/psd/open' or not self.valid_origin() or self.headers.get_content_type()!='application/json':
            self.send_error(403)
            return
        try:
            size=int(self.headers.get('Content-Length','0'))
            if not 0<size<=100: raise ValueError
            req=json.loads(self.rfile.read(size))
            path=target(norm(req['project']),req['key'])
            subprocess.run(['/usr/bin/open','-b','com.adobe.Photoshop',str(path)],check=True,timeout=15)
            status,data=200,dict(ok=True,name=path.name)
        except (KeyError,ValueError,TypeError,OSError,subprocess.SubprocessError):
            status,data=400,dict(ok=False,error='최종 PSD 경로와 Photoshop 설치를 확인해 주세요.')
        body=json.dumps(data).encode()
        self.send_response(status)
        self.send_header('Content-Type','application/json')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)
if __name__=='__main__':
    import http.client
    try:
        conn=http.client.HTTPConnection('127.0.0.1',18765,timeout=2)
        conn.request('GET','/review-ready')
        reply=conn.getresponse()
        if reply.status==200 and json.loads(reply.read()).get('workspace')=='review-local-2':
            url='http://127.0.0.1:18765'+(link(norm(sys.argv[1])) if len(sys.argv)>1 and norm(sys.argv[1]) in projects else '/')
            if "--no-browser" not in sys.argv:webbrowser.open(url)
            print('실행 중인 검수 서버',url);sys.exit(0)
    except (OSError,ValueError,http.client.HTTPException):pass
    for port in range(18765,18785):
        try:
            server=ThreadingHTTPServer(('127.0.0.1',port),Review)
            break
        except OSError:
            if port==18784:raise
    url='http://127.0.0.1:%d'%port+(link(norm(sys.argv[1])) if len(sys.argv)>1 and norm(sys.argv[1]) in projects else '/')
    if port==18765:
        from compat import start
        forwarding=start()
    print('보정 검수  |  종료는 Control+C',url,flush=True)
    if "--no-browser" not in sys.argv:webbrowser.open(url)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()
