import os,sys,tempfile,shutil
from pathlib import Path
sys.path.insert(0,os.environ['RES']+'/core/허브')
from PIL import Image,ImageDraw
with tempfile.TemporaryDirectory(dir=os.environ['TMPDIR'])as t:
    wd=Path(t);base=wd/'작업실'
    if '--cli'not in sys.argv:shutil.copytree(Path(os.environ['GYEOL_ROOT'])/'학습',base/'학습')
    base.mkdir(exist_ok=True)
    os.environ['GYEOL_ROOT']=str(base)
    import server as s, director,engine,pipeline,live
    from library import *
    WORK.mkdir(parents=True);index()
    inp=wd/'source';inp.mkdir()
    f=inp/'image.jpg'
    img=Image.new('RGB',(950,1300),(90,120,160));d=ImageDraw.Draw(img)
    d.ellipse([190,320,710,920],fill=(221,160,100));img.save(f,quality=98)
    settings=dict(which='codex',choice={},arm=True,detail=True)
    if '--cli'in sys.argv:
        print(director.call(wd,[f],'합성된 도형의 색과 위치를 한국어 reason에 쓰고 pose에 도형 이름을 적어 주세요. 모든 배열은 비워 주세요. 다른 작업 금지.',director.PLAN,settings),flush=True)
        print(director.call(wd,[f,f],'동일한 이미지면 승인하세요. 도구 사용 금지.',director.CHECK,settings),flush=True)
        sys.exit()
    for b in (L,V):print(b,len(director.training(b)[0]),len(director.training(b)[1]))
    def fake(w,images,txt,fmt,prefs):
        if fmt is director.CHECK:
            assert len(images)==2
            return dict(verdict='승인',reason='test',alerts=[])
        assert 'R1'in txt
        def pt(x,y):return dict(x=x,y=y)
        def box(x,y,u,v):return [pt(x,y),pt(u,y),pt(u,v),pt(x,v)]
        return director.validate(dict(pose='test',reason='원 테스트',alerts=['테스트'],references=['R1'],strokes=[dict(part='상완',side='왼쪽',start=pt(.20,.475),end=pt(.21,.475),radius=.09,strength=.8,region=box(.18,.33,.35,.61))],freeze=[box(.1,.1,.15,.15)],details=[],tones=[dict(part='등',light=5,feather=.015,region=box(.4,.4,.5,.5))]),fmt)
    director.call=fake
    engine.probe=lambda *args:1/0
    a=s.create(dict(date='0101',folder=str(inp),auto=True,ai=True,raw=False,which='codex'),L)
    a['settings'].update(settings)
    original=sha(f)
    import protect
    orig=protect.inspect_protection
    def diag(c,l,x,y,sections,d):
        a=np.abs(x-y).max(2);w=np.where(a>9)
        print(c['moves']!=[],a.mean(),a.max(),len(w[0]),[z[:6] for z in w],orig(c,l,x,y,sections,d),flush=True)
        return orig(c,l,x,y,sections,d)
    protect.inspect_protection=diag
    s.stage(a,a['rows'][0],f)
    cfg=a['rows'][0]['result'];print(cfg['qa'],flush=True)
    assert cfg['moves'] and cfg['tones'] and cfg['qa']['layers']>=4
    n=a['name'];r=live.status(n)['rows'][0]
    live.saving(n,dict(key=r['mk'],mark=dict(w=950,h=1300,memo='메모',strokes=[])))
    s.publish(a)
    assert live.saving(n)[r['mk']]['memo']=='메모' and s.board(L)['jobs'][0]['done']
    s.trash(n,a['id']);assert not s.jobs(L) and n not in s.srv.projects and sha(f)==original
    a=s.create(dict(date='0101',folder=str(inp),auto=True,ai=True,raw=False,which='codex'),L)
    s.active.add(n);s.trash(n,a['id']);s.worker(a)
    assert not s.jobs(L) and sha(f)==original and len(list((ROOT/'휴지통').iterdir()))==2
    print('PASS Photoshop, marks, publish, delete running and completed jobs, original preserved')

