// Hit-test in CSS pixels. Compare the entire pointer path with each segment,
// including sparse samples, round caps and single-point marks.
function inkDistance(x,y,a,b,c,d){
  const u=c-a,v=d-b;
  const t=Math.max(0,Math.min(1,((x-a)*u+(y-b)*v)/(u*u+v*v||1)));
  return (x-a-t*u)**2+(y-b-t*v)**2;
}
function inkHit(s,box,ax,ay,bx,by,radius){
  const p=s.p, dx=bx-ax,dy=by-ay;
  const limit=(radius+Math.max(box.min||0,s.s*box.w)/2)**2;
  let x=box.x+p[0]*box.w,y=box.y+p[1]*box.h;
  if(inkDistance(x,y,ax,ay,bx,by)<=limit)return true;
  for(let i=2;i<p.length;i+=2){
    const u=box.x+p[i]*box.w,v=box.y+p[i+1]*box.h;
    if(inkDistance(u,v,ax,ay,bx,by)<=limit||
       inkDistance(ax,ay,x,y,u,v)<=limit||inkDistance(bx,by,x,y,u,v)<=limit)return true;
    const det=dx*(v-y)-dy*(u-x);
    if(det){
      const t=((x-ax)*(v-y)-(y-ay)*(u-x))/det;
      const h=((x-ax)*dy-(y-ay)*dx)/det;
      if(t>=0&&t<=1&&h>=0&&h<=1)return true;
    }
    x=u;y=v;
  }
  return false;
}
function lineEraser({panels,key,read,box,commit,paint,toggle}){
  const button=document.getElementById('eraser');
  let on=false,drag=null;
  const history=[];
  function set(value){
    on=value;
    button.setAttribute('aria-pressed',String(on));
    for(const panel of panels)panel.classList.toggle('inkErasing',on);
  }
  button.onclick=()=>{button.blur();finish();toggle(!on)};
  function sweep(e){
    if(!drag||e.pointerId!==drag.id||drag.key!==key())return;
    const x=e.clientX,y=e.clientY,prev=drag.last||[x,y];
    if(drag.last&&prev[0]===x&&prev[1]===y)return;
    drag.last=[x,y];
    const rect=box(drag.panel),left=drag.left.filter(s=>
      !inkHit(s,rect,prev[0],prev[1],x,y,e.pointerType==='touch'?7:3));
    if(left.length===drag.left.length)return;
    drag.left=left;paint();
  }
  function finish(cancel=false){
    const g=drag;drag=null;
    if(!g||g.key!==key()||g.left.length===g.before.length)return;
    if(cancel){paint();return}
    history.push({key:g.key,before:g.before.slice(),after:g.left.slice()});
    if(history.length>50)history.shift();
    commit(g.left);
  }
  function undo(){
    const k=key(),now=read();
    for(let i=history.length-1;i>=0;i--){
      const h=history[i];
      if(h.key!==k)continue;
      if(h.after.length!==now.length||!now.every((s,j)=>s===h.after[j]||
        (s.s===h.after[j].s&&s.color===h.after[j].color&&s.p.length===h.after[j].p.length&&
          s.p.every((v,n)=>v===h.after[j].p[n]))))return false;
      history.splice(i,1);commit(h.before);return true;
    }
    return false;
  }
  for(const panel of panels){
    panel.addEventListener('pointerdown',e=>{
      if(!on||e.shiftKey||e.button!==0||!e.isPrimary||panel.classList.contains('liquid')||
         e.target.closest('button,input,textarea,label,.rvCorner,a,select'))return;
      e.preventDefault();e.stopImmediatePropagation();
      const before=read();
      if(!key()||!before.length||drag)return;
      drag={key:key(),panel,id:e.pointerId,before,left:before};
      panel.setPointerCapture(e.pointerId);sweep(e);
    },true);
    panel.addEventListener('pointermove',e=>{
      if(!drag||drag.id!==e.pointerId)return;
      e.stopImmediatePropagation();sweep(e);
    },true);
    for(const type of ['pointerup','pointercancel','lostpointercapture']){
      panel.addEventListener(type,e=>{
        if(!drag||drag.id!==e.pointerId)return;
        if(type==='pointerup')sweep(e);
        finish(type==='pointercancel');
      },true);
    }
  }
  return {set,finish,undo,on:()=>on,busy:()=>!!drag,
    preview:strokes=>drag?.key===key()&&drag?drag.left:strokes,
    canUndo:()=>history.some(h=>h.key===key()&&!h.after.length)};
}

