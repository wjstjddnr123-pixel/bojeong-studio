"""Fit a small motion prior from approved statistics. Measure only AI-selected input samples."""
import math
from collections import defaultdict
import numpy as np
from PIL import Image

PARTS=('승모근','상완','아래팔','드레스 허리')

def observations(db):
    for item in db.values():
        frame=item['note'].split(' · ')[0].split('(')[0]
        for zone,v in item['zones'].items():
            p=zone.partition(' ')[2]
            # Learn amount conditional on an inward edit. The AI still decides whether to edit.
            if p in PARTS and isinstance(v,(int,float)) and .25<=-v<=5:
                yield item['id'].partition('-')[0],p,frame,math.log(-v)

def fit(data):
    groups=defaultdict(list)
    for _,part,frame,v in data:
        groups[part,''].append(v)
        if frame and part!='승모근':groups[part,frame].append(v)
    weights={}
    for key,values in groups.items():
        source=groups[key[0],'']
        if len(source)<8:continue
        # Partial pooling for less frequent poses and a robust cap on the long tail.
        weight=len(values)/(len(values)+14.)
        center=(1-weight)*np.mean(source)+weight*np.mean(values)
        weights[key]=(round(math.exp(center),4),len(values))
    return weights

def adjust(cfg,db,meter):
    model=fit(observations(db))
    reports=[]
    span=meter['span']/1000
    if not .06<=span<=.9:return reports
    for op in cfg['moves']:
        part=op['part'].partition(' ')[2]
        if part=='허리':part='드레스 허리'
        if (part,'') not in model or op['t']!='curve':continue
        # Choose framing by the AI's anonymous nearest examples.
        frames=[x['note'].split(' · ')[0].split('(')[0] for x in cfg['refs']]
        nearest=[model[part,f][0] for f in frames if (part,f) in model]
        rate=float(np.median(nearest)) if nearest else model[part,''][0]
        pts=np.asarray(op['knots'],dtype=float)
        delta=pts[:,2:]
        mag=np.linalg.norm(delta,axis=1)
        i=int(mag.argmax())
        if mag[i]<.0005:continue
        dx,dy=delta[i]
        if part=='승모근':
            if dy<=0:continue
        elif dx*(1 if op['part'].startswith('왼쪽 ') else -1)<=0:continue
        # A peak on a smooth curve is larger than its measured regional mean.
        expected=1.55*span*rate/100
        gain=min(1.24,max(.84,(expected/mag[i])**.40),min(.016,op['r']*.28)/mag[i])
        # Cropped shoulders cannot establish an anatomical scale. Keep the AI's
        # intrinsic scale where the two joints are not reliably visible.
        if meter['crop']=='디테일':gain=1.
        delta*=gain
        pts[[0,-1],2:]=0
        op['knots']=pts.tolist()
        x,y,u,v=pts[i]
        op['pts']=[float(t)for t in (x,y,x+u,y+v)]
        reports.append([op['part'],round(rate,4),round(gain,4),model[part,''][1]])
    return reports

def measurements(src,meter):
    readings={}
    with Image.open(src)as image:
        image.draft('RGB',(680,800))
        image=image.convert('L')
        w,h=image.size
        # In backlit full-length views the model's wall points may exclude the whole window.
        # Use the broad field only when the selected skin and cloth are both in shade.
        if meter['crop']=='전체':
            scene=np.asarray(image.resize((120,160),Image.Resampling.BOX))
            readings['scene']=round(float(np.median(scene)),1)
        for field in ('wall','skin','white'):
            pts=meter[field][:16]
            r=max(2,round(min(w,h)*(.025 if field=='wall' else .009)))
            samples=[]
            for x,y in zip(pts[::2],pts[1::2]):
                if not (0<=x<=1000 and 0<=y<=1000):continue
                i,j=round(x*w/1000),round(y*h/1000)
                box=(max(0,i-r),max(0,j-r),min(w,i+r),min(h,j+r))
                samples.append(float(np.median(np.asarray(image.crop(box)))))
            if len(samples)>=2:readings[field]=round(float(np.median(samples)),1)
    return readings

def apply(src,cfg,db,raw):
    m=raw['meter']
    cfg['motionFit']=adjust(cfg,db,m)
    a=measurements(src,m)
    cfg['metering']=dict(readings=a,mode=m['mode'],crop=m['crop'])
    cfg.pop('exposureCurve',None)
    if m['mode']=='유지' or raw['midtones']<0:return
    if 'wall' in a and 'skin' in a:
        # General studio lighting rule. No filenames or per-image overrides.
        wall=a['wall']
        if a.get('scene',wall)>wall and a.get('white',225)<190 and a['skin']<130:
            wall=max(wall,min(a['scene'],wall+55))
            cfg['metering']['backlit']=True
        lift=int(np.clip(10+.24*(150-wall)+.13*(161-a['skin']),2,28))
    else:lift=int(np.clip(round(raw['midtones']/.35),0,26))
    if m['crop']=='디테일':lift=min(8,lift)
    if m['mode']=='감소':lift=round(lift*.55)
    if not lift:return
    top=int(np.clip((225-a.get('white',225))*.30,-7,7))
    cfg['exposureCurve']=[[0,0],[29,29+round(lift*.38)],[92,92+lift],
        [152,152+round(lift*.88)],[200,200+round(lift*.31+top*.48)],[231,231+top],[252,251],[255,255]]
    cfg['exposureOpacity']=35
    # The archived 35% studio curve was a normal RGB layer, not a luminosity composite.
    cfg['studioRGB']=True
    cfg['metering']['lift']=lift
