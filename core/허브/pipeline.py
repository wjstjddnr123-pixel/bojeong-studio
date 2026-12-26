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
    defaults.update(trap=b in (L,V),waist=b in (L,V),detail=b in (L,V))
    if q is not None:
        need(all(type(q[k])==type(v) and len(str(q[k]))<=1800 for k,v in defaults.items()))
        atomic(f,dump({k:q[k] for k in defaults}))
    return dict(**{**defaults,**read(f,{})},hot=str(base/'이보토'))
def path(name):
    need(dates.valid(name))
    return safe(WORK,brand(name)+'/작업/'+name)
REST={'답변 대기','준비','중단','대표 승인','최종 승인','검수 대기','오류','보관','완료'}
def save(a):
    if a['state'] in REST:a.update(autoResume=False,resumed=False)
    atomic(path(a['name'])/'작업.json',dump(a))
def validate_brand(a):
    b=a['brand']
    need(b==brand(a['name']),'브랜드와 작업 이름이 다릅니다.')
    require_source(b,(r.get(key) for r in a['rows'] for key in ('src','comparison')))

def get(name):
    a=read(path(name)/'작업.json');need(a and a['name']==name);validate_brand(a);return a
def snapshot(j):
    name=j['name']
    return dict(j,id=identity(j),running=name in active,removing=(path(name)/'삭제요청').exists(),done=name in srv.projects,rows=[{**{k:r[k]for k in ('n','k','stem','sample','src','g','group')},**({'result':dict({k:r['result'].get(k) for k in ('alerts','memo','tag','postReview')},inputOnly=r['result'].get('qa',{}).get('policy') in ('input-only-1','input-only-2'),verdict=(r['result'].get('qa',{}).get('reviews') or [{}])[-1].get('verdict'))} if 'result'in r else {})}for r in j['rows']])
def identity(a):
    return a.get('id') or hashlib.sha256(dump([a['name'],a['rows'][0]['signature']]).encode()).hexdigest()
def jobs(b,blocked=None):
    result=[]
    with lock:
        for z in sorted((WORK/b/'작업').glob('*/작업.json'),reverse=True):
            entry=read(z)
            if not entry:continue
            try:
                need(entry['brand']==b and entry['name']==norm(z.parent.name),'폴더 이름 불일치')
                validate_brand(entry)
            except ValueError as exc:
                if blocked is not None:blocked.append(dict(name=norm(z.parent.name),why=str(exc)))
                continue
            result.append(entry)
    return result
def create(q,b,attached=None):
    with lock:
        name=q['date']+'_'+b;dest=path(name)
        need(not (ROOT/name).exists() and not dest.exists(),'이미 있는 촬영일입니다. 날짜를 확인하세요.')
        f=Path(q['folder'].strip()).expanduser()
        need(f.is_absolute() and f.is_dir() and not f.is_symlink(),'이 Mac에 있는 폴더를 지정하세요.')
        f=f.resolve()
        need(f!=ROOT and f not in ROOT.parents and (CFG not in [f,*f.parents] or (attached is not None and f==attached.resolve() and attached.parent==WORK/b/"첨부입력")) and not any(z in [f,*f.parents] for z in srv.projects.values()),'별도 촬영본 폴더를 선택하세요.')
        import pairing
        previous=None if attached else pairing.locate(f)
        pair=q.get('base')=='original'
        if not attached and (f/'HTML/자료/psd.json').is_file():
            raise ValueError('촬영 전체 대신 보정최종본 폴더를 지정하면 1번 입력과 자동으로 짝을 맞춥니다.')
        if previous:
            need(q.get('base') in ('original','final'),'보정 완료 폴더입니다. 시작 단계를 선택하세요.')
            need(not q['raw'],'보정 완료 폴더는 이보토 완료본 모드에서 선택하세요.')
        else:need(not pair,'기존 완료본 폴더를 확인하세요.')
        require_source(b,[f])
        prefs=profile(b)
        need(q.get('ai') is True,'승인한 연결 AI로만 작업합니다. 사진 전송을 확인하세요.')
        if q.get('ai') is True:
            import assistant_ui
            which=q.get('which','codex');choice=q.get('choice',{})
            assistant_ui.options(which,choice)
            prefs.update(which=which,choice=choice)
        if b==L:prefs['curveMode']=True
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
        require_source(b,(row['src'] for row in rows))
        if pair:pairing.connect(previous,rows,b)
        a=dict(name=name,id=uuid.uuid4().hex,ask=q.get('ask') is True,paired=pair,brand=b,uploaded=bool(attached),mode='전체' if q['auto'] is True else '대표',raw=raw,ai=q['ai'] is True,settings=prefs,rows=rows,state='준비',error='',brief=str(q.get('brief',''))[:1500])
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
def link_result(folder,row,ext):
    source=safe(folder,'시안/'+row['k']+'/out.'+ext)
    need(source.is_file())
    dest=safe(folder,'진행검수/'+ext.upper())
    dest.mkdir(parents=True,exist_ok=True)
    label=row['k']+'_'+row['stem'][:65]+'.'+ext
    need(Path(label).name==label)
    entry=dest/label
    if not entry.is_symlink() and not entry.exists():
        entry.symlink_to(os.path.relpath(source,dest))

