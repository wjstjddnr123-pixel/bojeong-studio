from library import *
from pipeline import path,get
import louie
def logpath(name):
    job(name)
    return safe(WORK,brand(name)+'/검수/'+name+'.json')
def reviewed(r,book):
    score=book.get(r['k'],{})
    return score.get('v')==r['v'] and score.get('stages')==[True]*3
def checkpanel(c):
    b=brand(c.name);draft={}
    if c.info.get('hub') and (path(c.name)/'작업.json').is_file():
        draft=next((r.get('result',{}) for r in get(c.name)['rows'] if r['k']==c.key),{})
    picks=draft.get('refs',[])
    result=[]
    for item in picks:
        k=item['id']
        if k in BASE and BASE[k][0]==L:result.append(louie.reference_card(k))
        else:result.append(dict(id=k,description=item['note']))
    status=read(logpath(c.name),{}).get(c.key,{})
    stages=status.get('stages') if status.get('v')==c.version else [False]*3
    exact=draft.get('exact','')
    return dict(v=c.version,k=c.key,rev=status.get('rev',0),stages=stages,refs=result,exact=exact,
                alerts=draft.get('alerts',[]),qa=draft.get('qa'),previous=c.can_previous(),memo=status.get('memo',''))
def savecheck(c,q):
    need(type(q['stages']) is list and len(q['stages'])==3 and all(type(x)==bool for x in q['stages']))
    need(isinstance(q['memo'],str) and len(q['memo'])<=800)
    with mutex('편집'),mutex('검수'):
        cur=Cut(c.name,c.key)
        need(cur.version==q['v'],'다른 창에서 사진이 변경됐습니다. 다시 확인해 주세요.')
        p=logpath(c.name);records=read(p,{})
        need(q.get('rev',0)==records.get(c.key,{}).get('rev',0),'다른 창에서 검수한 사진입니다. 다시 여세요.')
        records[c.key]=dict(v=cur.version,stages=q['stages'],memo=q['memo'],sha=sha(c.jpg),rev=q.get('rev',0)+1)
        atomic(p,dump(records))
        s=CFG/'검수상태'/(c.name+'.json');states=read(s,{})
        states[c.key]=dict(at=max(int(1000*time.time()),states.get(c.key,{}).get('at',0)+1),state='done' if all(q['stages']) else 'open',file=str(c.psd.relative_to(c.day)))
        atomic(s,dump(states))
        return states[c.key]
def delivery(name):
    folder=ROOT/'전달용';folder.mkdir(exist_ok=True)
    with mutex('편집'),mutex('검수'),tempfile.TemporaryDirectory(dir=WORK) as t:
        scores=read(logpath(name),{})
        states=read(CFG/'검수상태'/(name+'.json'),{})
        src=job(name);rows=js(src/'HTML/자료/data.js')
        pending=[r['num'] for r in rows if not reviewed(r,scores) or states.get(r['k'],{}).get('state')!='done']
        need(not pending,'3차 검수 미완료 '+str(len(pending))+'컷 · '+', '.join(map(str,pending[:10])))
        temp=Path(t)/'files.zip'
        with zipfile.ZipFile(temp,'w')as z:
            for r in rows:
                c=Cut(name,r['k'])
                need(sha(c.jpg)==scores[c.key]['sha']==sha(c.image('m')),'파일이 바뀌었습니다. '+r['num']+'번 재확인 필요')
                z.write(c.jpg,norm(c.jpg.relative_to(c.day/'보정최종본')))
        with zipfile.ZipFile(temp)as z:need(z.testzip() is None)
        file=folder/(name+'_검수완료.zip');os.replace(temp,file)
        return str(file)

