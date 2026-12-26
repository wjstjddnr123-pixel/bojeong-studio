"""Convert compact, model-directed contour paths to bounded displacements."""
from library import *
import director as d
series=d.arr(d.num)
line=d.obj(side=d.enum('왼쪽','오른쪽','중앙'),part=d.enum(*d.parts,'뒤통수'),radius=d.num,knots=series,mask=series)
plan=d.obj(pose=d.txt,reason=d.txt,alerts=d.arr(d.txt),references=d.arr(d.txt),
           curves=d.arr(line),ceiling=d.arr(series),details=d.arr(series),tones=d.arr(d.obj(part=d.enum('겨드랑이','복부','등','다리','옆구리'),mask=series,feather=d.num,light=d.num)),freeze=d.arr(series))

def examples(db):
    # All 166 pose descriptions remain individually addressable, with repeated measurement labels factored out.
    codes=['왼쪽 승모근','오른쪽 승모근','왼쪽 상완','오른쪽 상완','왼쪽 아래팔','오른쪽 아래팔','왼쪽 드레스 허리','오른쪽 드레스 허리']
    lines=['사례별 코드와 의도. 숫자 벡터가 있으면 어깨 폭 대비 윤곽 이동률 % (음수는 안쪽, _ 미측정). 순서 '+','.join(codes)]
    for key,x in db.items():
        z=x.get('zones',{})
        values=' '.join(str(round(z[c],2)) if c in z else '_' for c in codes) if z else ''
        lines.append(key+' '+x['note'][:650].replace(' · ','/')+' '+values)
    return '\n'.join(lines)

instructions="""
루이엔젤 이전 작업 방식으로 현재 사진 전체와 윤곽을 보며 한 컷씩 Photoshop에 지시하세요. 수치 복사 금지. 목 양끝·어깨 관절 고정, 승모선만 매끈하게, 상완과 아래팔은 각각 하나의 긴 곡선으로 정리하세요. 겨드랑이 갈래 주름, 붉은 점, 측면 뒤통수, 후면 승모근과 팔 띠를 확인하세요. 배경선, 베일, 액세서리, 얼굴 비율 보호가 우선입니다.
핵심만 간단히 답변. references는 구도와 기법에 맞는 코드 1~4개. 모든 좌표는 화면 왼쪽 위 0,0에서 오른쪽 아래 1000,1000. curves에는 실제 필요한 구간만 넣으세요.
knots는 원본 선을 따라 순서대로 적는 평평한 숫자 배열 [x,y,dx,dy,x,y,dx,dy,...]. x,y는 원래 피부나 옷의 경계 위, dx,dy는 가로폭의 천분율로 오른쪽·아래가 양수인 목표 이동량. 각 곡선 3~7개 점, 양 끝은 이동 0, 가운데는 실제 필요한 만큼(최대 16). radius는 24~110. mask는 이동 가능한 띠의 외곽을 시계 방향으로 도는 [x,y,x,y,...] 4~14점의 다각형. 모든 이동 중심점을 안에 포함하고 인접한 팔이나 허리, 배경선을 제외하세요. freeze는 고정할 장식이나 오브젝트별 다각형 목록입니다. 각 다각형은 4~12개의 꼭짓점을 평면 배열 [x1,y1,x2,y2,...]로 기입하세요.
detail이 켜져 있으면 실제로 보이는 천장 잡물과 점검구, 센서, 작은 카메라, 에어컨과 검은 자국은 ceiling에 [왼쪽,위,오른쪽,아래] 직사각형으로 작게 둘러싸세요. 좌표 0~1000, 빈 천장 안에서만, 화면 끝을 포함해 폭 270 이하 높이 95 이하, 위쪽 30% 안에서만, 기기 바깥의 잔상까지 남지 않게 폭과 높이에 4씩 여백을 포함하고 테두리·몰딩·사람·벽 선은 제외. 주 피사체나 인테리어 장식, 몰딩과 벽을 가로지르는 대상은 건드리지 마세요. 없으면 빈 배열입니다.\ndetail이 켜져 있으면 명확한 국소 잡티만 details에 [x,y,반경1~6]으로, 좁은 접힘의 명암 완화만 tones에 mask와 feather 4~40, light -8~8로 보냅니다. 원단, 머리, 관절이나 얼굴 점은 건드리지 마세요. 불확실한 부분만 건너뛰고 alerts에 이유를 남기세요. 다른 부위의 필요한 수정은 계속하세요.
"""
def rulebook(brand,brief,settings):
    db,rules=d.context(brand,brief,settings)
    base=rules.partition('\n승인 사례 [')[0]
    return db,base,examples(db)
def polygon(data):
    if len(data)==4:
        x,y,u,v=data;data=[x,y,u,y,u,v,x,v]
    need(6<=len(data)<=64 and len(data)%2==0,'보호 구역 좌표 수를 확인해 주세요.')
    return [dict(x=x/1000,y=y/1000) for x,y in zip(data[::2],data[1::2])]
