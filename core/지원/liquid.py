from publish import *
import cv2 as cv,struct,math
cv.setNumThreads(1)
here=SUP
def makefolder(p):p.mkdir(exist_ok=True,parents=True);return p
areasKo=dict(auto='자동',arm='팔',shoulder='어깨',waist='허리·복부',fabric='의상',background='배경',other='기타')
def require(x,reason='요청 값을 확인해 주세요.'):
 if not x:raise ValueError(reason)
def checked(draft,h,w):
 def number(v,a,b):
  require(type(v) in [int,float] and math.isfinite(v) and a<=v<=b)
  return v
 area=draft['area'];require(area in areasKo)
 amount=number(draft['amount'],0,100)
 result=[];ops=draft['ops'];require(type(ops)==list and len(ops)<=1000)
 for op in ops:
  t=op['t'];require(t in ['push','pucker','bloat','smooth','recon','freeze','thaw'])
  r=number(op['r'],.002,.3);p=number(op['p'],.05,1)
  xy=op['pts'];require(type(xy)==list and 2<=len(xy)<=8000 and not len(xy)%2)
  pts=[number(v,-.101,h/w+.102 if i%2 else 1.101) for i,v in enumerate(xy)]
  result.append(dict(t=t,r=r,p=p,pts=pts))
 return dict(amount=amount,area=area,ops=result)

def pose(c):
 if not c.pose.exists():return []
 with np.load(c.pose) as z:lm=z['lm'][:,:2];width=z['lab'].shape[1]
 L,R=lm[11:13];dist=max(40,np.linalg.norm(R-L))
 return np.clip(np.r_[(L-R)/dist,(lm[13:15]-lm[11:13]).flatten()/dist,(lm[23:25].mean(0)-lm[11:13].mean(0))/dist,dist/width],-4,4).round(4).tolist()

def suggest(c):
 p=pose(c)
 if not p:return ''
 scores=[]
 for f in (CFG/brand(c.name)/'최우선').glob('*.json'):
  a=read(f)
  if not a.get('active',True):continue
  if (a.get('project'),a.get('key'))==(c.name,c.key) or len(a.get('pose',[]))!=len(p):continue
  score=np.linalg.norm(np.asarray(p)-a['pose'])
  if score<1.1:scores.append((score,-a['v'],a['summary']))
 return '비슷한 자세의 직접 수정 사례 · '+min(scores)[2] if scores else ''
def generate(work,c,draft,side):
 k=c.key
 src=c.psd
 if side=='p':
  need(c.can_previous(),'직전 PSD가 없는 사진입니다. 3번에서 시작하세요.')
  src=c.prev
 t=dict(jpg=c.jpg,num=c.info['num'])
 src=str(src)
 dest=makefolder(work/'ctrl');out=makefolder(work/'out');
 W,H=Image.open(t['jpg']).size;length=max(W,H)
 buf=subprocess.run([shutil.which('node') or '/usr/local/bin/node',str(here/'replay.mjs')],input=dump(dict(w=W,h=H,**draft)).encode(),capture_output=True,timeout=35,check=True).stdout
 gw,gh=[max(8,int(.5+640*n/length)) for n in [W,H]]
 raw=np.frombuffer(buf,dtype='<f4').reshape(2,gh,gw)
 effect=np.hypot(*raw);peak=float(effect.max())
 require(.12<peak<length*.32,'변형량이 너무 작거나 큽니다. 브러시를 확인해 주세요.')
 factor=max(1,math.ceil(peak/1.24))
 Y,X=np.where(effect>.001)
 l,r=max(0,(X.min()-3)/gw),min(1,(X.max()+4)/gw)
 top,bottom=max(0,(Y.min()-3)/gh),min(1,(Y.max()+4)/gh)
 box=[int(l*W),int(top*H),math.ceil(r*W),math.ceil(bottom*H)]
 mp=dest/(k+'.psd')
 with mp.open('wb') as fp:
  fp.write(struct.pack('>4sH6xHIIHHIIIH',b'8BPS',1,3,H,W,8,3,0,0,0,0))
  for ch in raw:
   field=cv.resize(ch,(W,H),interpolation=cv.INTER_LINEAR)
   fp.write(np.rint(128+field*(100/factor)).clip(0,255).astype('uint8').tobytes())
  fp.write(bytes(W*H))
 spot=[round(v*1600/length)for v in ((l+r)*W/2,(top+bottom)*H/2,max(.08*length,(r-l)*W,(bottom-top)*H)*.71)]
 if c.pose.exists():
  with np.load(c.pose) as z:lm=z['lm'][:,:2];width=z['lab'].shape[1];sides=lm[11:13]
 def part(op):
  if draft['area']!='auto':return draft['area']
  if not c.pose.exists():return 'other'
  mid=np.array(op['pts'][:2])*width
  width0=max(60,np.linalg.norm(sides[1]-sides[0]))
  if min(np.linalg.norm(mid-p)for p in [*sides,sides.mean(0)])<width0*.27:return 'shoulder'
  for i in [11,12,13,14]:
   u=lm[i+2]-lm[i];q=mid-lm[i]
   if np.linalg.norm(q-u*np.clip(q@u/max(1,u@u),0,1))<width0*.23:return 'arm'
  if np.linalg.norm(mid-(lm[23:25].mean(0)*.68+sides.mean(0)*.32))<width0*.62:return 'waist'
  return 'other'
 edits=[]
 for op in draft['ops']:
  if op['t'] in ('freeze','thaw'):continue
  u=op['pts'];edits.append(dict(part=part(op),tool=op['t'],r=op['r'],dx=u[-2]-u[0],dy=u[-1]-u[1]))
 name=' · '.join(dict.fromkeys(areasKo[e['part']] for e in edits))
 a=dict(k=k,manual=True,v=False,w=W,h=H,src=src,psd=str(out/(k+'.psd')),jpg=str(out/(k+'.jpg')),spot=spot,factor=factor,name=('2번 직전본' if side=='p' else '3번 최종본')+' 기준 · '+name,map=str(mp),box=box)
 (dest/(k+'.json')).write_text(dump(a))
 return dict(key=k,priority='highest',project=c.name,pose=pose(c),edits=edits,strokes=draft,peak=peak,summary=f"{t['num']}번 {name} {len(edits)}획",size=[W,H])
