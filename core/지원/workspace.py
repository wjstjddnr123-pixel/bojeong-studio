"""Common, project-relative storage and atomic replacement."""
import os,json,hashlib,shutil,tempfile,fcntl,contextlib,time,re,sys,ctypes,subprocess
from pathlib import Path
from dates import norm,ready,brands
SUP=Path(__file__).resolve().parent
CFG=Path(os.environ["GYEOL_ROOT"]).resolve()/"설정"
ROOT=CFG.parent
def need(ok,why='자료를 확인해 주세요.'):
    if not ok:raise ValueError(why)
def read(p,default=None):return json.loads(p.read_text()) if p.exists() else default
def dump(v):return json.dumps(v,ensure_ascii=False,allow_nan=False)
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest() if hasattr(hashlib,'file_digest') else hashlib.sha256(f.read()).hexdigest()
def safe(base,rel):
    p=base/rel
    need(not Path(rel).is_absolute() and '..' not in Path(rel).parts and norm(p.resolve())==norm(p.absolute()),'프로젝트 경로가 올바르지 않습니다.')
    return p
def atomic(p,content):
    p.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile('w',dir=p.parent,encoding='utf8',delete=False) as f:
        try:
            f.write(content);f.flush();os.fsync(f.fileno())
            os.replace(f.name,p)
        finally:Path(f.name).unlink(missing_ok=True)
def clone(src,dest):
    dest.parent.mkdir(parents=True,exist_ok=True)
    need(not dest.exists() and not dest.is_symlink())
    if sys.platform!='darwin' or ctypes.CDLL(None).clonefile(os.fsencode(src),os.fsencode(dest),0)!=0:
        shutil.copy2(src,dest)
@contextlib.contextmanager
def mutex(name='편집'):
    with safe(CFG,'.'+name+'.lock').open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        try:yield
        finally:fcntl.flock(f,fcntl.LOCK_UN)
def js(p):return json.loads(p.read_text().split('=',1)[1].strip().rstrip(';'))
def job(name):
    name=norm(name)
    need(name in ready(ROOT),'작업을 찾을 수 없습니다.')
    return safe(ROOT,name)
def brand(name):return '비너스' if norm(name)=='1219_비너스_2' else norm(name).partition('_')[2]
class Cut:
    def __init__(self,name,k):
        day=job(name);self.name=norm(name);self.day=day;self.key=k
        self.data=day/'HTML/자료';self.view=self.data/'비교'
        meta=read(self.data/'psd.json')
        need(k in meta and re.fullmatch('[DFB][0-9]+',k),'등록된 사진을 선택하세요.')
        sub=Path(meta[k]);need(sub.parts[0]=='PSD' and sub.suffix=='.psd' and len(sub.parts)==3)
        self.psd=safe(day,sub)
        self.prev=safe(day,Path('직전본')/sub)
        self.jpg=safe(day,Path('보정최종본')/sub.relative_to('PSD').with_suffix('.jpg'))
        self.n=k[1:];self.work=safe(CFG,Path('작업')/self.name)
        self.info=next(a for a in js(self.data/'data.js') if a['k']==k)
        self.item=self.info if k.startswith('B') else next(a for a in js(self.view/'items.js') if a['n']==self.n)
        self.version=self.item['v']
        self.record=self.work/'기준'/f'{k}.json'
        self.pose=self.work/'기준'/f'{k}.npz'
        self.prevjpg=safe(day,Path('직전본')/self.jpg.relative_to(day)) if k.startswith('B') else self.image('p')
        self.locked=self.name=='1219_비너스' and k=='F0606'
        self.stamp=self.prev.with_suffix('.json')
    def image(self,s,full=True):
        if self.key.startswith('B'):
            return self.view/'14W1983BK'/dict(a='3',m='6',p='5')[s]/self.jpg.name
        return self.view/('full' if full else 'preview')/(self.n+'_'+s+'.jpg')
    def signature(self):
        return [[p.stat().st_size,p.stat().st_mtime_ns] for p in (self.psd,self.jpg,self.image('m'),self.image('p'))]
    def can_previous(self):
        return self.prev.is_file() and self.stamp.is_file() and read(self.stamp).get('sha')==sha(self.prevjpg)
