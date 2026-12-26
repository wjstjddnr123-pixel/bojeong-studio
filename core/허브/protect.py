"""Bound automatic Photoshop displacements to measured contours. Does not render pixels."""
import numpy as np, cv2 as cv,struct
def masks(cfg,lab):
    h,w=lab.shape;sections={}
    for op in cfg['moves']:
        label=op['part']
        m=sections.setdefault(label,np.zeros_like(lab))
        cv.fillPoly(m,[np.int32(np.array(op['region'])*[w,h])],1)
    for m in sections.values():
        for p in cfg['freeze']:cv.fillPoly(m,[np.int32(np.array(p)*[w,h])],0)
    return sections
def constrain(args,sections):
    if not sections:return
    W,H=args['w'],args['h']
    valid=np.maximum.reduce(list(sections.values()))
    weight=cv.distanceTransform(valid,cv.DIST_L2,5)/max(4,valid.shape[1]*.006)
    t=np.minimum(weight,1);a=cv.resize(t*t*(3-2*t),(W,H),interpolation=cv.INTER_LINEAR)
    ptr=np.memmap(args['map'],mode='r+',dtype='uint8',offset=struct.calcsize('>4sH6xHIIHHIIIH'),shape=(3,H,W))
    for i in (0,1):ptr[i]=np.rint(128+(ptr[i].astype(np.float32)-128)*a).astype('uint8')
    ptr.flush()
def inspect_protection(cfg,lab,old,new,sections,detail):
    h,w=lab.shape
    changed=np.max(np.abs(old-new),axis=2)
    allowed=np.zeros_like(lab);bad=set()
    for label,m in sections.items():
        allowed|=m
    for x,y,r in detail:
        xx,yy=int(x*w),int(y*h)
        cv.circle(allowed,(xx,yy),round(r*w*2)+3,1,-1)
        a=old[yy-5:yy+6,xx-5:xx+6];b=new[yy-5:yy+6,xx-5:xx+6]
        if a.std()>4 and b.std()<a.std()*.48:bad.add('잡티')
    for shape in cfg.get('healing',[]):
        cv.fillPoly(allowed,[np.int32(np.array(shape)*[w,h])],1)
    for tone in cfg['tones']:
        m=np.zeros_like(lab)
        cv.fillPoly(m,[np.int32(np.array(tone['region'])*[w,h])],1)
        d=round(tone['feather']*w*3)
        allowed|=cv.dilate(m,np.ones((2*d+1,2*d+1),'uint8'))
    for x,y,r,b in cfg.get('ceiling',[]):
        cv.rectangle(allowed,(round(x*w)-4,round(y*h)-4),(round(r*w)+4,round(b*h)+4),1,-1)
    outside=cv.dilate(allowed,np.ones((5,5),'uint8'))==0
    for p in cfg['freeze']:
        m=np.zeros_like(lab)
        cv.fillPoly(m,[np.int32(np.array(p)*[w,h])],1)
        outside|=cv.erode(m,np.ones((3,3),'uint8'))>0
    if np.any((changed>9)&outside):bad.add('범위 밖')
    return bad