function reviewInk(cache,stage,activate){
  const options=[['#ff2929','빨강'],['#2985ff','파랑'],['#ffda28','노랑']];
  const safe=c=>options.some(([color])=>color===c)?c:options[0][0];
  const pen=document.getElementById('pen'),memo=document.getElementById('memo');
  const group=document.createElement('span');
  group.className='inkColors';group.setAttribute('role','group');group.setAttribute('aria-label','펜 색상');
  pen.after(group);
  const pref=cache+'-color';
  let color=safe();
  try{color=safe(localStorage.getItem(pref))}catch{}
  function select(){
    pen.style.setProperty('--ink',color);
    for(const b of group.children)b.setAttribute('aria-pressed',String(b.value===color));
  }
  for(const [hex,name] of options){
    const b=document.createElement('button');
    b.type='button';b.value=hex;b.style.setProperty('--ink',hex);
    b.title=name+' 펜';b.setAttribute('aria-label',b.title);
    b.onclick=()=>{
      color=hex;select();b.blur();
      try{localStorage.setItem(pref,color)}catch{}
      activate();
    };
    group.append(b);
  }
  select();
  const card=document.createElement('label');
  card.className='reviewMemo';card.htmlFor='memo';
  card.append('수정 메모',memo);stage.append(card);
  for(const type of ['wheel','pointerdown','click','dblclick','keyup','keydown']){
    card.addEventListener(type,e=>{
      e.stopPropagation();
      if(type==='keydown'&&e.key==='Escape'&&!e.isComposing)memo.blur();
    });
  }
  function fit(){
    const top=memo.scrollTop;
    memo.style.height='auto';
    memo.style.height=memo.scrollHeight+'px';
    memo.scrollTop=top;
  }
  memo.addEventListener('input',fit);
  if(window.ResizeObserver)new ResizeObserver(fit).observe(stage);
  else window.addEventListener('resize',fit);
  // A server started before the palette update can return the same points without color.
  function merge(mark,local){
    mark.strokes?.forEach((s,i)=>{
      const prior=local?.strokes?.[i];
      if(!s.color && prior?.color && s.p.length===prior.p.length &&
         s.p.every((n,j)=>Math.abs(n-prior.p[j])<0.000051))s.color=safe(prior.color);
    });
    return mark;
  }
  return {color:()=>color,safe,merge,update(ready){
    for(const b of group.children)b.disabled=!ready;
    fit();
  }};
}

