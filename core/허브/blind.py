"""Input-only model decisions. No access to project rows, published targets or past drafts."""
from library import *
from PIL import Image
import copy, director as d, curves

VERSION='input-only-2'
plan=d.obj(**curves.plan['properties'],healing=d.arr(curves.series),midtones=d.num,
           meter=d.obj(wall=curves.series,skin=curves.series,white=curves.series,
                       span=d.num,crop=d.enum('전체','상반신','디테일'),mode=d.enum('자동','유지','감소')))
guide='''
보정할 촬영의 1번 입력 한 장과 브랜드 학습 요약만 있습니다. 먼저 전신과 화면 네 모서리를 보세요. 편집이 필요한 부위를 빠뜨리지 않되 이미 정돈된 부분은 유지합니다.
references는 자세, 가림, 드레스와 팔 위치가 비슷한 사례를 선택합니다. 측정치는 어깨 폭 기준이며 사진 폭과 혼동하지 마세요. 숫자보다 연결된 전체 곡선이 중요합니다. 이전 사례에서 얼굴이나 체형을 늘렸더라도 이를 재현하지 마세요.
양팔을 각각 어깨부터 팔꿈치까지 따라가고 한 선에 두 언덕이 생기지 않도록 정돈합니다. 이어지는 외곽을 팔꿈치 전후로 인위적으로 나누지 마세요. 필요하면 하나의 긴 상완 경로로 처리합니다. 경계만 누르지 말고 가동선 전체를 포함하고 마스크와 이동선 사이 여유를 둡니다. 움직이는 팔 띠는 팔과 같이, 옆구리와 허리는 별도입니다. 허리부터 치마까지 이어지는 꺾임을 정돈합니다. 승모선은 목과 어깨 끝을 고정하고 목에서 갑자기 꺾이지 않도록 서서히 이동하세요. 베일 뒤에 가려져도 드러난 부분은 따로 확인합니다.
detail이 켜져 있으면 확대가 필요한 겨드랑이·홍점을 확인하세요. healing은 좁은 갈래 주름, 붉은 트러블 또는 거친 자국만 Photoshop 내용 인식 채우기로 제거할 다각형 배열입니다. 각 다각형은 전체 좌표의 평면 배열, 폭·높이 각 75 이하, 면적 0.2% 이하 다섯 곳까지. 주름의 깊은 접점, 목선, 얼굴 점, 옷, 배경은 제외합니다. 같은 영역을 details와 중복하지 마세요. 빈 천장 기기는 테두리까지 포함합니다. 벽과 몰딩의 곡선을 최우선 보호합니다.
밝기는 촬영별 중간톤 커브의 35%를 적용합니다. meter의 wall은 배경의 대표 중간톤(좌우와 위아래 벽, 넓은 바닥, 배경 대부분이 창이면 커튼, 깊은 틈·점광원 제외), skin은 얼굴(볼, 이마), 가렸다면 노출된 팔과 목, white는 드레스의 중간 밝기 흰 원단입니다. 각 영역별로 균형 있게 3~7개 점을 골라 평면 배열 [x,y,x,y,...] 0~1000으로 입력하세요. 보이는 부분이 없으면 빈 배열. span은 어깨관절 사이 예상 폭(이미지 폭 1000 기준, 측면은 몸통 세로 길이의 62% 이상), crop은 전신·무릎 컷은 전체, 얼굴이 보이는 허리 컷은 상반신, 얼굴이 잘리거나 제품 확대일 때 디테일. mode는 보통 자동, 노출 변화가 금지되거나 이미 충분히 밝아 조정 불필요하면 유지, 밝은 하이라이트가 넓게 날아가면 감소. midtones는 표본 부족 시 대체할 0~9 정수.
팔·승모·허리 곡선은 동일 자세의 학습 사례와 촬영 배율에 맞춰 실제 굴곡이 보이는 부위의 전체 길이를 포함합니다. 긴 선에 걸친 완만한 이동을 사용하고 양끝과 중앙 사이 중간점도 넣으세요. 직선 벽이 있는 곳과 뒤편 소품은 보호하세요. 특히 겨드랑이 갈래선, 팔꿈치 돌출, 위쪽 양 모서리의 반쯤 잘린 기기도 위치를 구체적으로 확인하세요.'''
def settings_for(src,settings):
    clean={k:settings[k] for k in ('arm','trap','detail','waist','which','choice','_checkpoint') if k in settings}
    clean.update(curveMode=True,_exclude=[sha(src)])
    return clean

def initial(wd,src,rules,settings):
    return d.call(wd,[src],rules+curves.instructions+guide,plan,settings)


