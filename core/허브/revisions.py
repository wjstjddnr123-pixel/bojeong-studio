"""Review suggestions. A proposed revision never replaces a job or a final until approved."""
from library import *
import pipeline as p, engine, assistant_ui, publish, threading, re, manual
from concurrent.futures import ThreadPoolExecutor

pool=ThreadPoolExecutor(max_workers=1,thread_name_prefix='studio-revision')
lock=threading.RLock()
busy={}
def root(n):
    need(p.dates.valid(n) or n=='1219_비너스_2')
    return safe(WORK,brand(n)+'/검수제안/'+n)
def directory(n,k):
    need(re.fullmatch('[DFB][0-9]{4,6}',k))
    return root(n)/k
def digest(value):return hashlib.sha256(dump(value).encode()).hexdigest()
def data(n):
    published=n in p.srv.projects
    a={} if n=='1219_비너스_2' else read(p.path(n)/'작업.json',{})
    if a:p.validate_brand(a)
    src={r['k']:r for r in a.get('rows',[]) if r.get('result')}
    need(published or a,'등록된 프로젝트를 선택하세요.')
    day=p.srv.projects[n] if published else p.path(n)/'진행검수'
    records=read(day/'펜기록.json',{}).get('cuts',{})
    flags=read(root(n)/'표시.json',{})
    result={}
    for row in (js(day/'HTML/자료/data.js') if published else src.values()):
        k=row['k'];r=src.get(k,{})
        cfg=r.get('result',{})
        qa=cfg.get('qa',{});reviews=qa.get('reviews')or[]
        last=reviews[-1]if reviews else {}
        edited=published and (not r or row.get('v')!=row.get('initialVersion'))
        stamp=digest([a.get('id'),k,row.get('v') if edited else [qa.get('outputHash'),cfg.get('memo'),r.get('signature'),cfg.get('revision')],edited])
        mark=records.get(row.get('mk')or 'fashion_'+row.get('g','')+'_'+row.get('stem',''),{})
        memo=mark.get('memo','')
        info=read(directory(n,k)/'state.json',{})
        if info.get('stamp')!=stamp:info={}
        if info.get('status') in ('작업 중','대기') and (n,k)not in busy:info.update(status='중단',error='앱을 닫아 중단됐습니다. 다시 적용할 수 있습니다.')
        warning=cfg.get('postReview') or (last.get('reason') if last.get('verdict') in ('보류','재작업') else '')
        alerts=cfg.get('alerts') or []
        if not warning and not last and alerts:
            warning=next((s for s in alerts if re.search('재검|확인 필요|보류|손상|오류|실패|재작업',s)),'')
        if not warning and published and not r and ('확인 요청' in row.get('title','') or '재검 필요' in row.get('title','')):
            warning=row.get('note') or row['title']
        if edited and r and row.get('initialVersion'):warning=''
        if info.get('status')=='반영됨':warning=''
        flagged=flags.get(k,{}).get('stamp')==stamp and flags[k]['value']
        text=' · '.join(dict.fromkeys(s for s in (memo,warning) if s))
        if not text and flagged:text='직접 재검 표시한 컷입니다.'
        if not text and mark.get('strokes'):text='펜 표시가 남아 있습니다.'
        needReview=bool(warning or flagged or (info.get('status') in ('실패','중단')))
        if flags.get(k,{}).get('stamp')==stamp and not flagged:needReview=False
        if info.get('status')=='승인 대기':needReview=False

        parts=list(dict.fromkeys(qa.get('parts',[])))
        if edited or info.get('status')=='반영됨':
            parts=info.get('parts',[])
            last={};cfg={}
        bounds=[]
        if mark.get('w') and mark.get('h'):
            for box in mark.get('bounds',[])[:6]:
                bounds.append([round(100*u/v,1) for u,v in zip(box,[mark['w'],mark['h']]*2)])
        result[k]=dict(bounds=bounds,stamp=stamp,issue=text[:520],parts=parts[:12],status=info.get('status',''),version=info.get('version',''),
                       error=info.get('error',''),note=info.get('note',''),progress=info.get('progress',''),needed=needReview,
                       locked=(n=='1219_비너스' and k=='F0606'),ink=bool(mark.get('strokes')),memo=memo,
                       evidence=(info.get('summary') or last.get('reason') or cfg.get('memo')or row.get('note',''))[:650],
                       busy=(n,k) in busy)
    return result