// Store image-relative coordinates in the comparison server's marks format.
ink = (() => {
  const key = r => 'fashion_'+r.g+'_'+r.num;
  const rows = new Map(items.map(r => [key(r), r]));
  const cache = 'venus1219_2-fashion-pen-v1';
  const ns = 'http://www.w3.org/2000/svg';
  const surfaces = panes.map(f => {
    const svg = document.createElementNS(ns, 'svg');
    
    svg.setAttribute('aria-hidden','true');
    f.insertBefore(svg,f.lastElementChild);
    return svg;
  });
  const marks = {}, pending = new Set();
  let ready=false, enabled=false, hidden=false, active=null, lastClear=null, allClear=null;
  let saving=false, loading=false, timer, revision=0, online=false;
  const palette=reviewInk(cache,document.querySelector('#desk main'),()=>{
    if(!ready)return;
    finish();eraser.set(false);enabled=true;hidden=false;refresh();
  });
  const current = () => marks[key(row)] || {strokes:[],memo:''};
  let resumePen=false;
  const eraser=lineEraser({
    panels:panes,key:()=>key(row),read:()=>current().strokes,paint,
    box:f=>{
      const svg=surfaces[panes.indexOf(f)],view=svg.viewBox.baseVal,m=svg.getScreenCTM();
      return {x:m.e,y:m.f,w:view.width*m.a,h:view.height*m.d};
    },
    commit:strokes=>{
      hidden=false;allClear=null;lastClear=null;
      change([[key(row),{strokes}]]);
    },
    toggle:on=>{
      finish();
      if(on)resumePen=enabled;
      enabled=!on&&resumePen;
      eraser.set(on);hidden=false;refresh();
    }
  });
  const marked = () => [...rows.keys()].filter(k => marks[k]?.strokes?.length);
  const status = (txt,warn=false) => {
    $('saved').textContent=txt;
    $('saved').classList.toggle('warn',warn);
  };
  function remember(){
    try { localStorage.setItem(cache,JSON.stringify({marks,dirty:[...pending]}));return true }
    catch { return false }
  }
  // Only replay our own unsent edits after an interrupted save.
  try {
    const old=JSON.parse(localStorage.getItem(cache)||'{}');
    for(const k of rows.keys()) if(old.marks?.[k]) marks[k]=old.marks[k];
    if(!useVenusPenServer && localStorage.getItem('venus-transfer-1219_2-v1')===null)for(const k of Object.keys(marks))pending.add(k);
    for(const k of old.dirty||[]) if(rows.has(k)) pending.add(k);
  } catch {}
  const penFiles=attachVenusPenExport({rows,records:marks,finish});
  async function load(){
    if(loading||saving||active||eraser.busy()||$('eraseDialog').open)return;
    loading=true;
    const before=revision;
    try {
      const r=await portableMarks('../marks.json',{cache:'no-store'});
      if(!r.ok)throw Error();
      const data=await r.json();
      if(!active && !eraser.busy() && before===revision && !$('eraseDialog').open){
        for(const k of rows.keys()){
          if(pending.has(k))continue;
          if(data[k]) marks[k]=palette.merge(data[k],marks[k]);else delete marks[k];
        }
        online=true;remember();
        if(!pending.size)status(useVenusPenServer?'프로젝트 자동 저장':'브라우저 자동 저장');
      }
    } catch {
      online=false;status('브라우저에 저장 · 작업실 확인 필요',true);
    } finally {
      loading=false;const first=!ready;ready=true;refresh();if(first)penFiles.restore();
      if(pending.size)flush();
    }
  }
  window.saveInk=async()=>{
    finish()
    for(let i=0;i<30&&saving;i++)await new Promise(r=>setTimeout(r,100))
    await flush()
    return !pending.size
  }
  async function flush(){
    if(saving||!pending.size)return;
    saving=true;
    try {
      while(pending.size) {
        const k=pending.values().next().value, value=marks[k];
        const r=await portableMarks('../mark',{method:'POST',headers:{'Content-Type':'application/json'},
          body:JSON.stringify({key:k,mark:value||null})});
        if(!r.ok)throw Error();
        if(value===marks[k])pending.delete(k);
      }
      status(useVenusPenServer?'프로젝트에 저장됨':'브라우저에 저장');online=true;
    }catch{
      online=false;
      status(remember()?'브라우저에 저장 · 저장 재시도 중':'저장 실패',true);
    }finally{saving=false;remember()}
  }
  function change(entries){
    revision++;
    for(const [k,fields] of entries){
      const r=rows.get(k);
      const m={strokes:[],memo:'',...marks[k],...fields};
      if(m.strokes.length||m.memo){
        marks[k]={...m,id:'fashion__'+k,v:r.v,w:r.w,h:r.h,t:new Date().toISOString()};
      }else delete marks[k];
      pending.add(k);
    }
    remember();refresh();penFiles.changed();status('저장 중…');
    clearTimeout(timer);timer=setTimeout(flush,120);
  }
  function align(){
    surfaces.forEach((svg,i)=>{
      const a=panes[i].firstElementChild.style
      for(const key of ['transform','left','top','width','height'])svg.style[key]=a[key]
    });
  }
  function paint(){
    for(const svg of surfaces)svg.setAttribute('viewBox','0 0 '+row.w+' '+row.h);
    const strokes=eraser.preview(current().strokes);
    for(const svg of surfaces){
      svg.replaceChildren();
      if(hidden)continue;
      for(const s of active?[...strokes,active.stroke]:strokes){
        const el=document.createElementNS(ns,'polyline');
        const p=s.p.length===2?[...s.p,s.p[0]+.000001,s.p[1]]:s.p;
        el.setAttribute('points',p.map((v,i)=>v*(i%2?row.h:row.w)).join(' '));
        el.setAttribute('fill','none');el.setAttribute('stroke',palette.safe(s.color));
        el.setAttribute('stroke-width',s.s*row.w);
        el.setAttribute('stroke-linecap','round');el.setAttribute('stroke-linejoin','round');
        svg.append(el);
      }
    }
  }
  function refresh(){
    const m=current(),count=marked().length;
    document.body.classList.toggle('drawing',enabled);
    $('eraser').disabled=$('pen').disabled=!ready;
    $('pen').textContent=enabled?'펜 켜짐':'펜';
    $('pen').classList.toggle('on',enabled);
    $('pen').setAttribute('aria-pressed',String(enabled));
    $('hide').setAttribute('aria-pressed',String(hidden));
    $('hide').textContent=hidden?'표시 보기':'숨기기';
    $('undo').disabled=!ready||(!m.strokes.length&&lastClear?.k!==key(row)&&!allClear&&!eraser.canUndo());
    $('clear').disabled=!ready||!m.strokes.length;
    $('clearAll').disabled=!ready||!count;
    $('clearAll').textContent='전체 지우기'+(count?' · '+count+'컷':'');
    $('restore').hidden=!allClear;
    $('memo').disabled=!ready;
    if($('memo').value!==m.memo)$('memo').value=m.memo||'';
    palette.update(ready);
    for(const o of $('pick').options){
      const r=items.find(t=>t.n===o.value),mark=marks[key(r)];
      o.textContent=(mark?.strokes?.length?'● ':mark?.memo?'✎ ':'')+'img '+r.num;
    }
    align();paint();if($('queue').value==='pen')queueList();
  }
  function point(f,e,clamp=false){
    const rect=f.firstElementChild.getBoundingClientRect();
    const s=Math.min(rect.width/row.w,rect.height/row.h);
    if(!s)return null;
    const x=.5+(e.clientX-rect.left-rect.width/2)/(s*row.w);
    const y=.5+(e.clientY-rect.top-rect.height/2)/(s*row.h);
    if(!clamp&&(x<0||x>1||y<0||y>1))return null;
    return [x,y].map(v=>+Math.min(1,Math.max(0,v)).toFixed(4));
  }
  function finish(){
    eraser.finish();
    if(!active)return;
    const {stroke,k}=active;active=null;
    allClear=null;lastClear=null;
    change([[k,{strokes:[...(marks[k]?.strokes||[]),stroke]}]]);
  }
  for(const f of panes){
    f.addEventListener('pointerdown',e=>{
      if(!enabled||e.shiftKey||e.button!==0||!e.isPrimary)return;
      e.preventDefault();e.stopImmediatePropagation();
      const p=point(f,e);
      if(!p||active)return;
      const r=f.firstElementChild.getBoundingClientRect();
      const width=Math.min(r.width,r.height*row.w/row.h);
      hidden=false;start=null;
      active={k:key(row),id:e.pointerId,stroke:{p,color:palette.color(),s:+(Number($('brush').value)/width).toFixed(5)}};
      f.setPointerCapture(e.pointerId);refresh();
    },true);
    f.addEventListener('pointermove',e=>{
      if(!active||active.id!==e.pointerId)return;
      const p=active.stroke.p,q=point(f,e,true);
      if(q&&p.length<40000&&(p[p.length-2]!==q[0]||p[p.length-1]!==q[1])){
        p.push(...q);paint();
      }
    });
    for(const name of ['pointerup','pointercancel','lostpointercapture']){
      f.addEventListener(name,e=>{if(active?.id===e.pointerId)finish()});
    }
  }
  $('pen').onclick=()=>{finish();eraser.set(false);$('pen').blur();enabled=!enabled;if(enabled)hidden=false;refresh()};
  $('hide').onclick=()=>{finish();eraser.set(false);hidden=!hidden;if(hidden)enabled=false;refresh()};
  $('brush').oninput=()=>{$('weight').textContent=$('brush').value+'px'};
  $('brush').onchange=e=>e.target.blur();
  $('memo').oninput=e=>change([[key(row),{memo:e.target.value}]]);
  $('clear').onclick=()=>{
    const k=key(row);lastClear={k,strokes:current().strokes};
    change([[k,{strokes:[]}]]);
  };
  $('clearAll').onclick=()=>{
    $('markedCount').textContent=marked().length+'컷';
    $('eraseDialog').returnValue='cancel';$('eraseDialog').showModal();
  };
  $('eraseDialog').onclose=()=>{
    if($('eraseDialog').returnValue!=='erase')return;
    const keys=marked();if(!keys.length)return;
    allClear=keys.map(k=>[k,{strokes:marks[k].strokes}]);lastClear=null;
    change(keys.map(k=>[k,{strokes:[]}]));
  };
  $('restore').onclick=()=>{
    if(!allClear)return;
    const entries=allClear;allClear=null;hidden=false;change(entries);
  };
  $('undo').onclick=()=>{
    const k=key(row),strokes=current().strokes;
    if(allClear){$('restore').click();return}
    if(lastClear?.k===k){
      const prior=lastClear.strokes;lastClear=null;hidden=false;change([[k,{strokes:prior}]]);
    }else if(!eraser.undo()&&strokes.length)change([[k,{strokes:strokes.slice(0,-1)}]]);
  };
  function shortcut(e){
    if(e.code==='KeyE'&&(e.shiftKey||document.querySelector('.liquid,dialog[open]')))return false;
    const action={KeyB:'pen',KeyH:'hide',KeyE:'eraser'}[e.code];
    if(!action)return false;
    e.preventDefault();if(!e.repeat)$(action).click();return true;
  }
  window.addEventListener('pagehide',()=>{finish();remember();flush()});
  window.addEventListener('focus',()=>{if(!pending.size)load()});
  setInterval(()=>{if(pending.size)flush();else if(!online)load()},5000);
  new ResizeObserver(()=>{draw();align()}).observe(document.querySelector('main'));
  refresh();load();
  return {finish,refresh,align,marked:t=>!!(marks[key(t)]?.strokes?.length||marks[key(t)]?.memo),memo:t=>marks[key(t)]?.memo,enabled:()=>enabled||eraser.on(),shortcut,paint};
})();