fields=('curves','healing','ceiling','details','tones')
review=d.obj(verdict=d.enum('승인','재작업','보류'),reason=d.txt,alerts=d.arr(d.txt),damage=dict(type='boolean'),
             unsafe=d.arr(d.txt),cancel=d.arr(d.txt),replace=d.arr(curves.line),freeze=d.arr(curves.series),
             **{k:plan['properties'][k]for k in fields if k!='curves'})
verify='''
1번은 입력, 2번은 이번 시안입니다. 이후 사진은 같은 순서로 확대한 쌍입니다. 전체 구도와 연결된 외곽선을 먼저 보세요.
1차 · 양팔과 팔꿈치, 어깨에서 목까지의 선, 어깨 끝 위치, 팔과 허리의 독립성을 확인하세요. 마지막으로 천장 가장자리와 벽·베일·팔의 접점을 대조합니다.
2차 · 겨드랑이의 깊은 접점과 갈래 주름, 붉은 트러블, 원단과 피부결, 번짐, 색 변화, 국소적인 꺾임을 확인합니다.
3차 · 전체 화면에서 얼굴 길이, 주얼리, 창틀, 커튼, 원형 벽, 옷의 의도된 장식, 양쪽 균형과 누락을 다시 확인합니다.
입력에 원래 있던 굴곡과 새 손상을 구별하세요. 새로 발생한 왜곡·번짐은 damage=true입니다. unsafe에 해당 조작의 정확한 이름을 나열하세요. 곡선은 예를 들어 '오른쪽 상완', 다른 항목은 'ceiling', 'healing', 'details', 'tones', 'midtones' 중 하나입니다. 승인일 때 빈 배열.
보정이 부족하거나 누락됐으면 재작업, 보호가 우선이라 더 이상 안전하게 수정할 수 없으면 보류, 충분하면 승인하세요. 재작업일 때만 필요한 최소 변경을 적으세요. replace에 부족하거나 빠진 곡선을 완전한 마스크와 함께 입력 좌표로 새로 그립니다. 같은 이름은 교체합니다. cancel은 기존 곡선 중 삭제할 이름입니다. 연결된 상완과 아래팔 접점이 불룩하면 하나의 경로로 대체하세요. freeze는 추가 보호 영역, ceiling, healing, details, tones는 해당 종류를 수정할 때만 최종 전체 목록, 유지 시 빈 배열입니다. 좌표는 축소나 확대와 관계없이 입력 전체 좌표입니다. 실제 잔여 문제만 alerts에 기입하세요.
'''

def make_cfg(raw,settings,db,w,h,src=None):
    import repair
    cfg=curves.interpret(copy.deepcopy(raw),settings,db,w,h)
    repair.add_healing(cfg,raw,settings)
    repair.protect_subject(cfg)
    if src is not None and 'meter' in raw:
        import calibration
        calibration.apply(src,cfg,db,raw)
    return cfg

def edit(raw,v,rollback=False):
    if v['damage'] and not v['unsafe']:return None
    updated=copy.deepcopy(raw)
    label=lambda line:line['side']+' '+line['part']
    add=[] if rollback else v['replace']
    unsafe=set(v['unsafe'])
    names=unsafe|set(v['cancel'])|{label(m)for m in add}
    updated['curves']=[m for m in updated['curves'] if label(m) not in names]+add
    for field in fields[1:]:
        if field in unsafe:updated[field]=[]
        if not rollback and v[field]:updated[field]=v[field]
    if 'midtones' in unsafe:
        updated['midtones']=0
        updated['meter']['mode']='유지'
    if not rollback:updated['freeze']+=v['freeze']
    if updated==raw:return None
    return updated

def review_views(wd,src,draft,cfg):
    w,h=cfg['w'],cfg['h']
    pts=[(x*w,y*w) for op in cfg['moves'] for x,y,*_ in op['knots']]
    pts+=[(x*w,y*h) for region in cfg.get('healing',[]) for x,y in region]
    boxes=[(0,0,w,round(h*.30))]
    if pts:
        xs,ys=zip(*pts)
        box=(max(0,int(min(xs)-.08*w)),max(0,int(min(ys)-.06*h)),min(w,int(max(xs)+.08*w)),min(h,int(max(ys)+.06*h)))
        if (box[2]-box[0])*(box[3]-box[1])<.78*w*h:boxes.append(box)
    images=[src,draft]
    for i,box in enumerate(boxes):
        for j,f in enumerate((src,draft)):
            out=wd/f'crop-{i}-{j}.jpg'
            with Image.open(f)as im:im.crop(box).save(out,quality=97,subsampling=0)
            images.append(out)
    return images

