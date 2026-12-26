"""Server identity and explicit Photoshop handoff. No input document is edited."""
from library import *
import socket,plistlib
from PIL import Image
import engine,assistant_ui
def info():
    r=subprocess.run(['/usr/sbin/scutil','--get','ComputerName'],text=True,capture_output=True)
    pkg=H.parents[2]/'Info.plist'
    version=plistlib.loads(pkg.read_bytes())['CFBundleShortVersionString'] if pkg.is_file() else '개발'
    return dict(host=r.stdout.strip() or socket.gethostname(),root=str(ROOT),version=version)
def photoshop(connect=False):
    result=dict(installed=bool(list(Path('/Applications').glob('Adobe Photoshop*/*.app'))),running=False)
    try:
        query='application id "com.adobe.Photoshop" is running'
        if connect:
            query='''with timeout of 45 seconds
tell application id "com.adobe.Photoshop"
activate
return do javascript "app.version.toString()"
end tell
end timeout'''
        proc=subprocess.run(['/usr/bin/osascript','-e',query],text=True,capture_output=True,timeout=55 if connect else 6)
        if connect:
            need(proc.returncode==0 and re.fullmatch(r'[0-9][0-9.]+',proc.stdout.strip()),'Photoshop 연결 실패 · 시스템 설정의 개인정보 보호 및 보안 → 자동화에서 Photoshop 제어를 허용해 주세요.')
            result.update(installed=True,running=True,version=proc.stdout.strip())
        elif proc.stdout.strip()=='true':result.update(installed=True,running=True)
    except subprocess.TimeoutExpired:
        if connect:raise ValueError('Photoshop이 응답하지 않습니다. 앱의 대화 상자를 확인해 주세요.')
    return result
def open_attached(q):
    b=q['b']
    with mutex('허브포토샵'),tempfile.TemporaryDirectory(dir=WORK) as tmp:
        wd=Path(tmp);files=assistant_ui.unpack(q['files'],wd,True)
        need(files,'이보토 JPG를 첨부해 주세요.')
        target=ROOT/'Photoshop'/b
        target.mkdir(parents=True,exist_ok=True)
        dest=target/(time.strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:6])
        with tempfile.TemporaryDirectory(dir=target) as sub:
            folder=Path(sub)/'ps';folder.mkdir()
            for i,f in enumerate(files):
                with Image.open(f)as im:w,h=im.size
                output=folder/(f.stem+'.psd')
                need(not output.exists(),'같은 이름의 사진이 있습니다.')
                engine.render(wd,'F%04d'%i,dict(src=str(f),psd=str(output),jpg=str(wd/('check%d.jpg'%i)),w=w,h=h,detail=[],factor=0,sourceName='첨부 사진'))
                with Image.open(output) as im:need(im.size==(w,h),'PSD 크기 확인이 필요합니다.')
            folder.rename(dest)
        proc=subprocess.run(['/usr/bin/open','-b','com.adobe.Photoshop',*sorted(dest.glob('*.psd'))],timeout=30)
        need(proc.returncode==0,'폴더에서 PSD를 열어 주세요. '+str(dest))
        return dict(path=str(dest),count=len(files))

