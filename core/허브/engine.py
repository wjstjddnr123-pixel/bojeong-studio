"""Model-directed Photoshop rendering. probe() is for offline legacy dataset conversion only."""
from library import *
from PIL import Image
from console_ui import client
import liquid,math,types
from publish import node,inspect
from functools import lru_cache
@lru_cache(1)
def models():
    sys.path.insert(0,str(H.parent/'tools'))
    import body_parts as bp
    return bp,bp.load_models()
def probe(f):
    from PIL import ImageOps
    with Image.open(f)as im:
        need(im.format=='JPEG' and im.mode=='RGB' and im.getexif().get(274,1)==1,'정방향 RGB JPG로 보내 주세요.')
        W,H=im.size
        need(500<=min(W,H) and max(W,H)<=15000 and W*H<100000000,'해상도 확인 필요')
    b=cv.imdecode(np.fromfile(f,np.uint8),cv.IMREAD_REDUCED_COLOR_2)
    sc=min(1,1200/max(b.shape));b=cv.resize(b,None,fx=sc,fy=sc,interpolation=cv.INTER_AREA)
    h,w=b.shape[:2];bp,(pose,seg)=models()
    person=bp.segment(seg,b,(0,0,w,h));hits=pose.detect(bp.mp_image(b)).pose_landmarks
    lm=np.array([[p.x*w,p.y*h,p.visibility] for p in hits[0]]) if hits else None
    tag='판단 보류'
    if lm is not None:
        sh=np.linalg.norm(lm[11,:2]-lm[12,:2]);dist=np.linalg.norm(lm[11:13,:2].mean(0)-lm[23:25,:2].mean(0))
        tag='측면' if sh<dist*.44 else ('후면' if lm[11,0]<lm[12,0] else '정면')
        if min(lm[23:27,2])>.5 and abs(lm[23:25,1].mean()-lm[25:27,1].mean())<dist*.38:tag='앉은 자세 후보'
    return W,H,b,person,lm,tag
def render(folder,key,params):
    ctrl=folder/'ctrl';ctrl.mkdir(exist_ok=True)
    (ctrl/(key+'.json')).write_text(dump(params))
    code='var detailFolder='+dump(str(folder))+',detailCuts='+dump([key])+';$.evalFile(File('+dump(str(H/'detail.jsx'))+'));'
    cmd='with timeout of 240 seconds\ntell application id "com.adobe.Photoshop" to do javascript '+dump(code)+'\nend timeout'
    p=subprocess.run(['/usr/bin/osascript','-e',cmd],text=True,capture_output=True,timeout=255)
    need(p.returncode==0 and key+' OK' in p.stdout,'Photoshop · '+(p.stderr or p.stdout or '작업 파일과 자동화 권한 확인')[:240])
