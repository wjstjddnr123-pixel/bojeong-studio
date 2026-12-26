"""Use the real comparison page while the Photoshop worker is still rendering."""
from library import *
import pipeline as p,records as marks
from PIL import Image
def folder(name):return p.path(name)/'진행검수'
def refresh(name):
    a=p.get(name);rows=[];areas={};questions={}
    dest=folder(name)
    stamp=dest/'count'
    ready=[r for r in a['rows'] if 'result' in r]
    need(ready,'첫 컷 처리 중입니다.')
    if read(stamp,-1)==[len(ready),'native124']:return dest
    for r in ready:
        s=r['result'];n=r['n'];k=r['k'];w,h=s['w'],s['h']
        pts=[[label,round(x*w),round(y*h),3.4]for label,x,y in s.get('spots',[])]
        pos=[w//2,h//2,1]
        areas[n]=dict(boxes=[['전체 구도',*pos],*pts,['중앙',w//2,h//2,3]],fabric=1+len(pts),pin=r['sample'])
        title=s['tag']+' · '+('보정 시안' if s['moves'] or s['patches'] or s.get('tones') or s.get('ceiling') or s.get('referenceCurve') or s.get('exposureCurve') or s.get('healing') else '원본 유지')
        memo=' · '.join(filter(None,[s['memo'],*s['alerts']]))
        reviews=s.get('qa',{}).get('reviews',[])
        if s.get('postReview') or (reviews[-1]['verdict']!='승인' if reviews else s['alerts']):questions[n]=dict(id='q'+k,title=title,note=memo,pos=pts[0][1:] if pts else pos,options=['추가 수정','현재 유지','판단 보류'])
        rows.append(dict(k=k,n=n,g=r['g'],num=r['stem'],product=r['group'],v=1,w=w,h=h,title=title,note=memo,size=f'{w} × {h}',mk='fashion_'+r['g']+'_'+r['stem'],hub=True,url='#'))
    p.template(a,dest,rows,{},areas,questions)
    page=dest/'HTML/자료/비교/index.html'
    s=page.read_text().split('<script src="../open-psd.js"')[0]
    s=s.replace('3 최종본','3 보정 시안').replace('2 직전 완성본','2 이보토 입력').replace('파일 대조 완료','진행 중 검수')
    s=s.replace('maxlength="3"','maxlength="120"').replace('if(q.length!==3)return;','if(!q)return;').replace('t.num===q','(t.num===q||t.num.match(/\\d+/g)?.includes(q))')
    s=s.replace('function go(k){show(subset[(subset.indexOf(row)+k+subset.length)%subset.length])}', 'function go(k){show(items[(items.indexOf(row)+k+items.length)%items.length])}')
    s=s.replace('</head>','<style>.note8,header>a,#liquify,#four{display:none!important}</style></head>')
    s+='<script src="/ui/rolling.js"></script></body></html>'
    atomic(page,s)
    pen=page.parent/'pen.js'
    atomic(pen,pen.read_text().replace('const rows = new Map(items.map','const rows = window.livePens = new Map(items.map'))
    atomic(stamp,dump([len(rows),'native124']));return dest
def saving(name,req=None):
    with mutex('진행검수'):
        if name in p.srv.projects:return marks.records(name,req)
        dest=refresh(name)
        return marks.records(name,req,staged=dest)
def status(name,count=None):
    with mutex('진행검수'):
        a=p.get(name);done=name in p.srv.projects
        if count and count==sum('result'in r for r in a['rows']):
            return dict(total=len(a['rows']),done=done,state=a['state'])
        data=refresh(name)/'HTML/자료'
        rows=js(data/'data.js')
        choices=json.JSONDecoder().raw_decode((data/'비교/suggest.js').read_text().split('const choices=',1)[1])[0]
        return dict(total=len(a['rows']),done=done,rows=rows,areas=js(data/'비교/areas.js'),choices=choices,state=a['state'])
def send(h,uri):
    name,rel=uri[len('/live/'):].split('/',1)
    need(p.dates.valid(name))
    with mutex('진행검수'):
        if rel in ('portable.js','비교/pen.js','비교/index.html','비교/areas.js','비교/suggest.js','비교/items.js'):
            f=refresh(name)/'HTML/자료'/rel
            if f.name=='portable.js':f=p.embedded_script(f.read_text()).encode()
            return h.send(f,('text/html' if rel.endswith('html') else 'text/javascript')+'; charset=utf-8')
        m=re.fullmatch(r'비교/(full|preview|thumb)/([0-9]{4})_([apm])\.jpg',rel);need(m)
        quality,n,side=m.groups()
        a=p.get(name);r=next(r for r in a['rows'] if r['n']==n and 'result'in r)
        if name in p.srv.projects:
            f=Cut(name,r['k']).image(side)
        else:
            f=p.path(name)/'시안'/r['k']/('out.jpg' if side=='m' else 'input.jpg')
            if side=='p' and r.get('comparison'):
                f=Path(r['comparison'])
                need([f.stat().st_size,f.stat().st_mtime_ns]==r['refSignature'],'기존 완료본이 바뀌었습니다.')
            if side=='a' and a['raw']:
                src=Path(r['src'])
                if src.suffix.lower() in ('.jpg','.jpeg') and src.is_file() and [src.stat().st_size,src.stat().st_mtime_ns]==r['signature']:
                    with Image.open(src)as im:
                        if im.size==(r['result']['w'],r['result']['h'])and im.getexif().get(274,1)==1:f=src
        stream=f.open('rb')
    with stream:
        if quality=='full':return h.send(stream.read(),'image/jpeg')
        with Image.open(stream)as im:
            size=460 if quality=='thumb' else 1800
            im.draft('RGB',(size,size));im.thumbnail((size,size));buf=io.BytesIO();im.save(buf,'JPEG',quality=94,icc_profile=im.info.get('icc_profile'))
            return h.send(buf.getvalue(),'image/jpeg')

