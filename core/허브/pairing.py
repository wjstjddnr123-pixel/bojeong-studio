"""Match previously exported projects only by their own PSD manifest and exact relative JPG paths."""
from library import *
from PIL import Image

def locate(folder):
    return next((x for x in [folder,*folder.parents] if norm(x.name)=='보정최종본'),None)

def connect(base,rows,b):
    day=base.parent
    need(brand(norm(day.name))==b,'선택한 완료본과 현재 브랜드가 다릅니다.')
    data=safe(day,'HTML/자료')
    files=read(safe(data,'psd.json'),{})
    need(files and (data/'data.js').is_file(),'기존 검수 폴더와 원본 연결을 확인하세요.')
    ids={}
    for k,v in files.items():
        rel=Path(v)
        if rel.is_absolute() or '..'in rel.parts or rel.parts[0]!='PSD':continue
        name=norm(rel.relative_to('PSD').with_suffix('.jpg'))
        need(name not in ids,'중복되는 파일이 있습니다.')
        ids[name]=k
    info={r['k']:r for r in js(safe(data,'data.js'))}
    for row in rows:
        target=Path(row['src']);key=ids.get(norm(target.relative_to(base)))
        need(key in info and re.fullmatch('[DF][0-9]+',key),'기존 검수 번호를 확인할 수 없습니다. '+row['stem'])
        a=info[key];n=a['n']
        need(n==key[1:])
        original=safe(data,'비교/full/'+n+'_a.jpg')
        need(original.is_file(),'1번 입력을 찾지 못했습니다. '+row['stem'])
        with Image.open(original) as im,Image.open(target)as ref:
            need(im.size==ref.size and im.getexif().get(274,1)==1,'입력과 기존 완료본의 해상도가 다릅니다. '+row['stem'])
        row.update(src=str(original),signature=[original.stat().st_size,original.stat().st_mtime_ns],
                   comparison=str(target),refSignature=row['signature'],sourceKey=key,
                   feedback='기존 검수 기록 · '+str(a.get('title',''))[:100]+' '+str(a.get('note',''))[:350])


def intake(q):
    """Inspect only a user-selected folder's names and types. No provider or photo reads here."""
    from urllib.parse import urlsplit,unquote
    from brands import listing
    src=str(q.get('folder')or'').strip().strip('"\'').replace('\\ ',' ')
    if src.startswith('file:'):
        url=urlsplit(src)
        need(url.scheme=='file' and url.netloc in ('','localhost'),'이 Mac에서 열 수 있는 폴더 링크를 붙여 넣으세요.')
        src=unquote(url.path)
    candidates=[];note=''
    jpg=raw=0;paired=False
    if src:
        folder=Path(src).expanduser()
        if not folder.is_dir():
            split=re.fullmatch(r'(.+?)\s+((?:보정|작업|시작|진행|돌려|다시|수정|해줘|부탁|해주세요|학습).*)',src)
            if split and Path(split[1]).expanduser().is_dir():
                folder=Path(split[1]).expanduser();note=split[2]
        need(folder.is_absolute() and folder.is_dir() and not folder.is_symlink(),'폴더를 찾을 수 없습니다. 경로와 요청을 다른 줄에 넣어 주세요.')
        folder=folder.resolve()
        if (folder/'HTML/자료/psd.json').is_file() and (folder/'보정최종본').is_dir():folder=folder/'보정최종본'
        need(folder!=ROOT and folder not in ROOT.parents and CFG not in [folder,*folder.parents] and folder!=Path.home(),'사진이 있는 하위 폴더를 선택하세요.')
        paired=bool(locate(folder));src=str(folder)
        for z in folder.rglob('*'):
            if z.is_symlink() or not z.is_file() or any(x.startswith('.') for x in z.relative_to(folder).parts):continue
            ext=z.suffix.lower()
            if ext in ('.jpg','.jpeg'):jpg+=1
            elif ext in ('.cr2','.cr3','.nef','.arw','.dng','.raf','.orf','.rw2','.tif','.tiff'):raw+=1
            else:continue
            candidates.append(str(z.relative_to(folder)))
            need(len(candidates)<=3000,'하위 촬영 폴더 하나를 선택하세요. 한 작업은 최대 3,000장입니다.')
    else:
        candidates=q.get('names',[])[:8];jpg=len(candidates)
    need(candidates,'보정할 사진이나 폴더를 추가하세요.')
    compact=lambda t:re.sub(r'[\s._-]','',norm(t).casefold())
    items=[x for x in listing() if not x['hidden']]
    aliases={L:['louieangel','louisangel'],V:['venus']}
    def match(s):
        s=compact(s)
        return {x['id'] for x in items if any(compact(k) in s for k in [x['name'],x['id'],*aliases.get(x['id'],[])])}
    hits=match(src)
    for z in candidates:hits.update(match(z))
    if not hits:hits=match(q.get('brief',''))
    day=''
    for token in reversed(re.findall(r'(?<!\d)(?:\d{4}|\d{2})?(\d{4})(?!\d)',src)):
        try:datetime.datetime.strptime('2000'+token,'%Y%m%d')
        except ValueError:continue
        day=token;break
    return dict(folder=src,note=note,detected=next(iter(hits)) if len(hits)==1 else '',mixed=len(hits)>1,jpg=jpg,raw=raw,paired=paired,date=day)
