import engine,threading,dates,review_server as srv
from library import *
from PIL import Image
from html import escape
lock=threading.RLock()
active=set()
def profile(b,q=None):
    need(b in brands)
    base=WORK/b
    for s in ('입력','출력'):(base/'이보토'/s).mkdir(parents=True,exist_ok=True)
    f=base/'환경.json'
    defaults=dict(preset='',auto=False,arm=True,detail=False,raw=False,guide=('어깨 끝 고정, 승모선만 완만하게. 베일·보석·벽·후면 확인.' if b==L else '자수와 배꼽을 보존하고 앉은 자세의 힙 확대 금지. 복부 명암이 끊기거나 옷이 휘지 않는지 확인.'))
    if b not in (L,V):defaults.update(guide="원본 색감과 배경을 유지하고 사진별로 필요한 부위만 조정합니다.")
    defaults.update(trap=b in (L,V),waist=b in (L,V))
    if q is not None:
        need(all(type(q[k])==type(v) and len(str(q[k]))<=1800 for k,v in defaults.items()))
        atomic(f,dump({k:q[k] for k in defaults}))
    return dict(**{**defaults,**read(f,{})},hot=str(base/'이보토'))
def path(name):
    need(dates.valid(name))
    return safe(WORK,brand(name)+'/작업/'+name)
def save(a):atomic(path(a['name'])/'작업.json',dump(a))
def get(name):
    a=read(path(name)/'작업.json');need(a and a['name']==name);return a
def snapshot(j):
    name=j['name']
    return dict(j,id=identity(j),running=name in active,removing=(path(name)/'삭제요청').exists(),done=name in srv.projects,rows=[{**{k:r[k]for k in ('n','k','stem','sample','src')},**({'result':{k:r['result'].get(k) for k in ('alerts','memo','tag')}} if 'result'in r else {})}for r in j['rows']])
def identity(a):
    return a.get('id') or hashlib.sha256(dump([a['name'],a['rows'][0]['signature']]).encode()).hexdigest()
def jobs(b):
    result=[]
    with lock:
        for z in sorted((WORK/b/'작업').glob('*/작업.json'),reverse=True):
            entry=read(z)
            if entry:result.append(entry)
    return result
def create(q,b,attached=None):
    with lock:
        name=q['date']+'_'+b;dest=path(name)
        need(not (ROOT/name).exists() and not dest.exists(),'이미 있는 촬영일입니다. 날짜를 확인하세요.')
        f=Path(q['folder'].strip()).expanduser()
        need(f.is_absolute() and f.is_dir() and not f.is_symlink(),'이 Mac에 있는 폴더를 지정하세요.')
        f=f.resolve()
        need(f!=ROOT and f not in ROOT.parents and (CFG not in [f,*f.parents] or (attached is not None and f==attached.resolve() and attached.parent==WORK/b/"첨부입력")) and not any(z in [f,*f.parents] for z in srv.projects.values()),'별도 촬영본 폴더를 선택하세요.')
        prefs=profile(b)
        need(q.get('ai') is True,'승인한 연결 AI로만 작업합니다. 사진 전송을 확인하세요.')
        if q.get('ai') is True:
            import assistant_ui
            which=q.get('which','codex');choice=q.get('choice',{})
            assistant_ui.options(which,choice)
            prefs.update(which=which,choice=choice)
        raw=q['raw'] is True
        if raw:need(prefs['preset'].strip() and q.get('confirm') is True,'이보토 프리셋과 자동 입출력 연결을 먼저 확인하세요.')
        ext=['.jpg','.jpeg']+(['.cr2','.cr3','.nef','.arw','.dng','.raf','.orf','.rw2','.tif','.tiff'] if raw else [])
        groups={};rows=[];seen=set()
        for z in sorted(f.rglob('*'),key=lambda p:norm(p).lower()):
            if z.suffix.lower() not in ext or not z.is_file() or z.resolve()!=z or any(x.startswith('.') for x in z.relative_to(f).parts):continue
            need(not re.search('[\x00-\x1f]',str(z)))
            label='대화첨부' if attached else (norm(z.parent.relative_to(f)) if z.parent!=f else norm(f.name))
            sample=label not in groups;g=groups.setdefault(label,str(len(groups)+1).zfill(2))
            n=str(len(rows)+1).zfill(4);k=('D' if b==L else 'F')+n
            stem=norm(z.stem)
            need((g,stem.lower())not in seen,'같은 이름의 RAW와 JPG가 섞여 있습니다. 한 종류만 선택하세요.')
            seen.add((g,stem.lower()))
            rows.append(dict(k=k,n=n,g=g,stem=stem,group=label,src=str(z),sample=sample,signature=[z.stat().st_size,z.stat().st_mtime_ns]))
        need(0<len(rows)<=3000,'지원하는 촬영본 또는 이보토 JPG 1~3,000장을 확인하세요.')
        a=dict(name=name,id=uuid.uuid4().hex,brand=b,uploaded=bool(attached),mode='전체' if q['auto'] is True else '대표',raw=raw,ai=q['ai'] is True,settings=prefs,rows=rows,state='준비',error='',brief=str(q.get('brief',''))[:1500])
        save(a)
        return a
