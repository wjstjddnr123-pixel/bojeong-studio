"""Second pass for same-shot, paired Louie reviews. Reference pixels never enter Photoshop."""
import copy, time
from library import *
from PIL import Image
import director as d, curves, protect

repairSchema=d.obj(reason=d.txt,alerts=d.arr(d.txt),replace=d.arr(curves.line),cancel=d.arr(d.txt),
                    ceiling=d.arr(curves.series),freeze=d.arr(curves.series),
                    healing=d.arr(curves.series),details=curves.plan['properties']['details'],tones=curves.plan['properties']['tones'])
reviewSchema=d.obj(verdict=d.enum('승인','재작업','보류'),reason=d.txt,alerts=d.arr(d.txt),
                   damage=dict(type='boolean'),unsafeParts=d.arr(d.txt),unsafeCeiling=d.arr(dict(type='integer')))

def views(wd,files):
    # Extract identical upper strips for the model, never for rendering.
    for i,f in enumerate(files):
        out=wd/('strip%d.jpg'%i)
        with Image.open(f)as im:
            im.crop((0,0,im.width,round(im.height*.3))).save(out,quality=98,subsampling=0)
        yield out

def compare(wd,src,current,ref,prompt,schema,settings,bounds=None):
    files=[src,current,ref]
    order='사진 1~3은 입력, 이번 시안, 기준 완료본입니다. 사진 4~6은 같은 순서로 맨 위 30%를 확대했습니다. 전체와 확대를 따로 비교하세요. 확대 사진의 바닥 y는 전체 좌표 300입니다. 모든 응답은 전체 사진 좌표를 쓰세요. 이전 메모와 달라도 현재 눈으로 볼 수 있는 차이만 보고하세요. 이미 제거된 물체를 중복 지적하지 마세요.'
    images=files+list(views(wd,files))
    if bounds:
        for i,file in enumerate(files):
            dst=wd/('shape%d.jpg'%i)
            with Image.open(file) as im:
                im.crop(bounds).save(dst,quality=98,subsampling=0)
            images.append(dst)
        order+=' 사진 7~9는 같은 순서로 몸선을 확대했습니다. 7과 8에서 똑같이 보이는 굴곡은 새로 생긴 손상이 아닙니다.'
    return d.call(wd,images,order+'\n'+prompt,schema,settings)

def request(wd,src,current,ref,base,rules,settings):
    previous=base['qa']['reviews'][-1]
    moves=[dict(part=m['part'],points=[[round(x*1000,2),round(y*base['w']/base['h']*1000,2),round(dx*1000,2),round(dy*1000,2)] for x,y,dx,dy in m['knots']])for m in base['moves'] if 'knots'in m]
    prompt=rules+'\n'+curves.instructions.split('같은 컷의 기존')[0]+'''
이번에는 자동 재보정입니다. 이전에 실패한 이유는 참고만 하세요. 현재 적용한 조작은 유지하고 빠진 부위와 부족한 부위만 보완하세요.
replace에는 원본 좌표에서 새로 그릴 곡선만 완전한 마스크와 함께 넣습니다. 같은 side와 part의 이전 곡선은 전부 교체합니다. cancel은 취소할 기존 이름(예: 오른쪽 상완)입니다. 기존 목록이 비어 있으면 손상으로 원본 복귀한 상태이니 안전하게 살릴 승모선, 양팔, 허리를 독립적으로 다시 설계하세요. 관절을 지나며 불쑥 튀지 않게 양쪽의 변화량을 서서히 잇고, 꺾임을 키우는 국소점은 피하세요. 어깨 끝, 장식, 벽, 커튼, 얼굴, 베일을 고정합니다. freeze에는 추가로 보호할 영역만 넣으세요.
ceiling에는 기준에서 제거된 천장 기기·점검구만 모두 기입하세요. 이미 지운 곳도 포함한 최종 목록입니다. 몰딩과 사람, 벽선에 절대로 걸치지 않게 하세요. 점검구도 내부가 비어 있는 균일한 천장에서만 허용. [왼쪽,위,오른쪽,아래], 가장자리 x=0 또는 1000도 가능. 모든 자국에 5~10 여백 포함, 폭 최대 270 높이 95, 위쪽 30%만. 없는 기기는 만들지 마세요. 기존 작은 박스가 남긴 테두리는 여백을 늘려 주세요. 불확실한 항목만 alerts에 적습니다.
현재 적용한 곡선 '''+dump(moves)+'\n기존 천장 박스 '+dump([[round(x*1000)for x in v]for v in base.get('ceiling',[])])+'\n직전 검수 '+previous['reason'][:400]
    if settings.get('detail'):
        prompt+='\n부족한 홍점과 피부 잡티만 details에 [x,y,반경1~6]으로 추가하세요. 보존할 얼굴 점이나 의상 장식은 제외합니다. 겨드랑이의 주름은 주된 선 하나를 보존하고 나머지 갈래 그림자만 tones에 작은 mask와 feather 4~40, light 1~8로 완화합니다. healing에는 실제로 제거해야 할 겨드랑이 갈래 선이나 홍점을 매우 좁게 감싼 다각형 [x,y,x,y,...]만 기입하세요. 주름의 본선과 의상, 배경, 장식, 얼굴은 제외합니다. 최대 가로 세로 각각 75, 면적 0.2% 이하, 최대 5곳입니다. 불필요하면 빈 배열입니다.'
    else:prompt+='\nhealing과 details와 tones는 빈 배열로 유지하세요.'
    if '마지막 정밀 수정입니다.' in rules:
        prompt+='\n천장은 기존 박스가 자동으로 유지됩니다. 새 자국만 보내세요.'
    return compare(wd,src,current,ref,prompt,repairSchema,settings)