def recover():
    # Called with the app's exclusive workspace lock before resuming jobs.
    for directory in WORK.glob('*/검수제안/*/*'):
        if not directory.is_dir() or not re.fullmatch('[DFB][0-9]{4,6}',directory.name):continue
        safe(WORK,directory.relative_to(WORK))
        work=directory/'commit'
        if work.is_dir() and not work.is_symlink():publish.recover(work)
        for tmp in directory.glob('render-*'):
            if tmp.is_dir() and not tmp.is_symlink():shutil.rmtree(tmp,ignore_errors=True)

def state(n,k,**params):atomic(directory(n,k)/'state.json',dump(params))
def source(n,k):
    if n in p.srv.projects:
        c=Cut(n,k)
        need(not c.locked and c.image('a').is_file(),'입력본을 확인하세요.')
        return c.image('a'),c.jpg,c.psd
    folder=p.path(n)/'시안'/k
    return tuple(folder/f for f in ('input.jpg','out.jpg','out.psd'))

def generate(n,k,opt,item):
    token=item['stamp'];note=item['note']
    try:
        dest=directory(n,k)
        def step(t):
            state(n,k,stamp=token,status='작업 중',note=note,progress=t[:90])
        step('입력 확인')
        with tempfile.TemporaryDirectory(dir=dest,prefix='render-')as wd:
            w=Path(wd);f=w/'input.jpg'
            with lock:
                need(data(n)[k]['stamp']==token,'작업 중 사진이 변경되었습니다.')
                original,old,prior=source(n,k)
                hashes=[sha(x)for x in (original,old,prior)]
                clone(original,f)
            brief=opt['guide']+'\n'+opt.get('request','')+'\n사용자가 승인한 재검 제안입니다. 다음 지침을 입력 사진에서 확인하고 필요한 부분만 다시 설계하세요. 해당 브랜드의 다른 보정 기준도 유지하세요.\n'+note
            ps,j,cfg=engine.process(f,brand(n),w,k,True,brief,dict(opt,_onlyOriginal=True,_exclude=[hashes[0]]),step)
            cfg.setdefault('qa',{})['outputHash']=sha(j)
            need(cfg.get('qa',{}).get('error',999)<1.5,'JPG와 PSD를 확인하세요.')
            need(sha(j)!=hashes[1],'현재 사진과 같은 결과입니다. 지침을 수정하세요.')
            need(not any(x.get('damage') for x in cfg['qa'].get('reviews',[])[-1:]),'보호 영역에 문제가 있습니다. 지침을 수정하세요.')
            with lock:
                need(data(n)[k]['stamp']==token and hashes==[sha(x)for x in source(n,k)],'작업 중 기준본이 바뀌었습니다.')
                for a,name in [(ps,'proposed.psd'),(j,'proposed.jpg')]:os.replace(a,dest/name)
                state(n,k,status='승인 대기',stamp=token,hashes=hashes,version=sha(dest/'proposed.jpg'),psd=sha(dest/'proposed.psd'),note=note,cfg=cfg)
    except Exception as e:
        state(n,k,stamp=token,status='실패',note=note,error=str(e)[:270] or '재시도가 필요합니다.')
    finally:
        with lock:busy.pop((n,k),None)