def process(src,wd,key,brief,options,progress,w,h):
    import engine
    start=time.monotonic()
    opt=settings_for(src,options)
    db,rules,base=d.reference(L,brief,opt)
    progress('AI 분석 · 입력과 브랜드 학습만 사용')
    raw=initial(wd,src,rules,opt)
    scale=min(1,1600/max(w,h))
    lab=np.zeros((round(h*scale),round(w*scale)),np.uint8)
    history=[];safe=None;attempts=[];hashes=[]
    for i in range(4):
        try:cfg=make_cfg(raw,opt,db,w,h,src)
        except ValueError:
            if i or safe:break
            raw=d.call(wd,[src],rules+curves.instructions+guide+'\n다각형 좌표 수 오류입니다. 모든 다각형을 4~12쌍으로 다시 작성하세요.',plan,opt)
            cfg=make_cfg(raw,opt,db,w,h,src)
        ps,j,bad=engine.render_plan(src,L,wd,key,cfg,lab,progress,i)
        attempts.append(sha(j))
        if bad:
            history.append(dict(verdict='보류',reason='보호 영역 검증 실패 · '+', '.join(sorted(bad)),damage=True,alerts=[]))
            break
        if options.get('_onlyOriginal'):
            # Paired validation mode sends only the input, including on retries.
            # Never label a technical check as AI visual approval.
            progress('입력 단독 검증 · 레이어와 보호 범위 확인')
            cfg['qa'].update(guideHash=hashlib.sha256(rules.encode()).hexdigest(),caseCount=len(db),comparison=False,
                policy=VERSION,inputHash=opt['_exclude'][0],outputHash=sha(j),analysisInputs=opt['_exclude'],
                reviewInputs=[],draftHashes=attempts,planHash=hashlib.sha256(dump(raw).encode()).hexdigest(),
                method='곡선',reviews=[],seconds=dict(total=round(time.monotonic()-start,2)))
            cfg['memo']='입력 전용 · '+cfg['memo']
            return ps,j,cfg
        progress('AI 전후 검수 · '+str(i+1)+'차')
        views=review_views(wd,src,j,cfg)
        hashes.append([sha(f)for f in views])
        examples=[z['note'] for z in cfg['refs']]
        prompt=base+curves.instructions+guide+verify+'\n선택한 학습 기준 '+dump(examples)+'\n이번 조작 '+dump({k:raw[k]for k in (*fields,'midtones','meter')})+' 실제 적용한 커브와 윤곽 보정량 '+dump([cfg.get('metering'),cfg.get('motionFit')])+'\n적용 제외 및 확인 메모 '+dump(cfg['alerts'])
        v=d.call(wd,views,prompt,review,opt)
        if v['unsafe']:v.update(damage=True)
        if v['damage']:v['verdict']='재작업'
        history.append({k:v[k]for k in ('reason','verdict','damage','unsafe','alerts')})
        if not v['damage']:
            safe=(ps,j,cfg,len(history)-1)
            if v['verdict']!='재작업':break
        if i>=2 and (safe or i==3):break
        change=edit(raw,v,rollback=i>=2)
        if change is None:break
        raw=change
        progress('AI 부분 재설계 · 입력에서 다시 적용')
    if safe:
        ps,j,cfg,ix=safe
        final=history[ix]
        if ix!=len(history)-1:
            final=dict(final,verdict='보류',reason='후속 수정 제외 · '+final['reason'])
            history.append(final)
    else:
        cfg=make_cfg(dict(raw,curves=[],freeze=[],healing=[],details=[],ceiling=[],tones=[],midtones=0),opt,db,w,h)
        ps,j,bad=engine.render_plan(src,L,wd,key,cfg,lab,progress,5)
        need(not bad,'원본 보호 검증 실패')
        final=dict(verdict='보류',reason='안전한 시안이 없어 입력을 유지했습니다. '+history[-1]['reason'],damage=False,alerts=[])
        history.append(final)
    cfg['alerts']=list(dict.fromkeys(cfg['alerts']+final['alerts']))
    if final['verdict']!='승인':cfg['alerts'].append('확인 필요 · '+final['reason'])
    cfg['qa'].update(guideHash=hashlib.sha256(rules.encode()).hexdigest(),caseCount=len(db),comparison=False,
        policy=VERSION,inputHash=opt['_exclude'][0],outputHash=sha(j),reviewInputs=hashes,draftHashes=attempts,
        method='곡선',reviews=history,seconds=dict(total=round(time.monotonic()-start,2)))
    cfg['memo']=opt['which']+' · 입력과 학습만 사용 · '+str(len(cfg['refs']))+'개 사례 / '+final['verdict']+' · '+final['reason']
    return ps,j,cfg