def judge(wd,src,current,ref,cfg,rules,settings):
    rules=rules.partition('직전 검수에서')[0]
    w,h=cfg['w'],cfg['h']
    pts=[(x*w,y*w)for op in cfg['moves'] for x,y,*_ in op.get('knots',[])]
    bounds=None
    if pts:
        x,y=zip(*pts)
        bounds=(max(0,int(min(x)-.08*w)),max(0,int(min(y)-.065*h)),min(w,int(max(x)+.08*w)),min(h,int(max(y)+.065*h)))
    report=dict(parts=[m['part']for m in cfg['moves']],boxes=[[round(x*1000)for x in box]for box in cfg.get('ceiling',[])])
    prompt=rules+'''
독립 검수입니다. 입력과 비교해 새로 생긴 변형 또는 번짐이 있는지 확인하고, 기준에 비해 실제로 남은 차이와 구분하세요. ① 팔·팔꿈치·승모선·허리의 전체 흐름과 어깨끝 고정 ② 원단·얼굴·피부·손·장식 보존 ③ 창틀·베일·천장·원형 벽과 팔 접점. 확대된 천장 5번을 반드시 6번과 대조하고 잔여물은 전체 좌표로 위치를 명시하세요. 단순한 차이는 damage=false입니다. 실제 손상이 있으면 damage=true와 해당 조작만 unsafeParts(아래에 나오는 정확한 이름), unsafeCeiling(박스 순서 0부터)로 특정하세요. 손상이 없으면 두 배열은 비우세요. 충분할 때만 승인, 실제 미달은 재작업, 판단이 어려우면 보류하세요. 짧고 구체적인 한국어로 적으세요.
조작 목록 '''+dump(report)
    return compare(wd,src,current,ref,prompt,reviewSchema,settings,bounds)

def measure(src,ref,before,after):
    """Fixed reference-based evaluation masks. No image data is returned to the renderer."""
    def rgb(f):
        with Image.open(f)as im:return np.asarray(im.convert('RGB'))
    a,t=rgb(src),rgb(ref)
    need(a.shape==t.shape,'기준과 입력의 크기가 다릅니다.')
    h,w=a.shape[:2];boundary=round(h*.3)
    # Fixed 5px tolerance band around meaningful reference edits; score every candidate on it.
    seed=cv.absdiff(cv.GaussianBlur(a,(5,5),0),cv.GaussianBlur(t,(5,5),0)).max(axis=2)>16
    region=cv.dilate(seed.astype('uint8'),np.ones((11,11),np.uint8))>0
    def score(im):
        need(im.shape==t.shape)
        diff=cv.absdiff(t,im)
        err=diff.mean(axis=2,dtype=np.float32)*(100/255)
        def avg(arr,mask):
            return round(float(arr[mask].mean(dtype=np.float64)),6)if mask.any()else None
        return dict(frame=round(float(err.mean(dtype=np.float64)),6),changed=avg(err,region),
                    top=avg(err[:boundary],region[:boundary]),lower=avg(err[boundary:],region[boundary:]),
                    outside=avg(err,~region),over10=round(100*float((diff.max(axis=2)>10).mean()),6))
    prior=score(rgb(before))
    return dict(width=w,height=h,mask=int(region.sum()),pixels=w*h,input=score(a),before=prior,
                after=score(rgb(after)) if before!=after else prior)