def small(src,dst,px):
    dst.parent.mkdir(exist_ok=True,parents=True)
    with Image.open(src)as im:
        im.thumbnail((px,px));im.save(dst,quality=95,icc_profile=im.info.get('icc_profile'))
def feed(a,row):
    src=Path(row['src'])
    need([src.stat().st_size,src.stat().st_mtime_ns]==row['signature'],'입력 파일이 변경되었습니다. 확인이 필요합니다.')
    if not a['raw']:return src
    hot=Path(a['settings']['hot'])
    token=a['name'][:4]+'_'+row['k'];p=hot/'입력'/(token+src.suffix)
    targets=[hot/'출력'/(token+ext) for ext in ('.jpg','.jpeg')]
    if not row.get('sent'):
        need(not p.exists() and not any(z.exists()for z in targets),'이보토 입출력 폴더의 중복 이름을 확인하세요.')
        with tempfile.TemporaryDirectory(dir=WORK) as d:
            temp=Path(d)/p.name;clone(src,temp);os.rename(temp,p)
        row['sent']=True;save(a)
    for z in targets:
        if z.is_file() and not z.is_symlink() and time.time()-z.stat().st_mtime>3:return z
def stage(a,row,src):
    folder=path(a['name'])
    with tempfile.TemporaryDirectory(dir=folder) as d:
        wd=Path(d)
        def progress(state):
            if (folder/'삭제요청').exists():raise ValueError('삭제 요청')
            a.update(state=state);save(a)
        ps,j,cfg=engine.process(src,a['brand'],wd,row['k'],a['ai'],a['settings']['guide']+'\n'+a['brief'],a['settings'],progress)
        need(ps!=j and all(p.resolve().parent==wd.resolve() and not p.is_symlink() for p in (ps,j)),'렌더링 경로 오류')
        dest=folder/'시안'/row['k'];dest.mkdir(exist_ok=True,parents=True)
        clone(src,wd/'input.jpg')
        for p,n in [(ps,'out.psd'),(j,'out.jpg'),(wd/'input.jpg','input.jpg')]:os.replace(p,dest/n)
        row['result']=cfg;save(a)
def embedded_script(s):
    # Existing review pages also need to use the Mac bridge for annotation saves.
    return re.sub(r"location.protocol==='http:'\s*&&\s*location.hostname==='127.0.0.1'", "(location.protocol==='bojeong:' || (location.protocol==='http:' && location.hostname==='127.0.0.1'))",s)
def template(a,out,rows,meta,areas,questions):
    name=a['name'];b=a['brand'];slug=name[:4]+('L' if b==L else 'V' if b==V else b)
    data=out/'HTML/자료';view=data/'비교'
    old=H/'template'
    for f in ('portable.js','open-psd.js','review-flow.js','비교/index.html','비교/pen.js'):
        s=(old/f).read_text()
        if f=='portable.js':s='const initialMarks={};\nconst finalPaths='+dump(meta)+';\n'+s.split('\n',2)[2]
        if f=='비교/index.html':
            s=re.sub(r'const details=.*?;', 'const details={};',s,count=1)
            s=s.replace('19컷 목록',str(len(rows))+'컷 목록').replace('1 촬영본 · 3번','1 입력 기준').replace('1 촬영본','1 입력 기준').replace('3 새 보정본 _2','3 최종본').replace("t.num+'_2'","t.num").replace('원단 확대','중앙 확대').replace('비너스 목록',b+' 목록').replace('비너스　',b+'　').replace('비너스 1219',b+' 1219')
        if b not in (L,V):s=s.replace(b+' 목록','검수 목록').replace(b+'　','검수　')
        if b==L:s=s.replace('"F"+','"D"+').replace("const brand = 'F'","const brand = 'D'")
        s=s.replace('venus1219_2','venus1219_2-'+a.get('id','')).replace('venus-transfer-1219_2','venus-transfer-1219_2-'+a.get('id','')).replace('1219_비너스_2',name).replace('1219_2',slug).replace('1219-2',slug)
        atomic(data/f,s)
    atomic(data/'psd.json',dump(meta));atomic(data/'data.js','const photos='+dump(rows)+';')
    atomic(view/'items.js','const items='+dump(rows)+';')
    atomic(view/'areas.js','const areas='+dump(areas)+';')
    atomic(view/'suggest.js','const choices='+dump(questions)+',revised='+dump({r['n']:dict(title=r['title'],note=r['note'],pos=areas[r['n']]['boxes'][0][1:]) for r in rows})+';')
    links=''.join('<a href="'+r['url']+'"><img loading="lazy" width="180" src="자료/thumb/'+r['k']+'.jpg"><br>'+escape(r['num'])+'</a>' for r in rows)
    atomic(out/'HTML/검수.html','<!doctype html><meta charset=utf-8><style>body{background:#131819;color:white;font:15px system-ui}a{display:inline-block;color:white;margin:10px}</style><h1>'+name+'</h1>'+links)
