"""Louie Angel. Read-only measurements from paired photographs, never copy output pixels."""
from library import *
from functools import lru_cache
from collections import defaultdict
def vec(lm,w,h):
    if lm is None or len(lm)<27:return []
    mid=lm[11:13,:2].mean(0)
    s=np.linalg.norm(lm[11,:2]-lm[12,:2])
    d=np.linalg.norm(lm[23:25,:2].mean(0)-mid)
    if d<15:return []
    return np.r_[np.clip(((lm[[0,7,8,11,12,13,14,15,16,23,24],:2]-mid)/d).ravel(),-1.8,1.8),
                 2*s/d,np.sign(lm[11,0]-lm[12,0]),2*mid/[w,h],np.log(d/h),lm[25:27,2].mean()*.6].round(4).tolist()
def reference():return STYLE
def describe(k):
    a=reference()[k]
    return ' · '.join(filter(None,[a['frame'],a['angle'],a['arms'],a['edit'],a['extra']]))
def neighbors(vec_in,feat,exclude=''):
    db=reference()
    changes=FEATURES
    rank=[]
    for k,x in db.items():
        if exclude and k.split('-')[0]==exclude:continue
        if k not in changes:continue
        diff=np.sqrt(np.mean((np.array(changes[k])-feat)**2))
        pose=min(2,np.linalg.norm(np.array(x['pose'])-vec_in)/2.2) if x['pose'] and vec_in else 1.35
        rank.append((float(diff*.48+pose*.52),k))
    return sorted(rank)
def proposals(lm,shape,feat,f=None,exclude=''):
    h,w=shape
    rank=neighbors(vec(lm,w,h),feat,exclude)
    refs=[dict(id=k,distance=round(score,3),note=describe(k))for score,k in rank[:4]]
    exact=''
    if f and not exclude:
        sig=sha(f)
        exact=next((k for k,v in reference().items() if sig==v['sha']),'')
    hints={}
    # When the same shot is on file, use measured direction and amplitude for that shot.
    # Otherwise estimate from nearby poses only, never transfer absolute coordinates.
    for part in ['승모근L','승모근R','상완L','상완R','아래팔L','아래팔R','허리화면 왼쪽','허리화면 오른쪽','뒤통수']:
        if exact:
            if part in reference()[exact]['zones']:
                val,px=reference()[exact]['zones'][part]
                hints[part]=val if abs(px)>=2 else 0
            continue
        vals=[reference()[k]['zones'][part][0] for score,k in rank[:16] if score<.94 and part in reference()[k]['zones']][:9]
        if len(vals)<4:continue
        hints[part]=round(float(np.median(vals)),4)
    return refs,hints,exact
def reference_card(k):
    a=reference()[k]
    return dict(id=k,description=describe(k),tone=a['tone'],rotation=a['rotation'],scale=a['scale'],zones=a['zones'])