def stage(a,row,src):
    folder=path(a['name'])
    cache=safe(folder,'재개/'+row['k'])
    cache.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=cache,prefix='render-') as d:
        wd=Path(d)
        def progress(state):
            if (folder/'삭제요청').exists():raise ValueError('삭제 요청')
            with lock:a.update(current=row['stem'],state=state);save(a)
        settings=dict(a['settings'],_checkpoint=str(cache),_onlyOriginal=bool(a.get('paired')))
        ps,j,cfg=engine.process(src,a['brand'],wd,row['k'],a['ai'],(settings['guide']+'\n'+a['brief']).strip(),settings,progress)
        need(ps!=j and all(p.resolve().parent==wd.resolve() and not p.is_symlink() for p in (ps,j)),'렌더링 경로 오류')
        dest=folder/'시안'/row['k'];dest.mkdir(exist_ok=True,parents=True)
        clone(src,wd/'input.jpg')
        for p,n in [(ps,'out.psd'),(j,'out.jpg'),(wd/'input.jpg','input.jpg')]:os.replace(p,dest/n)
        with lock:row['result']=cfg;save(a)
        with mutex('진행검수'):
            for ext in ('jpg','psd'):link_result(folder,row,ext)
    shutil.rmtree(cache,ignore_errors=True)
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
        if a.get('paired'):s=s.replace('2 직전 완성본','2 기존 완료본').replace('직전 수정본','기존 완료본').replace('1 입력 기준','1 입력본')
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
    validate_brand(a)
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
            if row.get('comparison'):
                ref=Path(row['comparison'])
                need([ref.stat().st_size,ref.stat().st_mtime_ns]==row['refSignature'],'기존 완료본이 변경되었습니다.')
            for suf,src in [('a',orig),('p',Path(row['comparison']) if row.get('comparison') else base),('m',j)]:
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
        for entry in rows:entry['initialVersion']=entry['v']
        template(a,out,rows,meta,areas,questions)
        import csv
        with (out/'검수요약.csv').open('w',encoding='utf-8-sig',newline='') as fp:
            log=csv.writer(fp);log.writerow(['키','파일','확인','처리 내역','참조 사례'])
            for row,r in zip(a['rows'],rows):
                cfg=row['result']
                def plain(x):return "'"+x if x.startswith(('=','+','-','@')) else x
                log.writerow([r['k'],plain(r['num']),r['title'],plain(r['note']),' / '.join(i['id'] for i in cfg['refs'])])

        (out/'직전본/PSD').mkdir(parents=True)
        import revisions
        with revisions.lock,mutex('진행검수'),mutex('목록'):
            if (folder/'삭제요청').exists():raise ValueError('삭제 요청')
            pen=folder/'진행검수/펜기록.json'
            if pen.exists():clone(pen,out/'펜기록.json')
            need(not (ROOT/name).exists());os.rename(out,ROOT/name)
            srv.projects[name]=ROOT/name;srv.psds[name]=meta
    a['state']='검수 대기';save(a)
    for ext in ('JPG','PSD'):
        dest=folder/'진행검수'/ext
        if dest.is_dir() and not dest.is_symlink():
            for file in dest.iterdir():
                if file.is_symlink() and re.match(r'^[DF]\d+_',file.name):file.unlink()
    shutil.rmtree(folder/'시안',ignore_errors=True)

def run_group(a,signal):
    # Two independent model requests can overlap. The Photoshop document lock remains exclusive.
    from concurrent.futures import ThreadPoolExecutor,wait,FIRST_COMPLETED
    todo=iter(r for r in a['rows'] if 'result'not in r and (a['mode']!='대표' or r['sample']))
    stopping=lambda:signal.exists() or (signal.parent/'삭제요청').exists()
    with ThreadPoolExecutor(max_workers=2)as pool:
        pending=set()
        while True:
            while len(pending)<2 and not stopping():
                row=next(todo,None)
                if row is None:break
                pending.add(pool.submit(stage,a,row,feed(a,row)))
            if not pending:return not stopping()
            done,pending=wait(pending,return_when=FIRST_COMPLETED)
            for result in done:result.result()
