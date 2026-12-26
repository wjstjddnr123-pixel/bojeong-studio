"""Called from the native menu only. Fetch application assets, never workspace data."""
from pathlib import Path
import os,sys,re,tempfile,shutil,subprocess,json,urllib.request,ssl
import certifi
repo=sys.argv[1]
assert re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9-]*/[a-zA-Z0-9_][a-zA-Z0-9._-]*',repo)
dest=Path(os.environ['GYEOL_ROOT'])/'업데이트'
dest.mkdir(exist_ok=True)
assert not dest.is_symlink()
names=['BojeongStudio-Mac.zip','BojeongStudio-Mac.zip.sig']
def check(tag):
    if not re.fullmatch(r'v?\d+\.\d+\.\d+',tag):raise ValueError()
    if len(sys.argv)>2 and tuple(map(int,tag.lstrip('v').split('.')))<=tuple(map(int,sys.argv[2].split('.'))):
        print('current');sys.exit(0)
def fetch(url,file=None):
    ctx=ssl.create_default_context(cafile=certifi.where())
    req=urllib.request.Request(url,headers={'User-Agent':'BojeongStudio'})
    with urllib.request.urlopen(req,timeout=40,context=ctx) as r:
        if not file:return json.loads(r.read(2**20))
        with file.open('xb') as out:
            while data:=r.read(2**20):
                if out.tell()>512*1024**2:raise ValueError()
                out.write(data)
def gh(*args):
    return subprocess.check_output(['gh','release',*args,'--repo','github.com/'+repo],timeout=300,stderr=subprocess.DEVNULL,text=True,env={**os.environ,'GH_PROMPT_DISABLED':'1'}).strip()
try:
    with tempfile.TemporaryDirectory(dir=dest) as d:
        try:
            tag=fetch('https://api.github.com/repos/'+repo+'/releases/latest')['tag_name']
            check(tag)
            for n in names:fetch('https://github.com/'+repo+'/releases/download/'+tag+'/'+n,Path(d)/n)
        except Exception:
            if not shutil.which('gh'):raise
            tag=gh('view','--json','tagName','--jq','.tagName')
            check(tag)
            gh('download',tag,'--pattern',names[0],'--pattern',names[1],'--dir',d,'--clobber')
        for n in names:os.replace(Path(d)/n,dest/n)
        print(tag)
except Exception:
    print('릴리스 버전과 ZIP, 서명을 확인하세요. 비공개 저장소는 서버 Mac에서 GitHub CLI 로그인이 필요합니다.');sys.exit(1)