def calibration(src,ref):
    """Bounded composite Photoshop curve for paired exposures. No spatial information is used."""
    def sample(f):
        with Image.open(f)as im:
            im.draft('RGB',(520,520))
            return np.asarray(im.convert('RGB'),np.int16)
    a,b=sample(src),sample(ref)
    need(a.shape==b.shape)
    x=cv.cvtColor(a.astype('uint8'),cv.COLOR_RGB2GRAY).astype('int16')
    delta=(b-a)
    if np.percentile(np.abs(delta),90)>14 or np.ptp(np.median(delta,axis=(0,1)))>2:return []
    points=[[0,0]]
    for i in range(20,249,20):
        q=delta[np.abs(x-i)<11]
        if len(q)<160:continue
        m=np.median(q)
        if abs(m)>11 or np.median(np.abs(q-m))>3:continue
        y=i+round(float(m))
        if 0<y<255 and abs(m-(points[-1][1]-points[-1][0]))<=5:points.append([i,y])
    points.append([255,255])
    if len(points)<7 or max(abs(u-v) for u,v in points)<1:return []
    return points

def parts(cfg):
    return {op['part'] for op in cfg['moves']}

def focus(cfg):
    cfg['spots']=[[m['part'],m['pts'][0],m['pts'][1]*cfg['w']/cfg['h']]for m in cfg['moves']]
    cfg['spots']+= [['천장 기기',(l+r)/2,(t+b)/2]for l,t,r,b in cfg['ceiling']]
    cfg['spots']+= [['국소 잡티',x,y]for x,y,_ in cfg['patches']]
    cfg['spots']+= [['국소 정리',*np.mean(p,axis=0).tolist()] for p in cfg.get('healing',[])]

def protect_subject(cfg):
    protected=cfg['freeze']+[m['region'] for m in cfg['moves']]+[m['region'] for m in cfg['tones']]
    def safe_box(rect):
        x,y,r,b=rect
        hull=np.float32([(x,y),(r,y),(r,b),(x,b)])
        return not any(cv.intersectConvexConvex(cv.convexHull(np.float32(p)),hull)[0]>0 for p in protected)
    cfg['ceiling']=[r for r in cfg['ceiling'] if safe_box(r)]
    focus(cfg)

def compose(base,change,settings,db):
    cfg=copy.deepcopy(base)
    raw=dict(pose=base['tag'],reason=change['reason'],references=[],alerts=[],curves=change['replace'],freeze=list(change['freeze']),tones=change.get('tones',[]),details=change.get('details',[]),ceiling=[])
    raw['freeze']+=[[round(c*1000,4)for pt in poly for c in pt] for poly in base['freeze']]
    delta=curves.interpret(raw,settings,{},cfg['w'],cfg['h'])
    cfg['freeze']=delta['freeze']
    cfg['patches']=(cfg['patches']+[p for p in delta['patches'] if p not in cfg['patches']])[:8]
    if delta['tones']:
        names={p['part'] for p in delta['tones']}
        cfg['tones']=([p for p in cfg['tones'] if p['part'] not in names]+delta['tones'])[:6]
    if settings.get('detail'):
        healing=cfg.setdefault('healing',[])
        for coords in change.get('healing',[])[:5]:
            try:
                poly=d.polygon(curves.polygon(coords),.002)
                hull=cv.convexHull(np.float32(poly))
                if np.ptp(hull,axis=0).max()>.075 or hull.min()<.005 or hull.max()>.995:continue
                if any(cv.intersectConvexConvex(cv.convexHull(np.float32(p)),hull)[0]>0 for p in cfg['freeze']):continue
                if len(healing)<5 and poly not in healing:healing.append(poly)
            except ValueError:cfg['alerts'].append('국소 제거 범위 재확인')
    names=parts(delta)|set(change['cancel'])
    cfg['moves']=[m for m in cfg['moves'] if m['part']not in names]+delta['moves']
    cfg['alerts']=change['alerts']+delta['alerts']
    cfg['memo']=change['reason']
    if settings.get('_comparison'):
        boxes=[]
        protected=cfg['freeze']+[m['region'] for m in cfg['moves']]
        for rect in change['ceiling'][:12]:
            if len(rect)!=4:continue
            x,y,r,b=[v/1000 for v in rect]
            if not (0<=x<r<=1 and 0<=y<b<=.30 and .004<=r-x<=.27 and .003<=b-y<=.095):
                cfg['alerts'].append('천장 선택 범위 초과 · 원본 유지');continue
            hull=np.float32([(x,y),(r,y),(r,b),(x,b)])
            if any(cv.intersectConvexConvex(cv.convexHull(np.float32(poly)),hull)[0]>0 for poly in protected):
                cfg['alerts'].append('천장 선택과 보호 영역이 겹쳐 제외');continue
            if [x,y,r,b] not in boxes:boxes.append([x,y,r,b])
        if boxes:cfg['ceiling']=boxes
    protect_subject(cfg)
    return cfg