def render(work,k):
 js='var detailFolder='+dump(str(work))+',detailCuts='+dump([k])+';$.evalFile(File('+dump(str(here/'run.jsx'))+'));'
 sc='with timeout of 190 seconds\ntell application id "com.adobe.Photoshop" to do javascript '+dump(js)+'\nend timeout'
 proc=subprocess.run(['/usr/bin/osascript','-e',sc],capture_output=True,text=True,timeout=200)
 require(proc.returncode==0 and k+' OK' in proc.stdout,'Photoshop에서 해당 PSD가 열려 있는지, 자동화 권한이 있는지 확인해 주세요.')
def current(c,side):
    path=safe(c.work,'시안/'+c.key+'-'+side+'.json')
    old=read(path)
    if old and old.get('v')==c.version:return path,old
    return path,dict(v=c.version,rev=0,draft=None)
def handle(action,name,q):
    with mutex('시안'):
        c=Cut(name,q['key'])
        need(not c.key.startswith('B'),'별도 기준 비교 화면입니다.')
        if action=='state':
            _,a=current(c,'m');_,b=current(c,'p')
            return dict(v=c.version,rev=a['rev'],draft=a['draft'],previous={'rev':b['rev'],'draft':b['draft']},
                        last='p' if b.get('time',0)>a.get('time',0) else 'm',hint=suggest(c),canPrevious=c.can_previous())
        side=q['side'];need(side in ('m','p'))
        path,a=current(c,side)
        need(q['v']==c.version and q['rev']==a['rev'],'다른 창에서 갱신되었습니다. 새로고침하세요.')
        if action=='save':
            with Image.open(c.jpg) as im:w,h=im.size
            draft=checked(q,h,w)
            need(len(dump(draft).encode())<4000000,'시안 크기가 너무 큽니다.')
            a.update(time=time.time(),side=side,rev=a['rev']+1,draft=draft,stamp=c.signature())
            atomic(path,dump(a));return {'rev':a['rev']}
        need(not c.locked,'362번 사용자 완성본은 보존합니다.')
        need(action=='apply' and a.get('draft') and a.get('stamp')==c.signature(),'기준본을 다시 확인하세요.')
        with session(c) as work:
            need(a['stamp']==c.signature())
            note=generate(work,c,a['draft'],side)
            render(work,c.key)
            note.update(side=side,v=a['v'],rev=a['rev'])
            return publish(c,work,work/'out'/(c.key+'.psd'),work/'out'/(c.key+'.jpg'),a['stamp'],'리퀴파이 직접 적용 · '+note['summary'],note)
