"""The two stock, interactive clients own sign-in and permissions. No API keys."""
import json,shlex,os,sys,subprocess,pty,tty,fcntl,struct,select,termios,threading,shutil,time,base64
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'지원'))
from workspace import need, CFG
def client(name):
    need(name in ('codex','claude'))
    absolute={'codex':'/Applications/Codex.app/Contents/Resources/codex-cli/CodexCLI.app/Contents/MacOS/codex','claude':str(Path.home()/'.local/bin/claude')}[name]
    return absolute if os.access(absolute,os.X_OK) else shutil.which(name)
class Console:
    def __init__(self):
        self.fd=None;self.child=None;self.lock=threading.Lock()
    def stop(self):
        if self.child is not None and self.child.poll() is None:
            self.child.terminate()
            try:self.child.wait(1.6)
            except subprocess.TimeoutExpired:self.child.kill();self.child.wait()
        if self.fd is not None:os.close(self.fd)
        self.fd=self.child=None
    def size(self,r,c):
        fcntl.ioctl(self.fd,termios.TIOCSWINSZ,struct.pack('HHHH',max(6,min(int(r),200)),max(26,min(int(c),320)),0,0))
    def run(self,name,q):
        with self.lock:
            act=q.get('op')
            if act=='stop':self.stop();return {}
            if act=='start' and self.fd is None:
                exe=client(name)
                need(exe,'공식 CLI가 설치되어 있지 않습니다.')
                self.fd,slave=pty.openpty()
                try:
                    self.size(q['rows'],q['cols'])
                    env={**os.environ,'TERM':'xterm-256color','COLORTERM':'truecolor','LANG':'ko_KR.UTF-8','TERM_PROGRAM':'RetouchHub'}
                    for k in ['OPENAI_API_KEY','ANTHROPIC_API_KEY','ANTHROPIC_AUTH_TOKEN','CLAUDE_CODE_OAUTH_TOKEN','HUB_NONCE','CLAUDECODE','CODEX_THREAD_ID','CODEX_CI']:env.pop(k,None)
                    args=[sys.executable,'-B',__file__,exe,*q.get('_options',[])]
                    if name=='claude':
                        cmd=shlex.join([sys.executable,'-B',str(Path(__file__).with_name('rate_status.py')),str(CFG/'작업/허브/claude-limit.json')])
                        args+=['--settings',json.dumps(dict(statusLine=dict(type='command',command=cmd)))]
                    self.child=subprocess.Popen(args,cwd=q["_cwd"],env=env,stdin=slave,stdout=slave,stderr=slave,start_new_session=True)
                    os.set_blocking(self.fd,False)
                except Exception:
                    self.stop();raise
                finally:os.close(slave)
            if self.fd is None:return {'closed':True}
            if act=='size':self.size(q['rows'],q['cols'])
            if act=='input':
                left=memoryview(q['input'].encode())
                need(len(left)<=65536)
                while left:
                    need(select.select([],[self.fd],[],1.5)[1],'수신 대기 시간 초과')
                    left=left[os.write(self.fd,left):]
            out=bytearray()
            while len(out)<262144 and select.select([self.fd],[],[],0)[0]:
                try:b=os.read(self.fd,16384)
                except OSError:break
                if not b:break
                out.extend(b)
            done=self.child.poll() is not None
            if done:self.stop()
            return dict(out=base64.b64encode(out).decode(),closed=done)
if __name__=='__main__':
    fcntl.ioctl(0,termios.TIOCSCTTY,0)
    os.execv(sys.argv[1],sys.argv[1:])