// The browser remains the source of truth. Export only this project's pen records.
function attachVenusPenExport({rows,records,finish}) {
  const project='1219_비너스_2', format='venus-pen-1', session='venus-1219-2-pen-file';
  const save=document.getElementById('penDownload'), link=document.getElementById('penLink'), msg=document.getElementById('penFileState');
  const say=(s,error=false)=>{msg.textContent=s;msg.style.color=error?'#ffbd98':'#b3e7d6'};
  function snapshot(){
    const cuts={};
    for(const [key,r] of rows){
      const mark=records[key];if(!mark || (!mark.strokes?.length && !mark.memo)) continue;
      const bounds=mark.strokes.map(({p})=>{
        let left=r.w,top=r.h,right=0,bottom=0;
        for(let i=0;i<p.length;i+=2){
          const x=p[i]*r.w,y=p[i+1]*r.h;
          left=Math.min(left,x);top=Math.min(top,y);right=Math.max(right,x);bottom=Math.max(bottom,y);
        }
        return [Math.floor(left),Math.floor(top),Math.ceil(right),Math.ceil(bottom)];
      });
      cuts[key]={cut:r.n,num:r.num,folder:r.g,w:r.w,h:r.h,v:mark.v,t:mark.t,memo:mark.memo||'',strokes:mark.strokes,bounds};
    }
    return {format,project,cuts};
  }
  const pack=s=>JSON.stringify({...s,savedAt:new Date().toISOString()});
  const count=s=>Object.keys(s.cuts).length;
  save.onclick=()=>{
    finish();const s=snapshot();
    if(!count(s)){say('이 창에 펜·메모가 없습니다',true);return}
    const anchor=document.createElement('a'),url=URL.createObjectURL(new Blob([pack(s)],{type:'application/json'}));
    anchor.href=url;anchor.download='1219_venus_2_pen.json';anchor.click();
    setTimeout(()=>URL.revokeObjectURL(url),30000);say(count(s)+'컷 다운로드 요청');
  };
  const state=async(mode,val)=>{
    const db=await new Promise((resolve,reject)=>{
      const req=indexedDB.open(session,1);
      req.onupgradeneeded=()=>req.result.createObjectStore('files');
      req.onsuccess=()=>resolve(req.result);req.onerror=()=>reject(req.error);
    });
    try{return await new Promise((resolve,reject)=>{
      const tx=db.transaction('files',mode==='read'?'readonly':'readwrite'), store=tx.objectStore('files');
      const req=mode==='read'?store.get('link'):mode==='del'?store.delete('link'):store.put(val,'link');
      tx.oncomplete=()=>resolve(req.result);tx.onabort=()=>reject(tx.error);
    })}finally{db.close()}
  };
  let file=null,baseline=null,timer,dirty=false,writing=false,connected=false,loading=true;
  const opts={mode:'readwrite'};
  if(useVenusPenServer){
    link.hidden=true;msg.textContent='PC 자동 저장';return {restore(){},changed(){},snapshot};
  }
  function button(){
    link.textContent=connected?'연결 해제':file?'다시 연결':'펜 자동저장 연결';
    link.classList.toggle('on',connected);
    link.title=connected?'이 파일에 대한 자동 저장을 중단합니다':'1219_비너스_2 폴더에서 펜기록.json을 선택해 주세요. 이 프로젝트의 선과 메모만 저장합니다.';
  }
  function validate(text){
    const d=JSON.parse(text);
    if(d.format!==format||d.project!==project||!d.cuts||Array.isArray(d.cuts)||typeof d.cuts!=='object')throw Error('wrong');
    for(const k in d.cuts)if(!rows.has(k)||d.cuts[k]?.cut!==rows.get(k).n)throw Error('wrong');
    return d;
  }
  async function write(){
    if(!file||!connected||writing||!dirty)return;
    writing=true;
    try{
      do{
        dirty=false;
        const h=file,s=snapshot(),text=pack(s);
        if(await (await h.getFile()).text()!==baseline)throw Error('changed');
        const stream=await h.createWritable();
        try{await stream.write(text);await stream.close()}catch(e){try{await stream.abort()}catch{}throw e}
        if(await (await h.getFile()).text()!==text)throw Error('changed');
        baseline=text;say('파일 저장됨 · '+count(s)+'컷');
      }while(dirty && connected);
    }catch(e){
      connected=false;file=null;button();
      say(e.message==='changed'?'다른 수정이 있어 파일 저장 중지 · 별도 다운로드':'파일 저장 실패 · 펜 기록 ↓ 사용',true);
    }finally{writing=false}
  }
  async function connect(h){
    if(h.name.normalize('NFC')!=='펜기록.json')throw Error('wrong');
    if(await h.queryPermission(opts)!=='granted'&&await h.requestPermission(opts)!=='granted')throw Error('permission');
    const prior=await (await h.getFile()).text(),old=validate(prior),s=snapshot();
    if(count(old)&&JSON.stringify(old.cuts)!==JSON.stringify(s.cuts)){
      if(!count(s)||!confirm('연결 파일에는 '+count(old)+'컷이 있습니다. 현재 창의 '+count(s)+'컷으로 바꾸고 이후 변경사항도 이 파일에 저장할까요? 기존 파일을 유지하려면 취소 후 펜 기록 ↓를 눌러 주세요.'))throw Error('keep');
    }
    file=h;baseline=prior;connected=true;button();dirty=true;
    try{await state('put',h)}catch{}
    await write();
  }
  link.onclick=async()=>{
    if(loading||writing)return;
    link.disabled=true;
    try{
      finish();
      if(connected){connected=false;file=null;clearTimeout(timer);await state('del').catch(()=>{});say('파일 연결 해제');return}
      let h=file;
      if(!h){
        say('1219_비너스_2 폴더의 펜기록.json 선택');
        [h]=await window.showOpenFilePicker({multiple:false,types:[{description:'1219_비너스_2 폴더의 펜기록.json',accept:{'application/json':['.json']}}]});
      }
      await connect(h);
    }catch(e){
      file=null;connected=false;
      say(e.name==='AbortError'?'연결 취소':e.message==='wrong'?'1219_비너스_2의 펜기록.json 선택 필요':e.message==='keep'?'기존 파일 유지 · 펜 기록 ↓ 사용':'연결 불가 · 펜 기록 ↓ 사용',true);
    }finally{button();link.disabled=false}
  };
  async function restore(){
    link.disabled=true;link.hidden=typeof window.showOpenFilePicker!=='function';
    try{
      if(link.hidden)return;
      file=await state('read');if(!file){say('PC 저장은 첫 연결 필요');return}
      if(await file.queryPermission(opts)==='granted'){
        baseline=await (await file.getFile()).text();
        if(JSON.stringify(validate(baseline).cuts)===JSON.stringify(snapshot().cuts)){
          connected=true;say('파일 연결됨 · '+count(snapshot())+'컷');return
        }
      }
      say('자동 저장 재연결 필요',true);
    }catch{file=null}finally{loading=false;button();link.disabled=false}
  }
  function changed(){
    if(!connected)return;
    dirty=true;say('파일 저장 중…');clearTimeout(timer);timer=setTimeout(write,140);
  }
  window.addEventListener('pagehide',write);
  return {restore,changed,snapshot};
}