def approve(n,k,rec):
    dest=directory(n,k);ps=dest/'proposed.psd';jpg=dest/'proposed.jpg'
    def verify():
        need(rec['hashes']==[sha(z)for z in source(n,k)] and sha(ps)==rec['psd'] and sha(jpg)==rec['version'],'기준본이나 시안이 달라졌습니다.')
    verify()
    cfg=rec['cfg']
    if n in p.srv.projects:
        c=Cut(n,k)
        need(not manual.stagefile(c).exists(),'Photoshop 상세 작업을 먼저 마무리하세요.')
        with publish.session(c)as work:
            stamp=c.signature();verify()
            publish.publish(c,work,ps,jpg,stamp,'검수 제안 승인 · '+rec['note'][:230])
    else:
        need(n not in p.active,'진행 중인 작업을 일시정지하거나 완료한 뒤 승인하세요.')
        a=p.get(n);r=next(x for x in a['rows'] if x['k']==k)
        cfg['memo']='검수 제안 승인 · '+rec['note'][:240]
        cfg['revision']=rec['version']
        r['result']=cfg
        base=p.path(n);orig,old,prior=source(n,k)
        with mutex('진행검수'):
            work=dest/'commit';work.mkdir(exist_ok=True)
            publish.recover(work)
            shutil.rmtree(work);work.mkdir()
            back=base/'직전본'
            # The archive and job record are committed in the same journal.
            atomic(work/'job',dump(a));atomic(work/'stamp',dump(dict(sha=rec['hashes'][1])))
            changes={back/'JPG'/k/'out.jpg':old,back/'PSD'/k/'out.psd':prior,back/'PSD'/k/'out.json':work/'stamp',
                     old:jpg,prior:ps,base/'작업.json':work/'job'}
            publish.transaction(work,changes,verify)
            shutil.rmtree(work,ignore_errors=True)
            (base/'진행검수/count').unlink(missing_ok=True)
    state(n,k,stamp=data(n)[k]['stamp'],status='반영됨',note=rec['note'],summary='승인 후 반영했습니다. '+rec['note'],parts=cfg['qa'].get('parts',[]))
    ps.unlink(missing_ok=True);jpg.unlink(missing_ok=True)
def route(q):
    n=q['project'];op=q['op']
    with p.lock,lock:
        rows=data(n)
        if op=='recheck-list':return rows
        if op=='recheck-start':
            need(type(q.get('bulk'))is bool)
            chosen=q['items'];need(q.get('consent') is True and 1<=len(chosen)<=3000)
            need(len({x['key']for x in chosen})==len(chosen))
            which=q['which'];choice=q.get('choice',{})
            assistant_ui.options(which,choice)
            opt=dict(p.profile(brand(n)),which=which,choice=choice,curveMode=True)
            if n!='1219_비너스_2':
                job=read(p.path(n)/'작업.json',{})
                opt['request']=job.get('brief','')
            for entry in chosen:
                k=entry['key'];r=rows.get(k)
                need(r and not r['locked'] and not r['busy'] and entry['stamp']==r['stamp'] and r['status']!='승인 대기','다른 작업이 진행 중이거나 확인할 시안이 있습니다.')
                need(type(entry['note'])is str and 0<len(entry['note'].strip())<=1000)
                if q.get('bulk'):need(r['needed'],'재검 대상이 변경되었습니다.')
            for entry in chosen:
                k=entry['key'];busy[n,k]=True
                state(n,k,stamp=entry['stamp'],status='대기',note=entry['note'])
                pool.submit(generate,n,k,dict(opt),entry)
            return len(chosen)
        k=q['key'];r=rows.get(k)
        need(r and not r['busy'] and q['stamp']==r['stamp'],'작업 정보가 변경됐습니다. 다시 확인하세요.')
        if op=='recheck-flag':
            f=root(n)/'표시.json';flags=read(f,{})
            flags[k]=dict(stamp=r['stamp'],value=q.get('value') is True)
            atomic(f,dump(flags));return True
        need(op in ('recheck-approve','recheck-reject') and r['status']=='승인 대기' and q['version']==r['version'])
        rec=read(directory(n,k)/'state.json')
        if op=='recheck-approve':
            need(q.get('approve') is True);approve(n,k,rec)
        else:
            state(n,k,status='중단',stamp=r['stamp'],note=rec['note'],error='시안을 제외했습니다.')
            for f in ('proposed.jpg','proposed.psd'):(directory(n,k)/f).unlink(missing_ok=True)
        return True

def image(name,key,version):
    with lock:
        meta=read(directory(name,key)/'state.json',{})
        need(meta.get('status')=='승인 대기' and meta['version']==version)
        return directory(name,key)/'proposed.jpg'
