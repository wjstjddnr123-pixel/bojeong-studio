"""Photoshop user hand-off. Never ask the operator to overwrite a reviewed original."""
from library import *
from PIL import Image
import engine,publish
def stagefile(c):
    return safe(WORK,brand(c.name)+'/상세작업/'+c.name+'/'+c.key+'.psd')
def start(c,show=True):
    need(not c.locked,'사용자가 확정한 362번은 보존합니다.')
    with mutex('허브포토샵'),mutex('편집'):
        file=stagefile(c);meta=file.with_suffix('.json')
        if file.exists():
            need(read(meta,{}).get('stamp')==c.signature(),'이전 편집 파일이 있습니다. 확인 후 별도 보관하세요. '+str(file))
        else:
            file.parent.mkdir(parents=True,exist_ok=True)
            stamp=c.signature()
            with tempfile.TemporaryDirectory(dir=WORK) as d:
                wd=Path(d);p=wd/'working.psd'
                if c.psd.is_file():clone(c.psd,p)
                else:
                    with Image.open(c.jpg) as im:w,h=im.size
                    engine.render(wd,c.key,dict(src=str(c.jpg),psd=str(p),jpg=str(wd/'view.jpg'),w=w,h=h,detail=[],factor=0,sourceName='전달 JPG'))
                need(stamp==c.signature())
                atomic(meta,dump(dict(stamp=stamp,version=c.version,sha=sha(p))))
                os.rename(p,file)
        if show:subprocess.run(['/usr/bin/open','-b','com.adobe.Photoshop',str(file)],check=True,timeout=20)
        return dict(path=str(file),v=c.version)
def jpeg(file,dest):
    js="""(function(){
       var f=File(FILE_IN),out=File(FILE_OUT),doc,dialogs=app.displayDialogs;
       for(var i=0;i<app.documents.length;i++){
          if(app.documents[i].name==f.name&&app.documents[i].fullName.fsName==f.fsName)throw Error('Close the working copy first.');
       }
       try{
         app.displayDialogs=DialogModes.NO;
         doc=app.open(f);
         if(doc.layers.length!==2 || doc.layerSets.length!==1 || doc.layerSets[0].name!='보정')throw Error('Layer group');
         var opt=new JPEGSaveOptions();opt.quality=12;opt.embedColorProfile=true;
         doc.saveAs(out,opt,true,Extension.LOWERCASE);return 'OK';
       }finally{if(doc)doc.close(SaveOptions.DONOTSAVECHANGES);app.displayDialogs=dialogs}
    })();""".replace('FILE_IN',dump(str(file))).replace('FILE_OUT',dump(str(dest)))
    cmd='with timeout of 210 seconds\ntell application id "com.adobe.Photoshop" to do javascript '+dump(js)+'\nend timeout'
    r=subprocess.run(['/usr/bin/osascript','-e',cmd],text=True,capture_output=True,timeout=220)
    need(r.returncode==0 and dest.is_file(),'서버에서 작업용 PSD의 보정 그룹을 접고 저장한 후 닫아 주세요. '+r.stderr[:140])
def finish(c,note):
    need(not c.locked and isinstance(note,str) and len(note.strip())in range(1,301))
    file=stagefile(c);meta=file.with_suffix('.json')
    with mutex('허브포토샵'),publish.session(c) as temp:
        m=read(meta,{})
        need(file.is_file() and m.get('version')==c.version and m.get('stamp')==c.signature(),'기준 버전이 달라졌거나 작업용 PSD가 없습니다.')
        sig=sha(file);need(sig!=m['sha'],'작업용 PSD가 변경되지 않았습니다.')
        jpeg(file,temp/'render.jpg')
        need(sha(file)==sig,'처리 중 PSD가 변경됐습니다.')
        qa=publish.publish(c,temp,file,temp/'render.jpg',m['stamp'],'상세 보정 · '+note.strip())
        if file.exists() and sha(file)==sig:file.unlink();meta.unlink()
        return qa