def process(f,brand_name,wd,key,ai,brief,settings=None,progress=lambda stage:None):
    import director,protect
    need(ai and settings and settings.get('which') in ('codex','claude'),'AI 분석 승인이 필요합니다.')
    with Image.open(f) as im:
        w,h=im.size
        need(im.format=='JPEG' and im.mode=='RGB' and im.getexif().get(274,1)==1 and 500<=min(w,h) and max(w,h)<=15000 and w*h<100000000,'정방향 RGB JPG 및 해상도를 확인하세요.')
    import curves,repair
    started=time.monotonic()
    timing={}
    paired=settings.get('_comparison')
    if paired:
        paired=Path(paired)
        with Image.open(paired)as reference:need(reference.size==(w,h),'비교본 해상도를 확인하세요.')
    compact=brand_name==L and settings.get('curveMode',False)
    db,rules,review_rules=director.reference(brand_name,brief,dict(settings,curveMode=compact))
    training_id=hashlib.sha256(rules.encode()).hexdigest()
    if paired:
        rules+='\n첫 사진은 실제 입력, 둘째 사진은 같은 컷의 기존 완성본입니다. 두 사진의 어깨, 팔, 허리, 피부, 드레스와 배경을 직접 대조해 입력에서 완성본까지의 차이만 보정하세요. 기존 완성본의 문제는 재현하지 마세요. 추가 사진은 재검 대상입니다.'
    def timed(tag,fn,*args):
        t=time.monotonic()
        result=fn(*args)
        timing[tag]=round(timing.get(tag,0)+time.monotonic()-t,2)
        return result
    scale=min(1,1600/max(w,h))
    lab=np.zeros((round(h*scale),round(w*scale)),np.uint8)
    def attempt(i):
        return render_plan(f,brand_name,wd,key,cfg,lab,progress,i)
    history=[];feedback='';originals=[f,paired] if paired else [f];images=originals
    amended=None
    for i in range(2):
        progress('AI 사진 분석' if i==0 else 'AI 보정 재설계')
        plan=amended or timed('analysis',director.call,wd,images,rules+(curves.instructions if compact else director.INSTRUCTIONS)+feedback,curves.plan if compact else director.PLAN,settings)
        try:
            cfg=(curves.interpret if compact else director.prepare)(plan,settings,db,w,h)
        except ValueError as exc:
            if not compact:raise
            if i:raise
            feedback='\n이전 응답의 보호 영역 형식이 잘못되었습니다. 모든 다각형을 4~12점의 짝수 길이 숫자 배열로 다시 지정하세요. '+str(exc)
            continue
        if compact and paired:
            cfg['referenceCurve']=repair.calibration(f,paired)
            repair.protect_subject(cfg)
        ps,j,bad=timed('photoshop',attempt,i)
        progress('AI 전후 검수')
        prompt=review_rules+'\n사진 1은 입력, 사진 2는 새 Photoshop 결과입니다. '+('사진 3은 같은 컷의 기존 완성본입니다. 1→3과 1→2를 대조해 미흡한 부위와 원본 대비 어긋난 요소를 구분하세요. ' if paired else '')+'적용 내용 '+dump({k:cfg[k]for k in ('tag','memo','refs','alerts','spots')})+'''
두 사진 전체와 해당 부위를 비교하세요. 1차로 팔·승모근·몸선의 연속성, 자세와 원본 대비 실제 개선, 2차로 피부결·톤 경계·옷의 접힘·부자연스러운 번짐, 3차로 배경·장식·다른 신체의 변형 및 누락을 확인하세요. 불필요한 변형, 보정 누락, 끊긴 곡선이나 손상이 있으면 재작업, 안전한 수정이 어려우면 보류, 충분한 결과만 승인하세요. 이유와 미해결 사항을 구체적으로 적으세요.'''
        if compact:
            prompt+=curves.review+'\n'+curves.instructions+'\n검수할 곡선 '+dump(plan['curves'])
        if compact and paired:
            verdict=timed('review',repair.judge,wd,f,j,paired,cfg,review_rules,settings)
            if verdict['unsafeParts'] or verdict['unsafeCeiling']:verdict.update(damage=True)
        else:verdict=timed('review',director.call,wd,[f,j]+([paired] if paired else []),prompt,curves.check if compact else director.CHECK,settings)
        if bad:verdict.update(verdict='재작업',reason='보호 범위 또는 번짐 검사 실패 · '+', '.join(sorted(bad)))
        history.append(verdict)
        if verdict['verdict']=='승인' and verdict.get('damage'):verdict['verdict']='재작업'
        if verdict['verdict']=='승인':break
        if compact and paired:
            if bad or verdict['damage'] or verdict['verdict']=='보류':
                names=set(verdict['unsafeParts']) & repair.parts(cfg)
                boxes=set(verdict['unsafeCeiling']) & set(range(len(cfg['ceiling'])))
                if bad or not (names or boxes):
                    cfg.update(moves=[],tones=[],patches=[],spots=[],ceiling=[],healing=[])
                else:
                    repair.reject_regions(cfg,{'moves':[]},names,boxes)
                ps,j,bad=timed('photoshop',attempt,2)
                need(not bad,'보호 영역 재확인 필요')
            if i==0 and verdict['verdict']=='재작업':
                sub=wd/'자동재검'
                sub.mkdir()
                cfg['qa'].update(reviews=history,comparison=True,method='곡선')
                pp,jj,cfg=timed('repair',repair.retry,f,j,paired,cfg,sub,key,settings,brief,progress)
                if pp:
                    ps=pp.replace(wd/'improved.psd')
                    j=jj.replace(wd/'improved.jpg')
                final=wd/'저장검수'
                final.mkdir()
                refined=None
                if not pp:
                    refined=timed('safety',repair.safeguard,f,j,paired,cfg,final,key,settings,brief,progress)
                elif cfg['qa']['reviews'][-1]['verdict']=='재작업':
                    refined=timed('detail',repair.finish,f,j,paired,cfg,final,key,settings,brief,progress)
                if refined:
                    pp,jj,cfg=refined
                    ps=pp.replace(wd/'final.psd')
                    j=jj.replace(wd/'final.jpg')
                history=cfg['qa']['reviews']
                verdict=history[-1]
            break
        if i==0 and verdict['verdict']=='재작업':
            if compact and not bad:
                amended=curves.change_plan(plan,verdict)
            images=originals+[j]
            feedback='\n1번 입력을 기준으로 다시 설계하세요. 마지막 사진은 거절된 이전 결과입니다. 이전 지시와 검수 결과 '+dump([plan,verdict])
            continue
        if compact and not bad and verdict['verdict']=='재작업' and not verdict['damage']:
            cfg['alerts'].append('부분 보정 · 추가 확인 요청 · '+verdict['reason'][:220])
            break
        cfg.update(moves=[],tones=[],patches=[],spots=[],ceiling=[],healing=[])
        cfg['alerts'].append('보류 · 입력 보존, 직접 검수 필요')
        ps,j,bad=timed('photoshop',attempt,2)
        need(not bad,'보호 영역 재확인 필요')
        break
    if compact and paired:
        import copy
        if 'metrics' not in cfg['qa']:cfg['qa']['metrics']=repair.measure(f,paired,f,j)
        metrics=cfg['qa']['metrics']
        if repair.regressed(dict(before=metrics['input'],after=metrics['after'])):
            saved=copy.deepcopy(cfg['qa'])
            cfg.update(moves=[],tones=[],patches=[],spots=[],ceiling=[],healing=[])
            ps,j,bad=timed('photoshop',attempt,4)
            need(not bad,'보호 영역 재확인 필요')
            if 'repair' in saved:cfg['qa']['repair']=dict(saved['repair'],used=False)
            metrics=cfg['qa']['metrics']=repair.measure(f,paired,f,j)
            verdict=dict(verdict,verdict='보류',reason='입력보다 기준 오차가 증가해 윤곽 변경을 보류했습니다.')
            history.append(verdict)
        if verdict['verdict']!='승인':cfg['alerts'].append('추가 확인 · '+verdict['reason'][:220])
        cfg['memo']+=' / 기준본 대비 RGB 평균 절대오차 %.3f%%'%metrics['after']['frame']
    cfg['alerts']=list(dict.fromkeys(cfg['alerts']+verdict['alerts']))
    timing['total']=round(time.monotonic()-started,2)
    cfg['qa'].update(guideHash=training_id,caseCount=len(db),reviews=history,seconds=timing,comparison=bool(paired),method='곡선' if compact else '브러시')
    changed=bool(cfg['moves'] or cfg['patches'] or cfg['tones'] or cfg.get('ceiling') or cfg.get('referenceCurve') or cfg.get('healing'))
    if not changed:cfg['alerts'].append('추가 수정 없음 · '+verdict['reason'][:180])
    cfg['memo']=settings['which']+' · 사례 '+str(len(cfg['refs']))+'개 · '+cfg['memo']+' / 전후 검수 '+verdict['verdict']+' · '+verdict['reason'][:350]
    return ps,j,cfg

