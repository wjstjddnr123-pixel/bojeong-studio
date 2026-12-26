"""Portable lossless features. The archive is an optional read-only source."""
import csv,io,datetime,uuid,sys,pathlib,gzip,math,zipfile
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"지원"))
from workspace import *
import cv2 as cv,numpy as np
H=Path(__file__).resolve().parent
WORK=CFG/'작업'/'허브'
LIB=ROOT/'학습'
L='루이엔젤';V='비너스'
BASE={};FEATURES={};META={};STYLE={};EVAL={};MOTION={}
def zone_names(b,zones):
    if b!=V:return dict(zones)
    return {k.replace('드레스 허리','허리'):v for k,v in zones.items()}

def require_source(b,paths):
    for path in paths:
        if not path:continue
        for part in Path(norm(path)).parts:
            names={n for n in (L,V) if n in part}
            if names and names!={b}:
                raise ValueError('선택한 브랜드와 입력 경로가 다릅니다. '+part+' 폴더를 확인하세요.')

def archive():
    f=CFG/'원본위치.txt'
    if f.exists() and f.read_text().strip():return Path(f.read_text().strip())
def index():
    for d in (BASE,FEATURES,META,STYLE,EVAL):d.clear()
    MOTION.clear()
    source=archive()
    for b in (L,V):
        f=LIB/b/'기준.json.gz'
        if not f.exists():continue
        data=json.loads(gzip.decompress(f.read_bytes()))
        need(data['v']==1 and data['brand']==b,'학습 기준 형식을 확인하세요.')
        m=LIB/b/'윤곽.json.gz'
        if m.is_file():MOTION[b]=json.loads(gzip.decompress(m.read_bytes()))
        ids={row['id'] for row in data['items']}
        need(len(ids)==len(data['items']) and all(re.fullmatch(r'L[0-9]+-IMG_[0-9]+' if b==L else r'V[0-9]+-[0-9]+|B[0-9]+',key) for key in ids),'브랜드별 학습 식별자를 확인하세요.')
        need(set(MOTION.get(b,{}))<=ids,'윤곽에 다른 학습 사례가 있습니다.')
        for entry in MOTION.get(b,{}).values():
            entry['zones']=zone_names(b,entry['zones'])
        if b==L:STYLE.update(data['style']);EVAL.update(data['eval'])
        for row in data['items']:
            require_source(b,[p for _,p in row['links']])
            k=row['id'];META[k]=row['links'];FEATURES[k]=row['feature']
            files=[safe(source,p) for sig,p in META[k]] if source and source.is_dir() else []
            BASE[k]=(b,files if all(f.is_file() for f in files) else [],row['title'],row['note'])
def train():return FEATURES
def catalog(b):
    need(b in brands);return LIB/b/'추가.json.gz'
def samples(b=None):
    if b is None:return [r for b in list(brands) for r in samples(b)]
    p=catalog(b)
    rows=json.loads(gzip.decompress(p.read_bytes())) if p.exists() else []
    need(all(r.get('brand')==b for r in rows),'다른 브랜드의 추가 사례가 있습니다.')
    return rows
def save_rows(b,rows):
    p=catalog(b);p.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=p.parent,delete=False) as f:
        f.write(gzip.compress(dump(rows).encode(),compresslevel=5,mtime=0))
        f.flush();os.fsync(f.fileno())
    os.replace(f.name,p)
def cards():
    from louie import describe
    return [dict(id=k,brand=b,title=t,note=describe(k) if b==L else n,source='기준',linked=bool(files),stages=['촬영본','이보토','완성본']) for k,(b,files,t,n)in BASE.items()]+[{k:v for k,v in r.items() if k not in ('feature','sha','sourceHashes')}for r in samples()]
def media(key,ix):
    need(key in BASE and 0<=ix<3 and BASE[key][1],'원본 보관함을 연결하세요.')
    f=BASE[key][1][ix];need(sha(f)==META[key][ix][0],'보관함 파일이 바뀌었습니다.');return f

def image(f):
    data=np.fromfile(f,np.uint8)
    b=cv.imdecode(data,cv.IMREAD_REDUCED_COLOR_8)
    need(b is not None,'이미지를 읽을 수 없습니다.')
    return b
def feature(f):
    b=image(f)
    # Low frequency silhouette, gradient energy, per-channel light. No face features.
    gray=cv.cvtColor(b,cv.COLOR_BGR2GRAY).astype('float32')
    e=cv.magnitude(cv.Sobel(gray,-1,1,0),cv.Sobel(gray,-1,0,1))
    def vec(x):
        v=cv.resize(x,(10,14),interpolation=cv.INTER_AREA).ravel()
        return (v-v.mean())/max(1,v.std())
    return np.r_[vec(gray),vec(e)*.65,b.mean((0,1))/24,b.shape[0]/b.shape[1]*4].round(3).tolist()
