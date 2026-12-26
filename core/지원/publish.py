"""Publish one validated cut and rotate one retained previous document."""
from workspace import *
from PIL import Image
import numpy as np
import csv,io
def node(*args):
    return subprocess.check_output([shutil.which('node') or '/usr/local/bin/node',*map(str,args)],cwd=SUP,text=True,timeout=150)
def inspect(psd):
    return json.loads(node('-e',"console.log(JSON.stringify(require('./structure.cjs')(process.argv[1])))",psd))
def validate(c,psd,jpg):
    r=inspect(psd);layers=r['layers']
    need(len(layers)>=4 and layers[0][0].startswith('원본') and layers[1][1]==3 and layers[-1][:2]==['보정',2],'원본과 접힌 보정 그룹을 확인하세요.')
    with Image.open(psd) as ps,Image.open(jpg) as j,Image.open(c.jpg) as ref:
        need(j.format=='JPEG' and ps.size==j.size==ref.size==tuple(r['size']),'해상도 또는 형식 불일치')
        need(ps.info.get('icc_profile')==j.info.get('icc_profile')==ref.info.get('icc_profile'),'ICC 불일치')
        size=(610,round(610*j.height/j.width))
        err=float(np.abs(np.asarray(ps.convert('RGB').resize(size),dtype='f')-np.asarray(j.convert('RGB').resize(size),dtype='f')).mean())
        need(err<1.5,'PSD와 JPG의 합성 결과가 다릅니다.')
    return dict(layers=len(layers),size=r['size'],error=round(err,5),sha=sha(psd),jpg=sha(jpg))
def manifest(extra):
    path=CFG/'지원/SHA256SUMS'
    mapping={norm(l[66:]):l[:64] for l in path.read_text().splitlines() if len(l)>66}
    for dst,src in extra.items():
        rel=norm(dst.relative_to(ROOT))
        if '/직전본/' in rel or rel.startswith('설정/작업/') or rel.startswith('설정/검수상태/'):continue
        mapping[rel]=sha(src)
    return ''.join(mapping[n]+'  '+n+'\n' for n in sorted(mapping))
def recover(work):
    journal=work/'commit.json'
    if not journal.exists():return
    for rec in reversed(read(journal)):
        dst=safe(ROOT,rec['dst'])
        if rec['prior'] is None:
            if dst.exists():dst.unlink()
        else:
            tmp=work/'recover'
            tmp.unlink(missing_ok=True)
            clone(work/rec['prior'],tmp);os.replace(tmp,dst)
    journal.unlink()
def transaction(work,updates,guard):
    journal=work/'commit.json';rows=[]
    for i,(dst,src) in enumerate(updates.items()):
        safe(ROOT,dst.relative_to(ROOT))
        need(src.is_file() and not src.is_symlink())
        dst.parent.mkdir(parents=True,exist_ok=True)
        old=None
        if dst.exists():
            old='old'+str(i);clone(dst,work/old)
        clone(src,work/('new'+str(i)))
        rows.append(dict(dst=norm(dst.relative_to(ROOT)),prior=old))
    guard()
    atomic(journal,dump(rows))
    try:
        for i,dst in enumerate(updates):
            os.replace(work/('new'+str(i)),dst)
        journal.unlink()
    except BaseException:
        recover(work);raise
@contextlib.contextmanager
def session(c):
    with mutex():
        work=safe(c.work,'반영중')
        if work.exists():
            recover(work)
            need((work/'.owned').is_file(),'반영중 폴더를 먼저 확인하세요.')
            shutil.rmtree(work)
        work.mkdir(parents=True);(work/'.owned').touch()
        try:yield work
        finally:
            if not (work/'commit.json').exists():shutil.rmtree(work)