def interpret(raw,settings,db,w,h):
    zones=[]
    for x in raw['freeze']:
        if not x:continue
        if len(x)==2:
            u,v=x;x=[max(0,u-15),max(0,v-15),min(1000,u+15),min(1000,v+15)]
        zones.append(polygon(x))
    q=dict(raw,strokes=[],details=[],tones=[],freeze=zones)
    for pt in raw['details'][:8]:
        if len(pt)==3:q['details'].append(dict(at=dict(x=pt[0]/1000,y=pt[1]/1000),radius=pt[2]/1000))
    for t in raw['tones'][:6]:
        try:q['tones'].append(dict(t,region=polygon(t['mask']),feather=t['feather']/1000))
        except ValueError:q['alerts'].append(t['part']+' 명암 위치 확인')
    cfg=d.prepare(q,settings,db,w,h)
    cfg['ceiling']=[]
    if settings.get('detail',False):
        for rect in raw.get('ceiling',[])[:12]:
            if len(rect)!=4:continue
            x,y,r,b=[q/1000 for q in rect]
            if 0<=x<r<=1 and 0<=y<b<=.30 and .004<=r-x<=.27 and .003<=b-y<=.095:
                if any(cv.intersectConvexConvex(cv.convexHull(np.float32(p)),np.float32([(x,y),(r,y),(r,b),(x,b)]))[0]>0 for p in cfg['freeze']):continue
                cfg['ceiling'].append([x,y,r,b])
                cfg['spots'].append(['천장 기기',(x+r)/2,(y+b)/2])
    for line in raw['curves'][:14]:
        part=line['part'];label=line['side']+' '+part
        gate={'상완':'arm','아래팔':'arm','승모근':'trap','드레스 허리':'waist','허리':'waist'}.get(part)
        if gate and not settings.get(gate,True):continue
        try:
            mask=d.polygon(polygon(line['mask']))
            r=line['radius']/1000
            v=line['knots']
            need(.024<=r<=.11 and len(v)%4==0 and 12<=len(v)<=36)
            points=np.array(v,dtype=float).reshape(-1,4)/1000
            points[[0,-1],2:]=0
            need(np.all((points[:,:2]>=0)&(points[:,:2]<=1)))
            delta=np.linalg.norm(points[:,2:],axis=1)
            need(.0005<=delta.max()<=min(.016,r*.28))
            i=delta.argmax()
            # Clip a single unsafe knot without dropping a whole arm or waist.
            for a in points:
                x,y,u,v=a
                if cv.pointPolygonTest(np.float32(mask),(x,y),False)<0 or any(cv.pointPolygonTest(np.float32(p),(x,y),False)>=0 for p in cfg['freeze']):
                    a[2:]=0
            delta=np.linalg.norm(points[:,2:],axis=1)
            need(delta.max()>=.0005)
            i=delta.argmax()
            points[:,1]*=h/w
            gaps=np.linalg.norm(np.diff(points[:,:2],axis=0),axis=1)
            need(gaps.min()>.002 and gaps.max()<.45)
            x,y,u,v=points[i].tolist()
            cfg['moves'].append(dict(t='curve',r=r,part=label,pts=[x,y,x+u,y+v],region=mask,knots=points.tolist()))
            cfg['spots'].append([label,x,y*w/h])
        except ValueError:cfg['alerts'].append(label+' · 범위와 제어점 확인 필요')
    return cfg


# The review can return local changes directly instead of replanning every part.
check=d.obj(verdict=d.enum('승인','재작업','보류'),reason=d.txt,alerts=d.arr(d.txt),
    damage=dict(type='boolean'),changes=d.arr(d.obj(index=dict(type='integer'),knots=series)))
review="""
damage는 새 결과에 실제로 배경·장식 변형, 번짐, 잘못된 형태 또는 원본 손상이 있을 때만 true로 설정하세요. 단순한 미달, 원래 있던 그림자, 참고본과 작은 차이는 damage=false입니다. 재작업이 필요하면 changes에 해당 곡선의 index(0부터), 입력 기준 전체 수정 knots만 써 주세요. 기존의 다른 곡선은 유지됩니다. 부위가 위험하면 해당 index의 knots를 비워서 취소하세요. 가능한 한 문제가 있는 부위만 조정하고 승인일 때 changes는 비우세요. 승인과 보류, 남은 확인 필요 사항을 정직하게 구분하세요.
"""
def change_plan(plan,verdict):
    import copy
    edited=copy.deepcopy(plan)
    indices=set()
    for item in verdict['changes']:
        i=item['index']
        if i in indices or not 0<=i<len(edited['curves']):continue
        indices.add(i)
        if not item['knots']:edited['curves'][i]=None
        else:edited['curves'][i]['knots']=item['knots']
    edited['curves']=[x for x in edited['curves'] if x]
    return edited if edited!=plan else None