def reject_regions(cfg,before,names,remove_boxes):
    cfg['moves']=[m for m in cfg['moves'] if m['part']not in names]
    cfg['moves']+=copy.deepcopy([m for m in before['moves']if m['part']in names])
    cfg['ceiling']=[box for i,box in enumerate(cfg['ceiling']) if i not in remove_boxes]
    focus(cfg)

def local_checks(src,ref,old,new,cfg,base):
    # Compare the same edges after cancelling smooth tonal shifts. Only score AI-selected areas.
    def read_image(f):
        with Image.open(f)as im:return np.asarray(im.convert('L'))
    a,t,j,k=map(read_image,(src,ref,old,new))
    h,w=a.shape
    rejected=set();boxes=set()
    def residual(arr,area):
        diff=(arr.astype(np.int16)-t[area])
        return np.abs(diff-float(np.median(diff)))
    for i,(l,y,r,b)in enumerate(cfg['ceiling']):
        area=np.s_[int(y*h):int(b*h),int(l*w):int(r*w)]
        mask=residual(a[area],area)>7
        err=residual(k[area],area)
        if mask.sum()<5 or err[mask].mean()>residual(a[area],area)[mask].mean()*.94 or (err>15).sum()>(mask.sum()*1.1):boxes.add(i)
    def edges(im):
        return cv.absdiff(cv.GaussianBlur(im,(3,3),0),cv.GaussianBlur(im,(0,0),4))
    ae,te,je,ke=map(edges,(a,t,j,k))
    prev,new=cv.absdiff(je,te),cv.absdiff(ke,te)
    for name in parts(cfg)|parts(base):
        prior=[m for m in base['moves'] if m['part']==name]
        now=[m for m in cfg['moves'] if m['part']==name]
        if prior==now:continue
        region=np.zeros((h,w),np.uint8)
        for m in prior+now:cv.fillPoly(region,[np.int32(np.array(m['region'])*[w,h])],1)
        at=(region!=0)&(np.maximum.reduce([ae,te,je,ke])>=3)
        if at.any() and new[at].mean()>prev[at].mean()*1.035+.04:rejected.add(name)
    return rejected,boxes


