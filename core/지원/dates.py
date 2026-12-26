from datetime import datetime
from pathlib import Path
import sys, unicodedata, re
import json,os
def registry():return Path(os.environ['GYEOL_ROOT'])/'설정/브랜드.json'
brands=['루이엔젤','비너스']
if registry().is_file():
    brands.extend(k for k in json.loads(registry().read_text()) if re.fullmatch('B[0-9a-f]{10}',k))
def norm(s):return unicodedata.normalize('NFC',str(s))
def valid(name):
    a,_,b=norm(name).partition('_')
    if b not in brands or not re.fullmatch('[0-9]{4}',a):return False
    try:datetime.strptime('2000'+a,'%Y%m%d')
    except ValueError:return False
    return True
def ready(root):
    return {norm(d.name):d for d in sorted(root.iterdir()) if (valid(d.name) or norm(d.name)=='1219_비너스_2') and not d.is_symlink()
            and (d/'HTML/검수.html').is_file() and (d/'HTML/자료/psd.json').is_file()}
def create(root, name):
    if not valid(name):raise SystemExit('촬영일과 브랜드를 확인하세요. 예) 1217_루이엔젤, 1217_비너스')
    p=root/norm(name)
    try:p.mkdir()
    except FileExistsError:raise SystemExit('같은 작업 폴더가 있어 그대로 유지합니다.')
    for sub in ('보정최종본','PSD','HTML','직전본/PSD'):(p/sub).mkdir(parents=True)
    (root/'설정'/'작업'/norm(name)/'현재').mkdir(parents=True,exist_ok=True)
    print('작업 폴더를 만들었습니다.',p)
    print('해당 촬영의 JPG와 PSD를 넣고 새 검수 화면을 구성하세요.')
if __name__=='__main__':
    n=sys.argv[1] if len(sys.argv)>1 else input('촬영일 네 자리 (예 1218)  ').strip()
    if '_' not in n:
        b=sys.argv[2] if len(sys.argv)>2 else input('브랜드를 고르세요. 1 루이엔젤 / 2 비너스  ').strip()
        n+='_'+{'1':brands[0],'2':brands[1]}.get(b,b)
    create(Path(__file__).resolve().parents[2],n)