def matches(f,b,limit=4):
    x=np.array(feature(f))
    table=FEATURES
    pool=[(k,table[k],note,1.0)for k,(bb,imgs,t,note) in BASE.items() if b==bb and k in table]
    for item in samples(b):
        if item['brand']==b and item.get('approved') and item.get('feature'):pool.append((item['id'],item['feature'],item['note'],.54 if item.get('direct') else .8))
    out=[]
    for k,z,note,w in pool:
        distance=float(np.sqrt(np.mean((x-z)**2)))
        out.append(dict(id=k,note=note,distance=round(distance,3),rank=distance*w))
    return sorted(out,key=lambda v:(v['rank'],v['id'] in BASE))[:limit]
def add_case(b,title,note,mode,files,approved=False,direct=False):
    need(isinstance(title,str) and len(files)==2)
    need(b in brands and mode in ('수정','유지') and isinstance(note,str) and 0<len(note.strip())<=1000 and 0<len(title)<=200)
    from PIL import Image
    for f in files:
        need(f.is_file() and not f.is_symlink() and f.stat().st_size<=100*1024**2)
        with Image.open(f)as im:
            need(im.format=='JPEG' and im.width*im.height<120000000);im.verify()
    signs=[sha(p)for p in files]
    row=dict(brand=b,sha=signs,note=note,mode=mode,title=title,feature=[],direct=direct,tone=[])
    rows=samples(b)
    if not insert(rows,b,row,approved):return False
    save_rows(b,rows);return True
def insert(rows,b,r,approved=False):
    need(r['brand']==b and r['mode'] in ('수정','유지'))
    need(all(isinstance(r[k],str) and 0<len(r[k].strip())<=n for k,n in [('title',200),('note',1000)]))
    signs=r['sha'];need(type(signs)==list and len(signs)==2 and all(re.fullmatch('[a-f0-9]{64}',x)for x in signs))
    for field,n in [('feature',284),('tone',3)]:
        arr=r[field];need(type(arr)==list and len(arr)in (0,n) and all(type(x)in (float,int) and math.isfinite(x) and abs(x)<=500 for x in arr))
    key=hashlib.sha256(dump([b,*signs,r['mode'],r['note']]).encode()).hexdigest()
    if any(a['id']==key for a in rows):return False
    conflict=any(a['sha'][0]==signs[0] and (a['sha']!=signs or a['mode']!=r['mode']) for a in rows)
    motion=r.get('motion',{})
    if motion:
        need(type(motion)is dict and set(motion)=={'pose','zones'} and len(motion['pose'])in (0,28))
        need(type(motion['zones'])is dict and len(motion['zones'])<=8 and all(re.fullmatch('(왼쪽|오른쪽) (승모근|상완|아래팔|허리|드레스 허리)',k) for k in motion['zones']))
        need(all(type(x)in(int,float) and abs(x)<50 for x in [*motion['pose'],*motion['zones'].values()]))
    if motion:motion=dict(motion,zones=zone_names(b,motion['zones']))
    origin=r.get('sourceHashes',signs)
    need(type(origin)is list and 1<=len(origin)<=400 and all(type(s)is str and re.fullmatch('[a-f0-9]{64}',s)for s in origin))
    kind=r.get('kind','전후 사진')
    need(type(kind)is str and len(kind)<=50)
    rows.append(dict(id=key,kind=kind,sourceHashes=origin,motion=motion,approved=bool(approved and not conflict),conflict=conflict,direct=r.get('direct') is True,source='추가',linked=False,stages=[],**{k:r[k] for k in ('brand','title','feature','note','mode','sha','tone')}))
    return True
def approve(key,value):
    need(type(value)is bool)
    b=next(x['brand']for x in samples() if x['id']==key)
    rows=samples(b);r=next(x for x in rows if x['id']==key)
    if value:need(not any(x['approved'] and x['sha'][0]==r['sha'][0] and (x['sha']!=r['sha'] or x['mode']!=r['mode']) for x in rows),'기존의 다른 결과가 승인돼 있습니다. 승인을 먼저 해제하세요.')
    r.update(approved=value);save_rows(b,rows)
def export_cases(b):
    rows=samples(b);need(rows,'추가 사례가 없습니다.')
    file=ROOT/'전달용'/(b+'_추가학습.zip');file.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=WORK)as d:
        tmp=Path(d)/'cases.zip'
        with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED)as z:z.writestr('cases.json',dump(rows))
        os.replace(tmp,file)
    return file
def import_cases(file,b):
    with zipfile.ZipFile(file)as z:
        need(z.namelist()==['cases.json'] and z.getinfo('cases.json').file_size<=64000000,'사진을 제외한 새 학습 ZIP을 선택하세요.')
        extras=json.loads(z.read('cases.json'));need(type(extras)==list)
    rows=samples(b);n=sum(insert(rows,b,r)for r in extras)
    if n:save_rows(b,rows)
    return dict(added=n,duplicates=len(extras)-n)