def retry(src,current,ref,base,wd,key,settings,brief,progress):
    import engine
    need(settings.get('which')in ('codex','claude') and settings.get('_comparison')==str(ref))
    start=time.monotonic()
    db,rules,review=d.reference(L,brief,settings)
    progress('AI 재검 · 윤곽과 천장 확대')
    change=request(wd,src,current,ref,base,rules,settings)
    cfg=compose(base,change,settings,db)
    cfg['referenceCurve']=calibration(src,ref)
    h,w=cfg['h'],cfg['w'];scale=min(1,1600/max(w,h))
    lab=np.zeros((round(h*scale),round(w*scale)),np.uint8)
    history=list(base['qa']['reviews']);dropped=[];attempts=0
    def render():
        nonlocal attempts
        attempts+=1
        return engine.render_plan(src,L,wd,key,cfg,lab,progress,attempts)
    accepted=False;reason='재검 필요'
    for turn in range(2):
        ps,j,bad=render()
        if bad:
            reason='보호 영역 재확인 · '+', '.join(sorted(bad));break
        progress('기준 대조 · 영역별 검증')
        names,boxes=local_checks(src,ref,current,j,cfg,base)
        if names or boxes:
            dropped+=sorted(names)+['천장 '+str(i+1)for i in sorted(boxes)]
            reject_regions(cfg,base,names,boxes)
            ps,j,bad=render()
            if bad:reason='보호 범위 검증 실패';break
        metrics=measure(src,ref,current,j)
        if regressed(metrics):
            reason='기존 시안보다 기준 오차가 증가하여 이전 시안을 유지했습니다.';break
        progress('AI 재보정 검수')
        verdict=judge(wd,src,j,ref,cfg,review,settings)
        history.append(verdict)
        reason=verdict['reason']
        if not verdict['damage'] and not verdict['unsafeParts'] and not verdict['unsafeCeiling']:
            if verdict['verdict']=='보류':break
            accepted=True
            break
        verdict['verdict']='재작업'
        names=set(verdict['unsafeParts'])&parts(cfg)
        boxes=set(verdict['unsafeCeiling'])&set(range(len(cfg['ceiling'])))
        if turn or not (names or boxes):break
        dropped+=sorted(names)+['천장 '+str(i+1)for i in sorted(boxes)]
        reject_regions(cfg,base,names,boxes)
    trial_ceiling=cfg['ceiling'] if not accepted and not bad and history[-1].get('damage') else []
    if not accepted:
        ps=j=None
        cfg=copy.deepcopy(base)
        metrics=measure(src,ref,current,current)
        cfg['alerts'].append('추가 보정 보류 · '+reason)
    else:
        cfg['alerts']+=verdict['alerts']
        if verdict['verdict']!='승인':cfg['alerts'].append('추가 확인 · '+reason)
        if not cfg['moves'] and change['replace']:
            cfg['alerts'].append('윤곽 보호로 보류 · 수동 확인')
            verdict['verdict']='재작업'
        cfg['memo']=settings['which']+' · 자동 재보정 / '+reason
    if dropped:cfg['alerts'].append('보호를 위해 조정 제외 · '+', '.join(dict.fromkeys(dropped)))
    report=dict(used=accepted,trialCeiling=trial_ceiling,removed=dropped,reason=reason,passes=attempts,seconds=round(time.monotonic()-start,2))
    old=base['qa']
    cfg['qa'].update({k:v for k,v in old.items()if k not in ('reviews','error','layers','size','parts','attempts','repair','metrics')})
    cfg['qa'].update(reviews=history,repair=report,metrics=metrics,caseCount=len(db),guideHash=hashlib.sha256(rules.encode()).hexdigest())
    return ps,j,cfg

def regressed(metrics):
    a,b=metrics['before'],metrics['after']
    for name,tolerance in [('frame',.001),('changed',.012),('lower',.025),('top',.035)]:
        if a[name] is not None and b[name]>a[name]+tolerance:return True
    return False