def render_plan(f,brand_name,wd,key,cfg,lab,progress,i):
    import protect
    sections=protect.masks(cfg,lab)
    if cfg['moves']:
        stub=types.SimpleNamespace(key=key,psd=f,jpg=f,info={'num':key},pose=wd/'unused',name=brand_name)
        liquid.generate(wd,stub,dict(area='arm',amount=90,ops=cfg['moves']),'m')
        args=read(wd/'ctrl'/(key+'.json'))
        protect.constrain(args,sections)
    else:args={'factor':0,'src':str(f),'w':cfg['w'],'h':cfg['h']}
    args.update(name=' · '.join(sections),healing=cfg.get('healing',[]),detail=cfg['patches'],tones=cfg['tones'],ceiling=cfg.get('ceiling',[]))
    if cfg.get('referenceCurve'):
        args.update(referenceCurve=cfg['referenceCurve'],spatial=str(wd/f'pre-tone{i}.png'))
    pd=wd/f'result{i}.psd';jp=wd/f'result{i}.jpg'
    args.update(psd=str(pd),jpg=str(jp),baseline=str(wd/'decoded.png'))
    progress('Photoshop 적용')
    with mutex('허브포토샵'):
        progress('Photoshop 렌더링')
        render(wd,key,args)
    compressed=wd/f'compressed{i}.psd'
    node(SUP/('opt-'+('venus-retouch' if brand_name!=L else 'louie-angel-retouch')+'.cjs'),pd,compressed)
    structure=inspect(compressed)['layers']
    need(structure[0][0].startswith('원본')and structure[-1][:2]==['보정',2],'레이어 폴더를 확인하세요.')
    with Image.open(compressed) as ps, Image.open(jp)as j,Image.open(f) as before:
        need(ps.size==j.size==before.size and ps.info.get('icc_profile')==j.info.get('icc_profile'),'색상 또는 크기 불일치')
        if before.info.get('icc_profile'):need(j.info.get('icc_profile')==before.info['icc_profile'],'원본 ICC와 다릅니다.')
        sz=(lab.shape[1],lab.shape[0])
        with Image.open(args['baseline']) as decoded:
            old,new,export=[np.asarray(img.convert('RGB').resize(sz),dtype='float32') for img in (decoded,ps,j)]
        need(np.abs(new-export).mean()<1.6,'PSD와 JPG 결과가 다릅니다.')
        spatial=new
        if args.get('spatial'):
            with Image.open(args['spatial']) as im:
                spatial=np.asarray(im.convert('RGB').resize(sz),dtype='float32')
            need(np.abs(new-spatial).max()<=16,'기준 밝기 범위를 벗어났습니다.')
        bad=protect.inspect_protection(cfg,lab,old,spatial,sections,args['detail'])
        cfg['qa']=dict(error=round(float(np.abs(new-export).mean()),4),layers=len(structure),parts=list(sections),size=list(j.size),attempts=i+1)
    return compressed,jp,bad
