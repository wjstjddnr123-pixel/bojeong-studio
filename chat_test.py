from pathlib import Path
import tempfile,os,sys,shutil,json,base64
with tempfile.TemporaryDirectory(dir=os.environ['TMPDIR']) as td:
 wd=Path(td);root=wd/'작업실'
 shutil.copytree(Path(os.environ['GYEOL_ROOT'])/'학습',root/'학습')
 os.environ['GYEOL_ROOT']=str(root)
 sys.path.insert(0,os.environ['RES']+'/core/허브')
 import server as s,assistant_ui as ai,pipeline as pipe
 from library import *
 WORK.mkdir(parents=True);index()
 def api(op,**q):return s.api(dict(op=op,**q),'test')
 bid=api('brand-edit',action='add',name='새 촬영')['id']
 assert api('board',b=bid)['cases']==[]
 assert api('board',b=L)['settings']['arm']
 p=api('board',b=bid)['settings'];p.update(arm=False,preset='custom')
 api('config',b=bid,settings=p)
 for hide in [True,False]:api('brand-edit',id=bid,action='hide',hidden=hide)
 api('brand-edit',action='rename',id=bid,name='이름 변경')
 assert not api('board',b=bid)['settings']['arm'] and api('board',b=V)['settings']['arm']
 import importlib,dates
 assert bid in importlib.reload(dates).brands
 print('brands OK',flush=True)
 from PIL import Image
 files=[]
 for n in (1,2):
    f=wd/('test%d.jpg'%n);Image.new('RGB',(880,1200),(40,110,80)).save(f)
    files.append(dict(name=f.name,data=base64.b64encode(f.read_bytes()).decode()))
 for provider in ('codex','claude'):
    cli=wd/provider
    cli.write_text('#!'+sys.executable+'\n')
    cli.write_text("""#!/bin/sh
exec "$TESTPY" -B "$TESTCODE" "$@"
""")
    cli.chmod(0o700)
    code=wd/'stub.py'
    code.write_text("""import os,sys,json
payload=sys.stdin.read()
assert '검수' in payload
if '-p'in sys.argv:
 assert len(json.loads(payload)['message']['content'])==3
 print(json.dumps(dict(type='rate_limit_event',rate_limit_info=dict(rateLimitType='five_hour',utilization=.42))))
 print(json.dumps(dict(type='result',result='검수 응답')))
else:
 assert sys.argv.count('-i')==2
 print(json.dumps(dict(type='item.completed',item=dict(type='agent_message',text='검수 응답'))))
""")
    os.environ.update(TESTPY=sys.executable,TESTCODE=str(code))
    ai.client=lambda k:str(cli)
    ai.account=lambda *args:dict(state='connected')
    assert api('message',b=bid,which=provider,files=files,consent=True,text='검수')=='검수 응답'
 assert ai.limits['claude'][0]['used']==42
 print('mock chat OK')
 a=api('upload-job',b=bid,files=files,date='1225',auto=False,ai=True,which='codex',brief='검수')
 assert len(a['rows'])==2 and a['name']=='1225_'+bid and a['settings']['preset']=='custom'
 assert api('board',b=L)['jobs']==[]
 assert len(api('board',b=bid)['jobs'])==1
 assert add_case(bid,'비교','검수','유지',[Path(v['src'])for v in a['rows']])
 approve(samples(bid)[0]['id'],True)
 assert len(samples(bid))==1 and not samples(V) and not samples(L)
 assert len(api('board',b=bid)['cases'])==1 and samples(bid)[0]['approved']
 print('import + brand-specific preparation and learning OK')

