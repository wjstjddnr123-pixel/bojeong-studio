"""Transfer measured edge motion in a local body coordinate system, never image pixels."""
from library import *
from collections import defaultdict
import louie
def borders(img,lab,lm):
    if lm is None or len(lm)<25 or min(lm[11:13,2])<.55:return
    h,w=lab.shape
    sh=lm[11:13,:2];mid=sh.mean(0);hip=lm[23:25,:2].mean(0)
    unit=float(np.linalg.norm(sh[0]-sh[1]))
    if unit<min(w,h)*.09 or unit>w*.82:return
    gray=cv.cvtColor(img,cv.COLOR_BGR2GRAY).astype(np.float32)
    for j in (0,1):
        s=sh[j];sign=np.sign(s[0]-mid[0])
        if not sign:continue
        side='왼쪽 ' if sign<0 else '오른쪽 '
        parts=[('승모근',np.array([mid[0],s[1]]),np.array([sign*unit,0]),np.array([0,-1]),.12,.40,-.05,.41,2)]
        for k,label in ((11,'상완'),(13,'아래팔')):
            a,c=lm[k+j],lm[k+j+2];u=c[:2]-a[:2];length=np.linalg.norm(u)
            if min(a[2],c[2])<.58 or length<unit*.29 or u[1]<.42*length:continue
            parts.append((label,a[:2],u,np.array([u[1],-u[0]])*sign/length,.12,.88,0,.45,2))
        if min(lm[23:25,2])>.6 and .65*unit<hip[1]-mid[1]<3*unit:
            parts.append(('드레스 허리',mid,hip-mid,np.array([sign,0]),.4,.84,.17,.85,4))
        for part,origin,delta,n,lo,hi,r0,r1,mat in parts:
            ts=np.linspace(lo,hi,51)
            off=np.arange(round(unit*r0),round(unit*r1))
            if len(off)<12:continue
            xy=np.rint(origin+ts[:,None,None]*delta+off[:,None]*n).astype(int)
            x,y=xy[:,:,0],xy[:,:,1];valid=(x>0)&(y>0)&(x<w-1)&(y<h-1)
            idx=(np.clip(y,0,h-1),np.clip(x,0,w-1))
            labels=np.where(valid,lab[idx],255);g=gray[idx]
            change=(labels[:,:-1]==mat)&(labels[:,1:]==0)
            pts=[]
            for i in np.flatnonzero(change.sum(axis=1)==1):
                e=change[i].argmax()+1
                if e<5 or e+5>=len(off) or np.any(labels[i,e-5:e]!=mat) or np.any(labels[i,e:e+5]):continue
                near=np.arange(max(2,e-round(.04*unit)),min(len(off)-2,e+round(.04*unit)+1))
                mag=np.abs(g[i,near+2]-g[i,near-2]);z=near[mag.argmax()]
                if mag.max()<12 or not valid[i,z]:continue
                pts.append([i,off[z],*xy[i,z]])
            if len(pts)<17:continue
            v=np.array(pts,dtype=float)
            for _ in range(2):
                err=v[:,1]-np.polyval(np.polyfit(v[:,0],v[:,1],2),v[:,0])
                v=v[np.abs(err)<max(4,.052*unit)]
                if len(v)<16:break
            if len(v)<16:continue
            length=np.linalg.norm(np.diff(v[:,2:],axis=0),axis=1)
            split=np.flatnonzero((np.diff(v[:,0])>4)|(length>max(7,.078*unit)))+1
            v=max(np.split(v,split),key=len)
            if len(v)>=16:yield side+part,unit,n,mat,v
def grayfit(p,shape):
    im=cv.imdecode(np.fromfile(p,np.uint8),cv.IMREAD_REDUCED_COLOR_2)
    if im is None or abs(im.shape[0]/im.shape[1]*shape[1]/shape[0]-1)>.025:return
    return cv.resize(im,shape[::-1],interpolation=cv.INTER_AREA)
def measure(files,src,mask,lm):
    if lm is None or not len(lm):return {}
    end=grayfit(files[-1],mask.shape)
    if end is None:return {}
    a,b=[cv.cvtColor(x,cv.COLOR_BGR2GRAY) for x in (src,end)]
    anchors=cv.goodFeaturesToTrack(a,350,.008,10)
    if anchors is None or len(anchors)<18:return {}
    moved,ok,_=cv.calcOpticalFlowPyrLK(a,b,anchors,None)
    good=ok.ravel()>0
    if good.sum()<15:return {}
    affine,inliers=cv.estimateAffinePartial2D(anchors[good],moved[good],ransacReprojThreshold=2)
    if affine is None or inliers.sum()<15 or inliers.mean()<.40:return {}
    h,w=a.shape
    aligned=cv.warpAffine(b,affine,(w,h),flags=cv.INTER_LINEAR|cv.WARP_INVERSE_MAP,borderMode=cv.BORDER_REFLECT)
    data={}
    for label,unit,n,mat,v in borders(src,mask,lm):
        p=v[:,2:].astype('float32').copy().reshape(-1,1,2)
        q,o,err=cv.calcOpticalFlowPyrLK(a,aligned,p,None,winSize=(19,19),maxLevel=2)
        back,valid,_=cv.calcOpticalFlowPyrLK(aligned,a,q,None,winSize=(19,19),maxLevel=2)
        distance=((q-p)[:,0,:]@n)/unit*100
        take=(o[:,0]>0)&(valid[:,0]>0)&(err[:,0]<17)&(np.linalg.norm((p-back)[:,0,:],axis=1)<1.2)&(np.abs(distance)<7)
        if take.sum()<max(12,.6*len(p)):continue
        med=float(np.median(distance[take]))
        if np.median(np.abs(distance[take]-med))>1.6:continue
        data[label]=round(med,4)
    return dict(pose=louie.vec(lm,w,h),zones=data)