def ask_first(a,signal):
    import director
    folder=signal.parent
    candidates=[r for r in a['rows'] if r['sample']]
    limit=3 if a.get('paired') else 6
    count=min(limit,len(candidates))
    chosen=[candidates[round(i*(len(candidates)-1)/max(1,count-1))] for i in range(count)]
    images=[]
    for r in chosen:
        while True:
            if signal.exists() or (folder/'삭제요청').exists():
                a.update(state='중단');save(a);return
            src=feed(a,r)
            if src:break
            a.update(state='이보토 대기');save(a);time.sleep(3)
        images.append(src)
    a.update(state='AI 상세 질문 준비',current='');save(a)
    opts=dict(a['settings'],_exclude=[sha(f) for f in images],_checkpoint=str(folder/'재개'/'questions'))
    rules=director.reference(a['brand'],opts['guide']+'\n'+a['brief'],opts)[1]
    prompt=rules+'\n대표 사진을 순서대로 검토하세요. '+'브랜드 기준과 이번 요청만으로 정할 수 없는 실제 보정 선택을 최대 10개로 나누어 구체적으로 질문하세요. 각 질문은 대표 사진 순번과 부위, 가능한 선택, 자연스러운 권장안을 담은 존댓말로 쓰세요. 배경 보호, 원단, 실루엣, 국소 명암, 예외를 확인하고 이미 정해진 사항이나 사진과 무관한 질문은 제외하세요. 모호한 부분이 없으면 빈 목록을 반환하세요.'
    with tempfile.TemporaryDirectory(dir=folder)as tmp:
        result=director.call(Path(tmp),images,prompt,director.obj(questions=director.arr(director.txt)),opts)
    questions=[x[:450]for x in result['questions'][:10] if x.strip()]
    if not questions:questions=['AI가 추가로 확인할 모호한 부분을 찾지 못했습니다. 이 촬영에만 적용할 예외가 있으신가요?']
    a.update(questions=questions,questionSamples=[r['stem'] for r in chosen],state='답변 대기')
    save(a)

def worker(a):
    name=a['name'];signal=path(name)/'일시정지'
    try:
        if a['state']=='발행':publish(a);return
        if a.get('ask') and not a.get('answers'):return ask_first(a,signal)
        if not a['raw'] and a['settings'].get('curveMode'):
            if not run_group(a,signal):
                a.update(state='중단');save(a);return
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
        if action=='answers':
            need(a['state']=='답변 대기' and q.get('id')==identity(a))
            answers=q['answers']
            need(type(answers)==list and len(answers)==len(a['questions']) and all(type(x)==str and 0<len(x.strip())<=600 for x in answers))
            a['answers']=answers
            a['brief']+='\n이번 프로젝트의 확인된 답변을 우선 적용하세요. 대표 사진 순서 '+dump(a['questionSamples'])+'\n'+dump(list(zip(a['questions'],answers)))
        elif action=='sample':
            need(a['state']=='대표 승인');a.update(mode='나머지')
        elif action=='publish':
            need(a['state']=='최종 승인');a.update(state='발행')
        else:need(action=='start' and a['state'] not in ('대표 승인','최종 승인','답변 대기'))
        if not a['ai'] and a['state']!='발행':
            import assistant_ui
            need(q and q.get('ai') is True,'기존 작업을 AI에 연결하려면 전송을 승인하세요.')
            assistant_ui.options(q['which'],q['choice'])
            a['settings'].update(which=q['which'],choice=q['choice']);a.update(ai=True)
        signal.unlink(missing_ok=True)
        if a['state']!='발행':a.update(state='시작 중')
        a.update(error='',autoResume=True,resumed=False);save(a);active.add(name)
        threading.Thread(target=worker,args=(a,),daemon=True).start()


def recover():
    with lock:
        for b in brands:
            for a in jobs(b):
                name=a['name']
                if not a.get('autoResume') or name in active or a['state'] in REST:continue
                if not a.get('ai') or a['settings'].get('which') not in ('codex','claude'):continue
                folder=path(name)
                if name in srv.projects:
                    a.update(state='검수 대기');save(a);continue
                if (folder/'일시정지').exists() or (folder/'삭제요청').exists():
                    a.update(state='중단');save(a);continue
                a.update(resumed=True,error='')
                save(a);active.add(name)
                threading.Thread(target=worker,args=(a,),daemon=True).start()

def trash(name,token):
    """Move only hub-managed jobs. Never remove inputs, reference data or unrelated folders."""
    with lock:
        import revisions
        need(not any(project==name for project,key in list(revisions.busy)),'검수 시안 생성 후 삭제할 수 있습니다.')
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
            for f in (safe(WORK,b+'/검수제안/'+name),safe(WORK,b+'/검수/'+name+'.json'),safe(CFG,'검수상태/'+name+'.json'),safe(WORK,b+'/상세작업/'+name)):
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

