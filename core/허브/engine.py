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
    db,rules=director.context(brand_name,brief,settings)
    scale=min(1,1600/max(w,h))
    lab=np.zeros((round(h*scale),round(w*scale)),np.uint8)
    def attempt(i):
        sections=protect.masks(cfg,lab)
        if cfg['moves']:
            stub=types.SimpleNamespace(key=key,psd=f,jpg=f,info={'num':key},pose=wd/'unused',name=brand_name)
            liquid.generate(wd,stub,dict(area='arm',amount=90,ops=cfg['moves']),'m')
            args=read(wd/'ctrl'/(key+'.json'))
            protect.constrain(args,sections)
        else:args={'factor':0,'src':str(f),'w':cfg['w'],'h':cfg['h']}
        args.update(name=' · '.join(sections),detail=cfg['patches'],tones=cfg['tones'])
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
            bad=protect.inspect_protection(cfg,lab,old,new,sections,args['detail'])
            cfg['qa']=dict(error=round(float(np.abs(new-export).mean()),4),layers=len(structure),parts=list(sections),size=list(j.size),attempts=i+1)
        return compressed,jp,bad
    history=[];feedback='';images=[f]
    for i in range(2):
        progress('AI 사진 분석' if i==0 else 'AI 보정 재설계')
        plan=director.call(wd,images,rules+director.INSTRUCTIONS+feedback,director.PLAN,settings)
        cfg=director.prepare(plan,settings,db,w,h)
        ps,j,bad=attempt(i)
        progress('AI 전후 검수')
        prompt=rules+'\n사진 1은 입력, 사진 2는 Photoshop 결과입니다. 적용 내용 '+dump(cfg)+'''
두 사진 전체와 해당 부위를 비교하세요. 1차로 팔·승모근·몸선의 연속성, 자세와 원본 대비 실제 개선, 2차로 피부결·톤 경계·옷의 접힘·부자연스러운 번짐, 3차로 배경·장식·다른 신체의 변형 및 누락을 확인하세요. 불필요한 변형, 보정 누락, 끊긴 곡선이나 손상이 있으면 재작업, 안전한 수정이 어려우면 보류, 충분한 결과만 승인하세요. 이유와 미해결 사항을 구체적으로 적으세요.'''
        verdict=director.call(wd,[f,j],prompt,director.CHECK,settings)
        if bad:verdict.update(verdict='재작업',reason='보호 범위 또는 번짐 검사 실패 · '+', '.join(sorted(bad)))
        history.append(verdict)
        if verdict['verdict']=='승인':break
        if i==0 and verdict['verdict']=='재작업':
            images=[f,j]
            feedback='\n1번 입력을 기준으로 다시 설계하세요. 2번은 거절된 이전 결과입니다. 이전 지시와 검수 결과 '+dump([plan,verdict])
            continue
        cfg.update(moves=[],tones=[],patches=[],spots=[])
        cfg['alerts'].append('보류 · 입력 보존, 직접 검수 필요')
        ps,j,bad=attempt(2)
        need(not bad,'보호 영역 재확인 필요')
        break
    cfg['alerts']+=verdict['alerts']
    cfg['qa']['reviews']=history
    changed=bool(cfg['moves'] or cfg['patches'] or cfg['tones'])
    if not changed:cfg['alerts'].append('추가 수정 없음 · '+verdict['reason'][:180])
    cfg['memo']=settings['which']+' · 사례 '+str(len(cfg['refs']))+'개 · '+cfg['memo']+' / 전후 검수 '+verdict['verdict']+' · '+verdict['reason'][:350]
    return ps,j,cfg
