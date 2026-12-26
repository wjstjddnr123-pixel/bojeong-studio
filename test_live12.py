import os,sys,threading
from pathlib import Path
sys.path.insert(0,os.environ['RES']+'/core/허브')
import server as s,pipeline as p
from PIL import Image
http=s.boot(0)
inp=s.ROOT/'input';inp.mkdir()
for i in range(3):Image.new('RGB',(840,960),(50,125,100+i*50)).save(inp/(str(i)+'.jpg'))
a=s.create(dict(date='0124',folder=str(inp),auto=True,ai=True,raw=False),s.L)
def process(src,brand,wd,key,ai,brief,settings,progress):
    progress('AI 전후 검수')
    if key=='D0002':s.time.sleep(4.5)
    if key=='D0003':s.time.sleep(10)
    s.clone(src,wd/"test.psd");s.clone(src,wd/"test.jpg")
    return wd/"test.psd",wd/"test.jpg",dict(tag='앞',w=840,h=960,moves=[],patches=[],alerts=['검수'],memo='AI 테스트',refs=[])
p.engine.process=process
print(str(http.server_port)+' '+s.KEY,flush=True)
http.serve_forever()
