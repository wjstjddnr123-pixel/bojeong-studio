"""Private stdio transport for the Mac app. No network listener or access code."""
import os,sys,io,json,threading,signal,traceback
from email.message import Message
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit

def main():
    # Keep process output and inherited child descriptors away from the binary channel.
    output=os.fdopen(os.dup(1),'wb')
    os.dup2(2,1)
    import server as s
    s.prepare()
    import pipeline,fcntl,director
    guard=(s.CFG/'.보정작업.lock').open('a')
    fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
    lock=threading.Lock()
    sid=s.secrets.token_urlsafe(32)
    class Request(s.Hub):
        def __init__(self,path,method,body):
            self.path=path
            self.command=method
            self.directory=str(s.ROOT)
            self.headers=Message()
            self.headers['Content-Type']='application/json'
            self.headers['Content-Length']=str(len(body))
            self.rfile=io.BytesIO(body)
            self.wfile=io.BytesIO()
            self.protocol_version=self.request_version='HTTP/1.1'
            self.requestline=method+' '+path
            self.code=200
            self.mime='application/json'
        def session(self):return sid
        def valid(self):return self.path.startswith('/') and not self.path.startswith('//')
        def valid_origin(self):return True  # macOS checks the sender and scheme before writing to this pipe
        def send_response(self,code,message=None):self.code=code
        def send_header(self,key,value):
            if key.lower()=='content-type':self.mime=value
        def end_headers(self):pass
        def send_error(self,code,*args):
            self.code=code;self.mime='application/json'
            self.wfile=io.BytesIO(b'{"error":"Unavailable resource"}')
        def send(self,data,typ='application/json',status=200,auth=None):
            if isinstance(data,s.Path) and data.name in ('portable.js','review-flow.js'):
                data=s.embedded_script(data.read_text()).encode()
            super().send(data,typ,status)
    def dispatch(head,body):
        try:
            path=head['path'];method=head['method']
            s.need(method in ('GET','POST') and len(path)<16384 and not urlsplit(path).netloc)
            req=Request(path,method,body)
            if method=='POST':req.do_POST()
            else:req.do_GET()
            payload=req.wfile.getvalue();status=req.code;mime=req.mime
        except Exception:
            traceback.print_exc()
            payload=b'{"error":"Request failed"}';status=500;mime='application/json'
        header=json.dumps([head['id'],status,mime,len(payload)]).encode()+b'\n'
        with lock:
            output.write(header);output.write(payload);output.flush()
    def close(*_):
        for task in list(director.running):s.assistant_ui.stop(task)
        for c in list(s.terms.values()):c.stop()
        for p in list(s.assistant_ui.jobs.values()):s.assistant_ui.stop(p)
        os._exit(0)
    signal.signal(signal.SIGTERM,close)
    import revisions
    revisions.recover()
    pipeline.recover()
    pool=ThreadPoolExecutor(max_workers=12)
    stream=sys.stdin.buffer
    try:
        while header:=stream.readline(65536):
            head=json.loads(header);n=head['size']
            if type(n)!=int or not 0<=n<=280*1024**2:break
            body=stream.read(n)
            if len(body)!=n:break
            pool.submit(dispatch,head,body)
    finally:close()
if __name__=='__main__':main()
