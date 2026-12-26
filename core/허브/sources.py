"""Read-only comparison. Never write to either of the folders."""
from library import *
from collections import defaultdict
from functools import lru_cache
import threading
guard=threading.RLock()
cache={}
def paths(b):
    need(b in brands)
    return read(WORK/b/'사진경로.json',dict(original='',export=''))
def link(b,role,folder):
    need(role in ('original','export'))
    cfg=paths(b)
    if folder:
        p=Path(folder).expanduser()
        need(p.is_absolute() and p.is_dir() and not p.is_symlink(),'Mac의 사진 폴더를 선택하세요.')
        p=p.resolve();require_source(b,[p]);need(p not in [LIB,*LIB.parents] and LIB not in p.parents,'학습 폴더와 사진을 분리해 주세요.')
        other=cfg['export' if role=='original' else 'original']
        if other:
            q=Path(other);need(p!=q and p not in q.parents and q not in p.parents,'원본과 추출은 별도 폴더를 선택하세요.')
        folder=str(p)
    with guard:
        cfg[role]=folder;atomic(WORK/b/'사진경로.json',dump(cfg));cache.pop(b,None)
@lru_cache(6000)
def signed(p,size,mtime):return sha(p)
def lookup(b,reset=False):
    with guard:
        if not reset and b in cache:return cache[b]
        roots=paths(b);items={};byrole={};ref={}
        directories={}
        cases={k:[m[0] for m in META[k]]for k,v in BASE.items() if v[0]==b}
        cases.update({r['id']:[r['sha'][0],None,r['sha'][1]]for r in samples(b)})
        wanted={v for a in cases.values() for v in a if v}
        for role,path in roots.items():
            groups=defaultdict(list);sigs={}
            byrole[role]=groups
            if not path or not Path(path).is_dir():continue
            root=Path(path)
            legacy=root/'비교/full'
            mapped=role=='original' and legacy.is_dir() and (root/'psd.json').is_file()
            if mapped:
                pairs=[]
                for k,rel in read(root/'psd.json').items():
                    if not re.fullmatch(r'[BDF][0-9]+',k):continue
                    f=root/'비교/14W1983BK/3'/(Path(rel).stem+'.jpg') if k.startswith('B') else legacy/(k[1:]+'_a.jpg')
                    pairs.append((f,Path(rel).with_suffix('.jpg').name))
                    directories[f]=norm(Path(rel).parent.relative_to('PSD'))
            else:pairs=((f,f.name) for f in sorted(root.rglob('*')))
            for f,display in pairs:
                if f.suffix.lower() not in ('.jpg','.jpeg') or not f.is_file() or root not in f.resolve().parents or f.resolve()!=f or any(q.startswith('.') for q in f.relative_to(root).parts):continue
                st=f.stat()
                sig=signed(f,st.st_size,st.st_mtime_ns)
                if sig in wanted:sigs[sig]=f
                name=re.sub(r'(?i)(?:-1|_최종|_final|_보정)+$','',norm(Path(display).stem)).casefold()
                groups[name].append(f)
            for k,ids in cases.items():
                for i in ([0,1] if role=='original' else [2]):
                    if ids[i] in sigs:ref[k,i]=sigs[ids[i]]
        a,z=byrole['original'],byrole['export']
        for name in sorted(set(a)|set(z)):
            # Never choose a duplicate by visual similarity or the first file found.
            buckets=defaultdict(lambda:[[],[]])
            for i,group in enumerate([a[name],z[name]]):
                for file in group:
                    g=directories.get(file,norm(file.parent.relative_to(roots[('original','export')[i]]))) if max(len(a[name]),len(z[name]))>1 else ''
                    buckets[g][i].append(file)
            for g,(left,right)in buckets.items():
                duplicate=max(len(left),len(right))>1
                for pair in ([[p,None]for p in left]+[[None,p]for p in right]if duplicate else [[next(iter(left),None),next(iter(right),None)]]):
                    key=hashlib.sha256(dump(list(map(str,pair))).encode()).hexdigest()
                    items[key]=(pair,dict(key=key,name=(pair[1] or pair[0]).stem,group=g,original=bool(pair[0]),export=bool(pair[1])))
        cache[b]=(items,ref)
        return cache[b]
def get(b,k,i,linked=False):
    need(b in brands and i in (0,1,2))
    items,ref=lookup(b)
    if linked:p=ref[k,i];role='export' if i==2 else 'original'
    else:p=items[k][0][i];role='export' if i==1 else 'original'
    root=paths(b)[role];need(root and p and p.is_file() and p.resolve()==p and Path(root)in p.parents)
    if linked:
        expected=META[k][i][0] if k in META else next(x['sha'][i//2] for x in samples(b)if x['id']==k)
        need(sha(p)==expected)
    return p