def additional(files):
    try:
        import engine
        _,_,img,lab,lm,_=engine.probe(files[0])
        return measure(files,img,lab,lm)
    except (ValueError,cv.error):return {}
def propose(img,lab,lm,b,feat,existing,settings,exact='',requests=None):
    if lm is None:return [],['자세 기준점 미확인'],[]
    h,w=lab.shape;pose=louie.vec(lm,w,h);gray=cv.cvtColor(img,cv.COLOR_BGR2GRAY)
    candidates=defaultdict(list);notes=[];ops=[];spots=[]
    def collect(key,vec,item,weight):
        if not item.get('zones') or not pose or not item.get('pose'):return
        d=float(np.linalg.norm(np.subtract(item['pose'],pose))/2.2)
        dis=float(np.sqrt(np.mean(np.subtract(vec,feat)**2)))
        if d>1.15 or dis>1.15:return
        rank=weight*(.54*d+.46*dis)
        for part,v in item['zones'].items():candidates[part].append((rank,key,v))
    for k,v in MOTION.get(b,{}).items():collect(k,FEATURES[k],v,1.)
    for r in samples(b):
        if r['approved'] and r['mode']=='수정':collect(r['id'],r['feature'],r.get('motion',{}),.38 if r['direct'] else .63)
    edges=cv.Canny(gray,32,76)
    labels={m.get('part','팔')for m in existing}
    for part,unit,n,mat,v in borders(img,lab,lm):
        if part in labels or ('팔'in labels and '상완'in part):continue
        flag='waist' if mat==4 else 'trap' if '승모' in part else 'arm'
        if not settings.get(flag,flag!='waist'):continue
        proposal=(requests or {}).get(part)
        if proposal=='유지':continue
        cases=sorted(candidates[part])[:9]
        direct=[i for i in cases if i[0]<.002]
        if direct:
            rate=-direct[0][2]
            if rate<.14:continue
        else:
            if exact and not proposal:continue
            neg=[-r for d,k,r in cases if d<.80 and r<-.13]
            if not proposal and (len(neg)<3 or len(neg)<len(cases)*.37):continue
            rate=float(np.median(neg)) if neg else .4
            rate*=.72
        # Estimate the current contour's deviation and taper the entire stroke.
        t=v[:,0];u=(t-t[0])/(t[-1]-t[0])
        fit=np.polyval(np.polyfit(u,v[:,1],2),u)
        err=np.convolve(v[:,1]-fit,np.ones(5)/5,'same')
        if np.percentile(abs(err),90)>unit*.028:continue
        if not direct and not proposal and max(err)<.003*unit and rate<.35:continue
        span=float(np.linalg.norm(v[-1,2:]-v[0,2:]))
        rad=min(span*.28,unit*(.085 if flag=='trap' else .105))
        if rad<7:continue
        pts=[];sub=[]
        for q in np.linspace(.12,.88,max(4,round(span*.76/rad*1.45)+1)):
            p=np.array([np.interp(q,u,z)for z in v[:,2:].T])
            x,y=np.rint(p).astype(int);d=int(np.ceil(rad))+2
            if min(x,y,w-1-x,h-1-y)<d:break
            if any(lm[j,2]>.55 and np.linalg.norm(lm[j,:2]-p)<rad+unit*.035 for j in [11,12,15,16,17,18,19,20]):break
            sl=np.s_[y-d:y+d+1,x-d:x+d+1]
            yy,xx=np.mgrid[-d:d+1,-d:d+1];circle=xx**2+yy**2<rad**2
            local=lab[sl];g=gray[sl];outside=circle&(local==0)&((xx*n[0]+yy*n[1])>max(4,rad*.29))
            if np.any(circle&(local!=0)&(local!=mat)) or outside.sum()<.27*rad**2:break
            if g[outside].std()>8 or (edges[sl][outside]>0).mean()>.006:break
            if mat==2 and np.any(circle&(local==2)&(g>240)):break
            strength={'약하게':.65,'보통':1.,'강하게':1.18}.get(proposal,1.)
            shift=min(rad*.11,unit*.011,max(.18,rate*unit*.01*strength+.32*np.interp(q,u,err)))*np.sin(q*np.pi)**.8
            pts.append(p)
            sub.append(dict(t='push',r=round(rad/w,6),p=.63,pts=np.round(np.r_[p,p-n*shift]/w,7).tolist(),part=part,material=mat))
        else:
            if np.max(np.linalg.norm(np.diff(pts,axis=0),axis=1))>rad*1.55:continue
            ops+=sub
            center=pts[len(pts)//2]
            spots.append([part,float(center[0]/w),float(center[1]/h)])
            notes.append(part+' · '+('같은 사진 실측' if direct else 'AI 제안' if proposal else '유사 사례 '+str(len(neg))+'건')+' / 현재 윤곽 재측정')
            continue
        notes.append(part+' · 옷·관절 또는 배경 경계 보호로 보류')
    return ops,notes,spots