def publish(a):
    name=a['name'];folder=path(name);rows=[];meta={};areas={};questions={}
    with tempfile.TemporaryDirectory(dir=folder) as d:
        out=Path(d)/name;view=out/'HTML/자료/비교'
        for row in a['rows']:
            k=row['k'];n=row['n'];cfg=row['result'];wd=folder/'시안'/k
            rel=Path(row['g']+'_'+('대화첨부' if a.get('uploaded') else row['group'].replace('/','_')))/row['stem']
            meta[k]='PSD/'+str(rel)+'.psd';j=out/'보정최종본'/(str(rel)+'.jpg')
            clone(wd/'out.psd',out/meta[k]);clone(wd/'out.jpg',j)
            small(j,view.parent/'thumb'/(k+'.jpg'),420)
            base=wd/'input.jpg';orig=base
            if a['raw'] and Path(row['src']).suffix.lower()in ('.jpg','.jpeg'):
                with Image.open(row['src']) as im:
                    if im.size==(cfg['w'],cfg['h']) and im.getexif().get(274,1)==1:orig=Path(row['src'])
            for suf,src in [('a',orig),('p',base),('m',j)]:
                file=n+'_'+suf+'.jpg'
                clone(src,view/'full'/file);small(src,view/'preview'/file,1800)
            w,h=cfg['w'],cfg['h'];title=cfg['tag']+' · '+('확인 요청' if cfg['alerts'] else '처리 완료')
            memo=' · '.join(filter(None,['1번 '+('이보토 입력' if orig==base else '촬영본'),*cfg['alerts'],cfg['memo'],'윤곽 '+(', '.join(cfg.get('qa',{}).get('parts',[])) or '유지')+' · 국소 보정 '+str(len(cfg['patches'])+len(cfg.get('tones',[])))+'곳']))
            pos=[w//2,h//2,1]
            spots=[[t,round(x*w),round(y*h),3.4] for t,x,y in cfg.get('spots',[])]
            areas[n]=dict(boxes=[['전체 구도',*pos],*spots,['중앙',w//2,h//2,3]],fabric=1+len(spots))
            if spots:pos=spots[0][1:]
            if cfg['alerts']:questions[n]=dict(id='q'+k,title=title,note=memo,pos=pos,options=['추가 수정','현재 유지','판단 보류'])
            rows.append(dict(k=k,n=n,g=row['g'],num=row['stem'],product=row['group'],v=int(time.time()*1000),version=3,w=w,h=h,title=title,note=memo,size=f'{w} × {h}',mk='fashion_'+row['g']+'_'+row['stem'],url='자료/비교/index.html?cut='+n+'&full=1',hub=True))
        template(a,out,rows,meta,areas,questions)
        import csv
        with (out/'검수요약.csv').open('w',encoding='utf-8-sig',newline='') as fp:
            log=csv.writer(fp);log.writerow(['키','파일','확인','처리 내역','참조 사례'])
            for row,r in zip(a['rows'],rows):
                cfg=row['result']
                def plain(x):return "'"+x if x.startswith(('=','+','-','@')) else x
                log.writerow([r['k'],plain(r['num']),r['title'],plain(r['note']),' / '.join(i['id'] for i in cfg['refs'])])

        (out/'직전본/PSD').mkdir(parents=True)
        with mutex('진행검수'),mutex('목록'):
            if (folder/'삭제요청').exists():raise ValueError('삭제 요청')
            pen=folder/'진행검수/펜기록.json'
            if pen.exists():clone(pen,out/'펜기록.json')
            need(not (ROOT/name).exists());os.rename(out,ROOT/name)
            srv.projects[name]=ROOT/name;srv.psds[name]=meta
    a['state']='검수 대기';save(a)
    shutil.rmtree(folder/'시안',ignore_errors=True)

def worker(a):
    name=a['name'];signal=path(name)/'일시정지'
    try:
        if a['state']=='발행':publish(a);return
        while True:
            pending=False
            for row in a['rows']:
                if signal.exists() or (path(name)/'삭제요청').exists():a.update(state='중단');save(a);return
                if 'result' in row or (a['mode']=='대표' and not row['sample']):continue
                a.update(current=row['stem'],state='준비 중');save(a)
                src=feed(a,row)
                if src is None:pending=True;continue
                a.update(state='AI 대기');save(a)
                stage(a,row,src)
            if not pending:break
            a.update(state='이보토 대기');save(a);time.sleep(5)
        if a['mode']=='대표':a.update(state='대표 승인')
        elif a['mode']=='전체':a.update(state='발행');save(a);publish(a)
        else:a.update(state='최종 승인')
        save(a)
    except Exception as e:
        import traceback
        traceback.print_exc()
        a.update(state='오류',error=str(e)[:500]);save(a)
    finally:
        with lock:
            active.discard(name)
            if (path(name)/'삭제요청').exists():trash(name,identity(a))
def advance(name,action,q=None):
    with lock:
        a=get(name);signal=path(name)/'일시정지'
        if action=='pause':
            need(name in active);atomic(signal,'stop');return
        need(name not in active and a['state'] not in ('완료','검수 대기') and not (ROOT/name).exists())
        if action=='hold':
            a.update(state='보관',prior=a['state']);save(a);return
        if action=='resume':
            need(a['state']=='보관');a.update(state=a['prior']);save(a);return
        if action=='sample':
            need(a['state']=='대표 승인');a.update(mode='나머지')
        elif action=='publish':
            need(a['state']=='최종 승인');a.update(state='발행')
        else:need(action=='start' and a['state'] not in ('대표 승인','최종 승인'))
        if not a['ai'] and a['state']!='발행':
            import assistant_ui
            need(q and q.get('ai') is True,'기존 작업을 AI에 연결하려면 전송을 승인하세요.')
            assistant_ui.options(q['which'],q['choice'])
            a['settings'].update(which=q['which'],choice=q['choice']);a.update(ai=True)
        signal.unlink(missing_ok=True);a.update(error='');save(a);active.add(name)
        threading.Thread(target=worker,args=(a,),daemon=True).start()


def trash(name,token):
    """Move only hub-managed jobs. Never remove inputs, reference data or unrelated folders."""
    with lock:
        folder=path(name);a=get(name)
        need(token==identity(a),'작업이 변경되었습니다. 목록을 새로 고쳐 주세요.')
        if name in active:
            atomic(folder/'삭제요청',token)
            return dict(waiting=True)
        with mutex('진행검수'),mutex('편집'),mutex('목록'),mutex('기록'):
            b=a['brand'];need(b==brand(name))
            target=safe(ROOT,'휴지통/'+name+'_'+time.strftime('%Y%m%d-%H%M%S')+'_'+uuid.uuid4().hex[:6])
            target.mkdir(parents=True)
            pairs=[]
            if name in srv.projects:
                day=safe(ROOT,name)
                need(a['state'] in ('검수 대기','완료','발행') and all(r.get('hub') for r in js(day/'HTML/자료/data.js')),'직접 가져온 프로젝트는 보호됩니다.')
                pairs.append((day,target/name))
            for f in (safe(WORK,b+'/검수/'+name+'.json'),safe(CFG,'검수상태/'+name+'.json'),safe(WORK,b+'/상세작업/'+name)):
                if f.exists():pairs.append((f,target/f.relative_to(ROOT)))
            pairs.append((folder,target/'작업'))
            moved=[]
            try:
                for src,dest in pairs:
                    dest.parent.mkdir(exist_ok=True,parents=True)
                    os.rename(src,dest);moved.append((src,dest))
            except Exception:
                for src,dest in reversed(moved):os.rename(dest,src)
                raise
            srv.projects.pop(name,None);srv.psds.pop(name,None)
            return dict(waiting=False)

