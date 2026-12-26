"""Offline brand boundary tests. No provider calls, photo reads or edits."""
import os,sys,tempfile,shutil,zipfile,gzip,json
from pathlib import Path
lib=Path(__file__).resolve().parent
sys.path.insert(0,str(lib/'core/허브'))
def rejected(fn):
    try:fn()
    except ValueError:return
    raise AssertionError('brand mismatch accepted')

with tempfile.TemporaryDirectory() as d:
    os.environ['GYEOL_ROOT']=d
    root=Path(d)
    import server,library as l,director as ai,venus,pipeline as p,revisions,lessons
    V,L=l.V,l.L
    folder=root/'학습'/V
    folder.mkdir(parents=True)
    def put(name,data):
        (folder/name).write_bytes(gzip.compress(json.dumps(data).encode()))
    key='V07-101'
    put('기준.json.gz',dict(v=1,brand=V,items=[dict(id=key,links=[],feature=[],title='샘플',note='예시')]))
    old={'왼쪽 드레스 허리':0.03}
    put('윤곽.json.gz',{key:dict(zones=old)})
    l.index()
    for model in ('claude','codex'):
        db,prompt,review=ai.reference(V,'',dict(which=model))
        assert db['R1']['zones']=={'왼쪽 허리':0.03}
        assert all(w not in prompt+review+str(ai.VENUS_PLAN) for w in ('루이엔젤','드레스','베일','웨딩'))
        assert all(w in prompt and w in review for w in venus.FIELDS.values())
    assert l.zone_names(L,old)==old
    assert p.profile(V)['detail']
    for label in venus.FIELDS:
        q=dict(verdict='승인',reason='test',alerts=[],**dict.fromkeys(venus.FIELDS,'확인'))
        q[label]='재검'
        assert venus.check(ai.validate(q,ai.VENUS_CHECK))['verdict']!='승인'
    rejected(lambda:ai.validate(dict(verdict='승인',reason='',alerts=[]),ai.VENUS_CHECK))
    wrong='1101_'+V
    def job(n,b):
        return dict(name=n,brand=V,rows=[dict(src=str(root/('1201_'+b)/'img.jpg'))],state='중단')
    for n,b in [(wrong,L),('1102_'+V,V)]:p.save(job(n,b))
    blocked=[]
    assert len(p.jobs(V,blocked))==len(blocked)==1
    assert blocked[0]['name']==wrong
    rejected(lambda:p.get(wrong))
    rejected(lambda:p.advance(wrong,'start'))
    rejected(lambda:revisions.data(wrong))
    rejected(lambda:lessons.route(dict(op='lesson-scan',items=[dict(path=str(root/('1201_'+L)))]),V,'test'))
    mixed=job('1102_'+V,V)
    mixed['rows'][0]['comparison']=str(root/('1101_'+L)/'final.jpg')
    rejected(lambda:p.validate_brand(mixed))
    put('윤곽.json.gz',{'L1-IMG_7001':dict(zones=old)})
    rejected(l.index)
    print('PASS · brand isolation, legacy migration, provider prompts, 5 review fields')
