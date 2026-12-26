"""Display names are independent of immutable folder IDs."""
from library import *
from dates import brands,registry
def listing():
    saved=read(registry(),{})
    return [dict(id=b,name=saved.get(b,{}).get('name',b),hidden=saved.get(b,{}).get('hidden',False),
                 count=sum(x[0]==b for x in BASE.values())+sum(bool(x['approved'])for x in samples(b))) for b in list(brands)]
def manage(q):
    with mutex('브랜드'):
        data=read(registry(),{})
        kind=q['action'];uid=q.get('id','')
        if kind in ('add','rename'):
            name=norm(q['name']).strip()
            need(re.fullmatch(r'[\w가-힣][\w가-힣 .&()·-]{0,29}',name) and not name.endswith('.') and name[0]!='_','브랜드 이름을 1~30자로 입력하세요.')
            need(not any(r['name'].casefold()==name.casefold()and (kind=='add'or r['id']!=uid)for r in listing()),'이미 등록된 이름입니다.')
        if kind=='add':
            uid='B'+uuid.uuid4().hex[:10]
            need(uid not in brands and not (LIB/uid).exists())
            atomic(LIB/uid/'보정기준.md','원본 색과 얼굴 및 배경을 보호하고, 확실한 부분만 보정합니다.')
            data[uid]=dict(name=name,hidden=False)
        else:
            need(uid in brands)
            r=data.setdefault(uid,dict(name=uid,hidden=False))
            if kind=='rename':r['name']=name
            else:
                need(kind=='hide' and type(q['hidden'])is bool)
                need(not q['hidden'] or any(not z['hidden'] and z['id']!=uid for z in listing()),'한 개 이상 활성 브랜드가 필요합니다.')
                r['hidden']=q['hidden']
        atomic(registry(),dump(data))
        if uid not in brands:brands.append(uid)
        return dict(id=uid,items=listing())