def walk(mask,b,lm,hints,opts,known=False):
    if lm is None or min(lm[11:13,2])<.6:return [],['어깨 기준점 미확인'],[]
    h,w=mask.shape;gray=cv.cvtColor(b,cv.COLOR_BGR2GRAY)
    shoulders=lm[11:13,:2];hips=lm[23:25,:2].mean(0)
    mid=shoulders.mean(0);unit=float(np.linalg.norm(shoulders[0]-shoulders[1]))
    trunk=float(hips[1]-mid[1]);plans=[];alerts=[];spots=[]
    if unit<min(w,h)*.09 or trunk<.55*unit or trunk>unit*3.1:return [],['측면 또는 가림 · 부위별 직접 확인'],[]
    def sample(origin,normal,start,stop,cls):
        off=np.arange(round(start),round(stop))
        xy=np.rint(origin+off[:,None]*normal).astype(int)
        if len(off)<10 or np.any(xy<0) or np.any(xy[:,0]>=w) or np.any(xy[:,1]>=h):return
        a=mask[xy[:,1],xy[:,0]]
        idx=np.flatnonzero((a[1:]==0)&(a[:-1]==cls))+1
        if len(idx)!=1:return
        i=idx[0]
        if i<4 or i+5>=len(a) or np.any(a[i:i+5]!=0):return
        y=gray[xy[:,1],xy[:,0]].astype('float32')
        near=np.arange(max(2,i-round(.052*unit)),min(len(off)-3,i+round(.052*unit)+1))
        if len(near)<2:return
        energy=np.abs(y[near+2]-y[near-2])
        j=near[int(energy.argmax())]
        if energy.max()<11 or j<3 or j>=len(off)-5:return
        return np.r_[off[j],xy[j]]
    def curve(part,label,base,axis,norm,span,a0,a1,lo,hi,cls,cap):
        # Find one continuous, exposed border before placing the brush.
        if part not in hints and known:return
        t0=[];obs=[]
        for t in np.linspace(a0,a1,45):
            row=sample(base+t*span*axis,norm,lo*unit,hi*unit,cls)
            if row is not None:t0.append(t);obs.append(row)
        if len(obs)<24:return
        v=np.array(obs);t=np.array(t0)
        med=np.median(v[:,0]);m=np.abs(v[:,0]-med)<unit*.135
        v,t=v[m],t[m]
        if len(t)<23 or max(np.diff(t))>.14 or t[-1]-t[0]<(a1-a0)*.58:return
        fitted=np.polyval(np.polyfit(t,v[:,0],2),t)
        if np.median(np.abs(v[:,0]-fitted))>max(2,unit*.014):return
        err=np.convolve(np.clip(v[:,0]-fitted,-.022*unit,.022*unit),np.ones(7)/7,'same')
        bump=max(0,float(err[5:-5].max())-max(.004*unit,.8))
        rate=max(0,-hints.get(part,0))
        spot=v[len(v)//2,1:];spots.append([label,float(spot[0]/w),float(spot[1]/h)])
        if not known and rate<.22 and bump<.7:return
        if known and not rate:return
        span_px=span*(t[-1]-t[0])
        radius=min(unit*(.092 if '승모' in part else .128),span_px*.37)
        if radius<7:return
        amount=min(cap*unit*.01,rate*.01*unit)
        count=max(3,int(round(.78*span_px/(.65*radius)))+1)
        sub=[]
        for q in np.linspace(.11,.89,count):
            u=t[0]+(t[-1]-t[0])*q
            core=(np.interp(u,t,v[:,1]),np.interp(u,t,v[:,2]))
            x,y=np.rint(core).astype(int);d=int(np.ceil(radius))+2
            shift=min(radius*.125,amount+np.interp(u,t,err)*.45) if amount else min(bump,np.interp(u,t,err)*.55)
            shift=max(0,shift)*np.sin(q*np.pi)**.68
            if shift<.12:continue
            if min(x,y,w-x-1,h-y-1)<d:continue
            # Protect shoulder tips, fingers, jewellery, hair, cloth outside the active region.
            if any(lm[i,2]>.55 and np.linalg.norm(lm[i,:2]-[x,y])<radius+unit*.055 for i in (11,12,15,16,17,18,19,20)):continue
            sl=np.s_[y-d:y+d+1,x-d:x+d+1]
            local=mask[sl];g=gray[sl];yy,xx=np.mgrid[-d:d+1,-d:d+1]
            circle=np.hypot(xx,yy)<radius+1
            if np.any(circle&(local!=cls)&(local!=0)):continue
            distance=norm[0]*xx+norm[1]*yy
            background=circle&(distance>max(4,radius*.24))&(local==0)
            if background.sum()<radius**2*.28:continue
            if g[background].std()>8 or (cv.Canny(g,30,75)[background]>0).mean()>.007:continue
            if cls==2 and np.any((g>240)&circle&(distance<-5)):continue
            p=np.array(core);target=p-norm*shift
            sub.append(dict(t='push',r=round(radius/w,6),p=.68,pts=np.round(np.r_[p,target]/w,7).tolist(),part=label,material=cls))
        if len(sub)<max(2,count*.45):
            alerts.append(label+' · 가림이나 배경선 확인, 변형 보류');return
        if max(np.linalg.norm(np.diff([z['pts'][:2] for z in sub],axis=0),axis=1))*w>radius*1.65:
            alerts.append(label+' · 외곽선 불연속, 변형 보류');return
        plans.extend(sub)
    for j,side in enumerate('LR'):
        shoulder=shoulders[j];sign=np.sign(shoulder[0]-mid[0])
        title='왼쪽 ' if sign<0 else '오른쪽 '
        if opts.get('trap',True) and abs(shoulder[0]-mid[0])>.33*unit:
            curve('승모근'+side,title+'승모근',np.array([mid[0],shoulder[1]]),np.array([sign,0]),np.array([0,-1]),unit,.13,.37,-.025,.47,2,1.4)
        if opts.get('arm',True):
            for ix,title2 in [(11,'상완'),(13,'아래팔')]:
                a,e=lm[ix+j],lm[ix+j+2];u=e[:2]-a[:2];length=float(np.linalg.norm(u))
                if min(a[2],e[2])<.58 or length<unit*.32 or u[1]<length*.52:continue
                n=np.array([u[1],-u[0]])*sign/length
                curve(title2+side,title+title2,a[:2],u/length,n,length,.13,.91,0,.38,2,1.55)
        if opts.get('waist',False) and min(lm[23:25,2])>.55:
            curve('허리화면 '+title.strip(),title+'드레스 허리',mid,(hips-mid)/trunk,np.array([sign,0]),trunk,.36,.84,.17,.85,4,1.6)
    return plans,alerts,spots
def gap(key,jpg):
    """Only for a byte-identical reference input. Report residual *normal* distance after alignment."""
    if key not in reference():return {}
    need(archive(),'원본 보관함을 먼저 연결하세요.')
    data=archive()/'설정/루이엔젤/학습/분석'
    sys.path.insert(0,str(H.parent/'tools'))
    import intent_learn as il
    target=media(key,2)
    with np.load(data/'intent/contour_data'/(key[1:].replace('-','_',1)+'.npz'))as z:
        m=il.P.imread(str(jpg));ref=il.P.imread(str(target))
        A,B,valid,num,hm=il.to_final_frame(m,ref)
        if num<30 or valid.mean()<.60:return dict(reason='구도 정합 부족 · 직접 대조 필요')
        ga,gb=[cv.cvtColor(v,cv.COLOR_BGR2GRAY)for v in (A,B)]
        flow=il.dense_flow(il.tone_match_gray(ga,gb,valid),gb)
        positions=z['P'];normals=z['N'];lm=z['lm'] if len(z['lm']) else None
        x,y=np.rint(positions).astype(int).T;x=x.clip(0,B.shape[1]-1);y=y.clip(0,B.shape[0]-1)
        good=valid[y,x]&z['ok'].astype(bool)
        discrepancy=np.abs((flow[y,x]*normals).sum(1))*float(z['full'])
        parts=defaultdict(list)
        for i in np.flatnonzero(good):
            name=il.part_of(z['cls'][i],y[i],x[i],lm,float(z['U']))
            if name in ('팔·손','목·어깨선','허리') and lm is not None:name=('왼쪽 'if x[i]<lm[11:13,0].mean() else '오른쪽 ')+name
            parts[name].append(discrepancy[i])
        return dict(tone=round(float(ga[valid].mean()-gb[valid].mean()),1),
                    normal={k:round(float(np.percentile(v,90)),1) for k,v in parts.items() if len(v)>24})

