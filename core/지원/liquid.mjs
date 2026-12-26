import {Field,gridSize,applyOp,TOOL_LABEL} from './wf-warp.mjs';
const el=id=>document.getElementById(id), venus=reviewProject.includes('비너스');
let image=el('m'),pane=image.parentElement,versions={},last='m';
const selected=()=>mode===1?'p':'m',label=side=>side==='p'?'2번 직전본':'3번 최종본';
function resume(){const side=selected();return versions[side]?.ops.length?side:versions[last]?.ops.length?last:versions.p?.ops.length?'p':'m'}
const toggle=el('liquify'),bar=el('liquidBar'),version=el('four'),report=el('liqReport'),apply=el('liqApply');
const type=el('liqType'),rad=el('liqRadius'),strength=el('liqPressure'),gain=el('liqGain');
for(const t of ['push','pucker','bloat','smooth','recon','freeze','thaw'])type.add(new Option(TOOL_LABEL[t],t));
const canvas=document.createElement('canvas'),cursor=document.createElement('div');
canvas.id='liquidPaper';cursor.id='liquidRing';pane.insertBefore(canvas,pane.lastElementChild);pane.insertBefore(cursor,pane.lastElementChild);cursor.hidden=canvas.hidden=true;
const ctx=canvas.getContext('2d',{alpha:false}),read=document.createElement('canvas'),rc=read.getContext('2d',{willReadFrequently:true});
let source=null,sw=0,sh=0,state=null,field=null,active=false,drawing=null,raf=0,busy=false,token=0,requested=false;
const identify=r=>(venus?'F':'D')+r.n,cache=(k,side)=>'liqCurrent:'+reviewProject+':'+k+':'+side;
const changed=s=>s?.ops.some(o=>!['freeze','thaw'].includes(o.t));
function msg(t){report.textContent=t}
function update(){
 const ops=state?.ops||[],available=ops.length>0;
 version.hidden=!active&&!versions.p?.ops.length&&!versions.m?.ops.length;
 const bases=['p','m'].filter(side=>versions[side]?.ops.length);
 version.textContent='4 리퀴 시안'+(bases.length?' · '+bases.map(side=>side==='p'?'2':'3').join('/')+' 기준':'');
 pane.dataset.base=label(state?.side);
 toggle.title='2번에서 시작하면 직전본, 3번에서 시작하면 최종본 기준입니다.';version.classList.toggle('on',active);toggle.classList.toggle('on',active);
 bar.hidden=!active;canvas.hidden=!active;pane.classList.toggle('liquid',active);
 el('liqUndo').disabled=!available||busy;el('liqRedo').disabled=!state?.redo.length||busy;
 el('liqReset').disabled=!available||busy;apply.disabled=(reviewProject==='1219_비너스'&&state?.key==='F0606')||!changed(state)||busy||!field||!+gain.value||field.maxShift()<.00001||state.failed||state.noSource;
 el('liqGainN').textContent=gain.value+'%';el('liqRadN').textContent=(rad.value/10).toFixed(1)+'%';el('liqPN').textContent=strength.value+'%';
 el('liqTag').textContent=busy?'포토샵 반영 중…':('4번 · '+label(state?.side)+' 기준 · '+ops.length+'획');
 if(!active)cursor.hidden=true;el('fullsize').disabled=active;
}
function base(){const r=pane.getBoundingClientRect(),iw=venus?row.w:1067,ih=venus?row.h:1600,fit=Math.min(r.width/iw,r.height/ih)*z,w=iw*fit,h=ih*fit;return {r,w,h,x:r.width/2+(tx-.5)*w,y:r.height/2+(ty-.5)*h}}
function paint(){
 raf=0;if(!active||!source||!field||!state||!image.complete)return;
 const {r,w,h,x,y}=base(),d=Math.min(devicePixelRatio,drawing?1:2,1850/Math.max(1,r.width,r.height)),W=Math.max(1,Math.round(r.width*d)),H=Math.max(1,Math.round(r.height*d));
 if(canvas.width!==W||canvas.height!==H){canvas.width=W;canvas.height=H}
 let box=ctx.createImageData(W,H),dst=box.data,U=field.gw,V=field.gh,amt=field.amt;
 const freeze=type.value==='freeze'||type.value==='thaw';
 for(let j=0;j<H;j++){
  const v=((j+.5)/d-y)/h;if(v<0||v>=1)continue;
  const gy=v*V-.5;
  for(let i=Math.max(0,Math.floor(x*d));i<Math.min(W,(x+w)*d);i++){
   const u=((i+.5)/d-x)/w,gx=u*U-.5;
   let sx=(u+field.bil(field.dx,gx,gy)*amt/U)*sw-.5,sy=(v+field.bil(field.dy,gx,gy)*amt/V)*sh-.5;
   sx=Math.max(0,Math.min(sw-1.001,sx));sy=Math.max(0,Math.min(sh-1.001,sy));
   const ix=sx|0,iy=sy|0,a=sx-ix,b=sy-iy,m=4*(iy*sw+ix),n=m+sw*4,l=4*(j*W+i),fz=freeze?field.bil(field.fz,gx,gy)*.57:0;
   for(let c=0;c<3;c++){
    const t=source[m+c]*(1-a)+source[m+c+4]*a,q=source[n+c]*(1-a)+source[n+c+4]*a;
    dst[l+c]=(t+(q-t)*b)*(1-fz)+(c===0?31:c===1?168:233)*fz;
   }dst[l+3]=255
  }
 }
 ctx.putImageData(box,0,0)
}
function schedule(){if(active&&!raf)raf=requestAnimationFrame(paint)}
function acquire(){
 if(!active||!image.complete||!image.naturalWidth||!state)return;
 sw=image.naturalWidth;sh=image.naturalHeight;
 read.width=sw;read.height=sh;rc.drawImage(image,0,0);source=rc.getImageData(0,0,sw,sh).data;read.width=read.height=1;rebuild()
}
function rebuild(){
 if(!state||!source)return;
 field=new Field(...gridSize(sw,sh));field.amt=state.amount/100;
 for(const op of state.ops)applyOp(field,op);update();schedule()
}
async function request(url,data){
 const r=await fetch('/liq/'+url+(url.includes('?')?'&':'?')+'project='+encodeURIComponent(reviewProject),{cache:'no-store',...(data?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)}:{})});
 const q=await r.json();if(!r.ok)throw Error(q.error||'저장 실패');return q
}
function save(){
 const s=state;if(!s||s.failed)return;
 const body={key:s.key,side:s.side,v:s.v,amount:s.amount,ops:structuredClone(s.ops),area:el('liqArea').value};
 s.area=body.area;body.baseRev=s.rev;
 try{localStorage.setItem(cache(s.key,s.side),JSON.stringify(body))}catch{}
 last=s.side;const seq=++s.seq;msg('시안 저장 중…');
 s.tail=s.tail.then(async()=>{
  if(s.failed)return;
  try{
   const result=await request('save',{...body,rev:s.rev});s.rev=result.rev;
   if(seq===s.seq){try{const id=cache(s.key,s.side);if(localStorage.getItem(id)===JSON.stringify(body))localStorage.removeItem(id)}catch{}
    if(state===s)msg(body.ops.length?'4번 저장됨 · 최종 미적용':'시안 없음')}
  }catch(e){s.failed=true;if(state===s){msg(e.message+' · 새로고침으로 재시도');update()}}
 })
}
const pending=new Map();
async function change(){
 const key=identify(row),ticket=++token;
 source=field=null;versions={};state=null;active=false;drawing=null;update();
 await Promise.all(['m','p'].map(side=>pending.get(key+side)?.tail));
 if(ticket!==token)return;
 try{
  const result=await request('state?key='+key);
  if(ticket!==token)return;
  if(String(result.v)!==String(row.v)){msg('새 최종본이 있습니다. 새로고침해 주세요.');toggle.title=report.textContent;return}
  if(!result.previous)throw Error('server');
  last=result.last||'m';
  for(const side of ['m','p']){
   const src=side==='p'?result.previous:result;
   const s=versions[side]={noSource:side==='p'&&!result.canPrevious,key,side,v:result.v,hint:result.hint,amount:100,area:'auto',ops:[],...src.draft,rev:src.rev,seq:0,tail:Promise.resolve(),redo:[],failed:false};
   pending.set(key+side,s);
   let recover;try{recover=JSON.parse(localStorage.getItem(cache(key,side)))}catch{}
   if(recover&&recover.side===side&&recover.v===s.v&&recover.baseRev===s.rev){
    Object.assign(s,{ops:recover.ops,amount:recover.amount,area:recover.area});state=s;el('liqArea').value=s.area;save()
   }
  }
  state=versions[selected()];update();
  if(requested){let next=requested;requested=false;enter(next)}
 }catch(e){if(ticket===token){msg('리퀴파이 서버 연결 실패 · 새로고침해 주세요.');toggle.title=report.textContent}}
}
function enter(side=selected()){
 if(busy)return;
 if(!state){requested=side;el('status').textContent='시안 불러오는 중';change().then(()=>{if(!state&&requested)el('status').textContent=report.textContent});return}
 if(el('eraser')?.getAttribute('aria-pressed')==='true')el('eraser').click();
 if(ink?.enabled())el('pen').click();
 choose(side==='p'?1:2);
 state=versions[side];last=side;
 image=el(side);pane=image.parentElement;
 pane.insertBefore(canvas,pane.lastElementChild);pane.insertBefore(cursor,pane.lastElementChild);
 gain.value=state.amount;el('liqArea').value=state.area;
 active=true;update();draw();
 msg(state.failed?'저장 충돌 · 새로고침 필요':state.ops.length?'4번 시안 · 최종 미적용':'그려서 시작 · 최종 미적용');
 if(reviewProject==='1219_비너스'&&state.key==='F0606')msg('362번 사용자 완성본은 보존합니다. 시안만 가능합니다.');
 else if(state.noSource)msg('2번은 JPG 비교 전용입니다. 최종 적용은 3번에서 시작하세요.');
 else if(state.hint)msg(report.textContent+' · '+state.hint);
 if(!fullsize){el('fullsize').disabled=false;el('fullsize').click();el('fullsize').disabled=true}
 if(image.complete&&image.naturalWidth)acquire();else canvas.hidden=true;
}
function leave(){requested=false;if(!active)return;finish();active=false;source=field=null;update();draw()}
function xy(e){
 const {r,w,x,y}=base(),cx=e.clientX-r.left,cy=e.clientY-r.top;
 const radius=+rad.value/1000;
 Object.assign(cursor.style,{width:2*radius*w+'px',height:2*radius*w+'px',left:cx+'px',top:cy+'px'});
 cursor.hidden=false;return [(cx-x)/w,(cy-y)/w]
}
function begin(e){
 if(e.currentTarget!==pane||!active||!field||busy||!e.isPrimary||e.button!==0||e.shiftKey||state.failed)return;
 const p=xy(e);if(p[0]<0||p[0]>1||p[1]<0||p[1]>sh/sw)return;
 e.stopImmediatePropagation();e.preventDefault();pane.setPointerCapture(e.pointerId);
 drawing={t:type.value,p:+strength.value/100,r:+rad.value/1000,pts:p};
}
function move(e){
 if(e.currentTarget!==pane||!active||e.shiftKey&&!drawing)return;
 const [x,y]=xy(e);if(!drawing)return;e.stopImmediatePropagation();
 const q=drawing,a=q.pts.at(-2),b=q.pts.at(-1);
 if(Math.hypot(x-a,y-b)<.00015||q.pts.length>=8000)return;
 if(x<-.1||x>1.1||y<-.1||y>sh/sw+.1)return;
 field.seg(q.t,a,b,x,y,q.r,q.p);q.pts.push(x,y);schedule()
}
function finish(){
 if(!drawing)return;
 const op=drawing;drawing=null;
 if(op.pts.length===2){if(op.t==='push')return;applyOp(field,op)}
 state.ops.push(op);state.redo=[];update();schedule();save()
}
function undo(redo=false){
 if(busy||!state)return;finish();const a=redo?state.redo:state.ops,b=redo?state.ops:state.redo;
 if(!a.length)return;b.push(a.pop());rebuild();save()
}
for(const img of [el('m'),el('p')]){
 const pane=img.parentElement;
 pane.addEventListener('pointerdown',begin,true);pane.addEventListener('pointermove',move,true);
for(const name of ['pointerup','lostpointercapture','pointercancel'])pane.addEventListener(name,finish,true);
pane.addEventListener('pointerleave',()=>cursor.hidden=true);
pane.addEventListener('dblclick',e=>{if(active)e.stopImmediatePropagation()},true);
img.addEventListener('load',()=>{if(img===image)acquire()});new ResizeObserver(schedule).observe(pane);
}
toggle.onclick=()=>active?leave():enter();version.onclick=()=>{if(!active)enter(resume())};
el('liqUndo').onclick=()=>undo();el('liqRedo').onclick=()=>undo(true);
el('liqReset').onclick=()=>{if(!busy&&state?.ops.length&&confirm('현재 사진의 4번 시안을 비울까요? 3번 최종본은 유지됩니다.')){state.redo=state.ops.slice().reverse();state.ops=[];rebuild();save()}};
for(const c of [strength,rad,type,gain])c.oninput=()=>{if(field){field.amt=+gain.value/100;state.amount=+gain.value}update();schedule()};
gain.onchange=save;el('liqArea').onchange=save;
for(const c of [strength,rad,type,gain,el('liqArea')])c.addEventListener('change',()=>c.blur());
el('pen').addEventListener('click',()=>{if(active)leave()},true);
window.addEventListener('keydown',e=>{
 if(e.target.matches('textarea,input[type=text],input[type=search]')||e.isComposing||el('eraseDialog').open)return;
 const stop=()=>{e.preventDefault();e.stopImmediatePropagation()};
 if(e.key==='4'&&!e.ctrlKey&&!e.metaKey&&(active||!version.hidden)){stop();if(!active)enter(resume());return}
 if(!active)return;
 if(e.code==='KeyZ'&&(e.ctrlKey||e.metaKey)){stop();if(!e.repeat)undo(e.shiftKey);return}
 if(e.key==='['||e.key===']'){stop();rad.value=+rad.value*(e.key===']'?1.15:1/1.15);update();return}
 if(e.key==='Escape'){stop();leave();return}
 if(e.code==='KeyB'||e.code==='KeyE')leave();
 if(e.code==='Space'){stop();if(!e.repeat)choose(0)}
},true);
apply.onclick=async()=>{
 if(!state||busy||apply.disabled||state.noSource)return;finish();const s=state;
 if(!confirm(label(s.side)+'을 바탕으로 만든 4번을 3번 최종본으로 적용할까요?'+(s.side==='p'?' 현재 3번에서만 바뀐 내용은 새 최종본에 포함되지 않습니다.':'')+' 지금의 3번은 2번에 보관됩니다. PSD와 JPG가 갱신되고 이 작업은 브랜드별 최우선 학습 사례로 기록됩니다.'))return;
 busy=true;update();await s.tail;
 try{
  if(s.failed)throw Error('시안이 저장되지 않았습니다');
  msg('포토샵 작업 중…');
  const result=await request('apply',{key:s.key,v:s.v,side:s.side,rev:s.rev});
  const t=items.find(t=>identify(t)===s.key);t.v=result.v;
  t.note=t.note.split(' · 리퀴파이 직접 적용')[0]+' · 리퀴파이 직접 적용';
  if(row===t)el('meta').textContent=t.note;
  if(identify(row)===s.key){leave();choose(2);loadPhotos();await change();el('status').textContent='최종 적용 · 학습 기록 완료'}
 }catch(e){if(state===s)msg(e.message)}finally{busy=false;update()}
};
toggle.hidden=false;
window.lq={leave,change,schedule};change();