def update_csv(c,desc,qa,add):
    for p in c.data.glob('*.csv'):
        rows=list(csv.reader(p.open(encoding='utf-8-sig')))
        if not rows:continue
        head=rows[0];idx=1 if p.name=='최종검수표.csv' else 0
        hits=[]
        for row in rows[1:]:
            if len(row)<3:continue
            folder=norm(row[idx])
            if not (folder==c.info['g'] or folder==norm(c.psd.parent.name) or (c.key.startswith('B') and folder.startswith('14W'))):continue
            col=2 if idx or (p.name=='작업기록.csv' and c.name=='1217_비너스') else 1
            if row[col] in (str(c.info['num']),c.jpg.name,c.info['num']+'_2'):hits.append(row)
        if len(hits)!=1:continue
        row=hits[0]
        for title,value in [('최신 처리',desc),('최신 PSD SHA256',qa['sha']),('최신 JPG SHA256',qa['jpg']),('최신 합성 오차',qa['error'])]:
            if title not in head:head.append(title)
            row.extend(['']*(len(head)-len(row)));row[head.index(title)]=value
        for title,value in [('PSD SHA256',qa['sha']),('JPG SHA256',qa['jpg']),('PSD와 JPG 평균 절대 차이',qa['error'])]:
            if title in head:row[head.index(title)]=value
        for row in rows:row.extend(['']*(len(head)-len(row)))
        buf=io.StringIO();csv.writer(buf).writerows(rows)
        add(p,'\ufeff'+buf.getvalue())
def preview(c,jpg,folder,updates):
    def write(dst,img):
        p=folder/('image'+str(len(updates))+'.jpg')
        img.save(p,quality=96,subsampling=0,icc_profile=icc);updates[dst]=p
    with Image.open(jpg) as new:
        icc=new.info.get('icc_profile')
        if c.key.startswith('B'):return
        for dst in [c.data/'thumb'/(c.key+'.jpg'),c.image('m',False)]:
            with Image.open(dst) as old:size=old.size
            write(dst,new.resize(size,Image.Resampling.LANCZOS))
        if not (c.view/'body3').is_dir() or c.key.startswith('B'):return
        W,H=new.size
        boxes=js(c.view/'areas.js')[c.n]['boxes']
        _,x,y,z=boxes[0]
        r=min(max(W,H)/max(1,z)*.43,W/2,H/2)
        x=max(r,min(W-r,x));y=max(r,min(H-r,y))
        b=tuple(round(v) for v in (x-r,y-r,x+r,y+r))
        board=Image.new('RGB',(900,450))
        with Image.open(c.jpg) as old:
            for i,img in enumerate([old,new]):board.paste(img.crop(b).resize((450,450)),(i*450,0))
        write(c.view/'body3'/(c.n+'.jpg'),board)
        det=read(c.record,{})['detail']
        tex=Image.new('RGB',(700,350*len(det)))
        with Image.open(c.image('a')) as orig:
            for j,(_,x,y) in enumerate(det):
                x=max(175,min(W-175,x));y=max(175,min(H-175,y))
                for i,img in enumerate([orig,new]):tex.paste(img.crop((x-175,y-175,x+175,y+175)),(i*350,j*350))
        write(c.view/'texture3'/(c.n+'.jpg'),tex)