def finish(src,current,ref,base,wd,key,settings,brief,progress,observation=''):
    """One bounded correction of a specific, remaining discrepancy. Never replace a safer draft."""
    import engine
    start=time.monotonic()
    db,rules,review=d.reference(L,brief,settings)
    last=base['qa']['reviews'][-1]
    if last['verdict']!='재작업' or last.get('damage'):return None
    progress('AI 잔여 차이 검토')
    note=last['reason']+' '+ ' '.join(last['alerts'])+' '+observation
    rules+='\n마지막 정밀 수정입니다. 지적 부위만 변경하세요. '+note+'''
어깨에서 팔꿈치까지 팔의 한쪽 외곽이 연속되면 상완과 아래팔의 접점에서 변위가 갑자기 0이 되지 않도록 한 곡선으로 설계하세요. 이 경우 상완 이름으로 한 곡선을 만들고 같은 방향 아래팔 조작은 cancel에 쓰세요. 실제 선과 mask 테두리가 지나치게 가까우면 보정이 끊깁니다. 충분한 여백을 확보하고 인접 사물은 제외하세요. 위쪽 잔여 자국은 ceiling에 새로 추가할 작은 범위만 적으세요. 이미 제거된 항목은 자동으로 유지됩니다.'''
    change=request(wd,src,current,ref,base,rules,settings)
    if not any(change[k] for k in ('replace','cancel','ceiling','details','tones','healing')):return None
    cfg=compose(base,change,settings,db)
    cfg['ceiling']=base['ceiling']+[box for box in cfg['ceiling'] if box not in base['ceiling']]
    protect_subject(cfg)
    h,w=cfg['h'],cfg['w'];scale=min(1,1600/max(w,h))
    lab=np.zeros((round(h*scale),round(w*scale)),np.uint8)
    ps,j,bad=engine.render_plan(src,L,wd,key,cfg,lab,progress,0)
    if bad:return None
    names,boxes=local_checks(src,ref,current,j,cfg,base)
    if names or any(cfg['ceiling'][i] not in base['ceiling'] for i in boxes):
        return None
    metrics=measure(src,ref,current,j)
    if regressed(metrics):return None
    progress('AI 잔여 차이 검수')
    verdict=judge(wd,src,j,ref,cfg,review,settings)
    if verdict['damage'] or verdict['unsafeParts'] or verdict['unsafeCeiling'] or verdict['verdict']=='보류':return None
    if verdict['verdict']!='승인' and metrics['after']['frame']>=metrics['before']['frame']:return None
    prev=base['qa']
    cfg['qa'].update({k:v for k,v in prev.items()if k not in ('reviews','error','layers','size','parts','attempts','metrics')})
    metrics['before']=prev['metrics']['before']
    cfg['qa'].update(reviews=prev['reviews']+[verdict],metrics=metrics,finishSeconds=round(time.monotonic()-start,2))
    cfg['alerts']+=verdict['alerts']
    if verdict['verdict']!='승인':cfg['alerts'].append('추가 확인 · '+verdict['reason'])
    cfg['memo']=settings['which']+' · 정밀 재보정 / '+verdict['reason']
    return ps,j,cfg


def safeguard(src,current,ref,base,wd,key,settings,brief,progress):
    """Re-render the surviving operations after a rejected trial and review the actual saved draft."""
    import engine
    cfg=copy.deepcopy(base)
    old=base['qa']
    reviews=list(old['reviews'])
    last=reviews[-1]
    db,rules,review=d.reference(L,brief,settings)
    names=set(last.get('unsafeParts',[]))
    if last.get('damage') and not names and not last.get('unsafeCeiling'):names=parts(cfg)
    reject_regions(cfg,{'moves':[]},names,set(last.get('unsafeCeiling',[])))
    h,w=cfg['h'],cfg['w'];scale=min(1,1600/max(w,h))
    lab=np.zeros((round(h*scale),round(w*scale)),np.uint8)
    rejected=old.get('repair',{}).get('trialCeiling')
    if rejected and not last.get('unsafeCeiling') and names:cfg['ceiling']=rejected
    protect_subject(cfg)
    progress('보호 부위 원상 복구')
    ps,j,bad=engine.render_plan(src,L,wd,key,cfg,lab,progress,0)
    if not bad:
        progress('AI 저장 시안 검수')
        verdict=judge(wd,src,j,ref,cfg,review,settings)
        reviews.append(verdict)
    if bad or verdict['damage'] or verdict['unsafeParts'] or verdict['unsafeCeiling']:
        cfg.update(moves=[],tones=[],patches=[],spots=[],ceiling=[],healing=[])
        ps,j,bad=engine.render_plan(src,L,wd,key,cfg,lab,progress,1)
        need(not bad,'보호 범위를 확인해 주세요.')
        verdict=dict(verdict='보류',alerts=[],damage=False,reason='윤곽 손상 우려로 위치 변경을 전부 취소했습니다. 직접 확인이 필요합니다.')
        reviews.append(verdict)
    metrics=measure(src,ref,current,j)
    metrics['before']=old['metrics']['before']
    cfg['qa'].update({k:v for k,v in old.items()if k not in ('reviews','error','layers','size','parts','attempts','metrics')})
    cfg['qa'].update(reviews=reviews,metrics=metrics,safeguard=sorted(names))
    cfg['alerts']=verdict['alerts']+(['원상 복구 · '+', '.join(sorted(names))] if names else [])
    if verdict['verdict']!='승인':cfg['alerts'].append('추가 확인 · '+verdict['reason'])
    cfg['memo']=settings['which']+' · 보호 부위 재검 / '+verdict['reason']
    return ps,j,cfg
