from workspace import *
from datetime import datetime, timezone
import math
def now():return datetime.now(timezone.utc).isoformat()
def markset(day):
    data=day/'HTML/자료'
    rows={a['mk']:a for a in js(data/'data.js') if a.get('mk')}
    view=data/'비교'
    defs=view/'suggest.js'
    src=(defs if defs.exists() else view/'index.html').read_text()
    choices={}
    if 'const choices=' in src:
        choices={v['id']:v['options'] for v in json.JSONDecoder().raw_decode(src.split('const choices=',1)[1])[0].values()}
    return rows,choices
def validate(key,m,rows,choices):
    need(key in rows or key in choices)
    if m is None:return
    memo=m.get('memo','');at=m.get('t','')
    need(isinstance(memo,str) and len(memo)<=300 and isinstance(at,str) and len(at)<=48)
    if key in choices:
        need(memo in choices[key])
        return dict(id=key,memo=memo,t=at,strokes=[])
    row=rows[key]
    w,h=(1067,1600) if row['k'][0]=='D' else tuple(map(int,re.findall('[0-9]+',row['size'])))
    need((m['w'],m['h'])==(w,h))
    strokes=[];bounds=[]
    need(isinstance(m['strokes'],list) and len(m['strokes'])<=4000)
    for s in m['strokes']:
        p=s['p'];width=s['s']
        need(type(width) in (int,float) and 0<width<=1 and type(p)==list and 2<=len(p)<=40000 and len(p)%2==0)
        need(all(type(v) in (float,int) and 0<=v<=1 for v in p))
        line=dict(p=p,s=width)
        if s.get('color') in ['#ff2929','#2985ff','#ffda28']:line['color']=s['color']
        strokes.append(line)
        x=p[::2];y=p[1::2]
        bounds.append([math.floor(min(x)*w),math.floor(min(y)*h),math.ceil(max(x)*w),math.ceil(max(y)*h)])
    return dict(cut=row['n'],num=row['num'],folder=row['g'],w=w,h=h,v=int(m.get('v',row['v'])),t=at,memo=memo,strokes=strokes,bounds=bounds)
def records(name,change=None,staged=None):
    day=staged or job(name);path=safe(day,'펜기록.json')
    with mutex('기록'):
        data=read(path)
        if data is None:
            data=dict(format='venus-pen-1' if name=='1219_비너스_2' else 'review-pen-1',project=name,cuts=read(day/'HTML/자료/marks.json',{}))
        need(data['project']==name and type(data['cuts'])==dict)
        cuts=data['cuts']
        choices=data.setdefault('choices',{})
        if change is None:
            if not path.exists():atomic(path,dump(data))
            return {**cuts,**choices}
        rows,opts=markset(day)
        key=change['key'];m=validate(key,change['mark'],rows,opts)
        dest=choices if key in opts else cuts
        if m is None:dest.pop(key,None)
        else:dest[key]=m
        data['savedAt']=now()
        atomic(path,dump(data))
        return {'ok':True}