def publish(c,work,source,jpg,stamp,desc,learning=None,dry=False):
    def guard():
        need(c.signature()==stamp and Cut(c.name,c.key).version==c.version,'작업 중 기준본이 변경되었습니다.')
    guard()
    need(dry or not c.locked,'362번 사용자 완성본은 보존합니다.')
    need(sha(c.jpg)==sha(c.image('m')),'최종 JPG와 검수 화면이 서로 다릅니다.')
    opt=work/'optimized.psd'
    skill='louie-angel-retouch' if c.key.startswith('D') else 'venus-retouch'
    node(SUP/('opt-'+skill+'.cjs'),source,opt)
    qa=validate(c,opt,jpg);prev=sha(c.jpg)
    need(dry or qa['jpg']!=prev or qa['sha']!=sha(c.psd),'변경된 내용이 없습니다.')
    version=max(int(time.time()*1000),int(c.version)+1)
    updates={c.prev:c.psd,c.psd:opt,c.jpg:jpg,c.image('m'):jpg}
    def add(dest,content):
        f=work/('data'+str(len(updates)))
        f.write_text(content);updates[dest]=f
    add(c.stamp,dump(dict(sha=prev,psd=sha(c.psd))))
    if not c.key.startswith('B'):
        if c.name=='1219_비너스' and not c.prev.exists():
            ref=c.day/'기준본/이보토'/c.jpg.relative_to(c.day/'보정최종본')
            if not ref.exists():updates[ref]=c.image('p')
        updates[c.image('p')]=c.image('m');updates[c.image('p',False)]=c.image('m',False)
    else:updates[c.prevjpg]=c.jpg
    preview(c,jpg,work,updates)
    for path in [c.data/'data.js']+([] if c.key.startswith('B') else [c.view/'items.js']):
        rows=js(path)
        row=next(a for a in rows if (a['k']==c.key if 'k' in a else a['n']==c.n))
        row.update(v=version,note=desc)
        if 'title' in row:row['title']=desc[:35]
        add(path,path.read_text().split('=',1)[0]+'='+dump(rows)+';')
    update_csv(c,desc,qa,add)
    history=CFG/brand(c.name)/'최우선'/f'{c.name}_{c.key}.json'
    if learning:
        learning.update(before=sha(c.image(learning['side'])),after=qa['jpg'],replaced=prev,time=time.time())
        add(history,dump(learning))
    elif desc=='직전본 복원' and history.exists():
        item=read(history);item['active']=item.get('after')==qa['jpg'];add(history,dump(item))
    add(c.work/'검증'/(c.key+'.json'),dump(dict(**qa,note=desc,v=version)))
    if dry:return dict(**qa,files=len(updates))
    with mutex('목록'),(CFG/'지원/SHA256SUMS').open() as sums:
        fcntl.flock(sums,fcntl.LOCK_EX)
        def current():
            guard()
            need(os.path.samestat((CFG/'지원/SHA256SUMS').stat(),os.fstat(sums.fileno())),'다른 작업에서 검사 목록을 변경했습니다.')
        current()
        existing={norm(l[66:]):l[:64] for l in sums.read().splitlines() if len(l)>66}
        for dest in (c.psd,c.jpg,c.image('m')):
            key=norm(dest.relative_to(ROOT))
            need(key not in existing or existing[key]==sha(dest),'최종 파일이 검증 이후 변경되었습니다.')
        add(CFG/'지원/SHA256SUMS',manifest(updates))
        transaction(work,updates,current)
    return dict(**qa,v=version)
def restore(c,dry=False):
    with session(c) as work:
        stamp=c.signature()
        jpg=c.prevjpg if c.key.startswith('B') else c.image('p')
        info=read(c.stamp,{})
        need(c.prev.exists() and jpg.exists() and sha(jpg)==info.get('sha'),'직전 PSD가 없거나 비교본이 변경되었습니다.')
        need(not info.get('psd') or info['psd']==sha(c.prev),'직전 PSD가 변경되었습니다.')
        return publish(c,work,c.prev,jpg,stamp,'직전본 복원',dry=dry)
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('project');p.add_argument('key');p.add_argument('--apply',action='store_true')
    p.add_argument('--restore',action='store_true');p.add_argument('--note',default='Photoshop 수정')
    args=p.parse_args();c=Cut(args.project,args.key)
    if args.restore:result=restore(c,not args.apply)
    else:
        with session(c) as folder:
            base=c.work/'현재'/c.key
            src=[safe(c.work,'현재/'+c.key+suffix) for suffix in ('.psd','.jpg')]
            identity=[f.stat() for f in src]
            result=publish(c,folder,*src,c.signature(),args.note,dry=not args.apply)
            if args.apply:
                for f,st in zip(src,identity):
                    if f.is_file() and os.path.samestat(st,f.stat()) and st.st_mtime_ns==f.stat().st_mtime_ns:f.unlink()
    print(dump(result))
