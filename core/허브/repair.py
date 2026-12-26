"""Geometry validation for model-defined Photoshop controls only."""
from library import *
import director as d, curves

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

def add_healing(cfg,change,settings):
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
