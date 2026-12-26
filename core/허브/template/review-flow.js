/* 보정 상태는 사진 키별로, 마지막 위치는 폴더별로 보관한다. */
window.ReviewFlow = function(project, server) {
  'use strict';
  const q = s=>document.querySelector(s);
  const prefix = 'retouch.review.2/'+project+'/';
  const create=(tag,cl,label)=>{const e=document.createElement(tag);e.className=cl;e.textContent=label||'';return e};
  const button=(text,fn,cls='')=>{
    const e=create('button','rvBtn '+cls,text);e.type='button';if(text==='+'||text==='−')e.title=text==='+'?'확대 (+)':'축소 (−)';
    e.onclick=ev=>{ev.preventDefault();ev.stopPropagation();e.blur();fn()};return e
  };
  const style=create('style','',`
  .rvBar,.rvPair{display:inline-flex;align-items:center;justify-content:flex-start;gap:5px;flex-wrap:wrap;vertical-align:middle;font:13px/1.35 -apple-system,BlinkMacSystemFont,sans-serif}
  .rvBar{gap:7px}.rvPair{gap:3px}.rvPair[hidden],.rvBar[hidden],[data-rv-hidden]{display:none!important}
  .rvBar .rvBtn,.rvPair .rvBtn,button.rvBtn{margin:0;padding:5px 9px;min-height:29px;font:inherit;font-size:12px;font-weight:500;letter-spacing:0;white-space:nowrap;border:1px solid #454b52;border-radius:6px;background:#262a30;color:#d8dce2;cursor:pointer;line-height:1.35}
  button.rvBtn:hover{border-color:#a7b0bc;color:white}button.rvBtn:focus-visible{outline:2px solid #adcdf5}
  button.rvBtn[aria-pressed=true]{background:#d2e4f9;color:#152539;border-color:transparent}
  button.rvDone[aria-pressed=true]{background:#a3e4c7;color:#112b23}
  button.rvOpen[aria-pressed=true]{background:#ffc28d;color:#3b210e}
  .rvOpen[aria-pressed=true]::before,.rvDone[aria-pressed=true]::before{content:'✓ ';font-weight:700}
  .rvNote{font:12px/1.4 -apple-system,sans-serif;color:#bdd1dd}.rvNote.error{color:#ffba8a}
  .rvActions{padding:8px 0;display:flex;gap:8px;align-items:center;flex-wrap:wrap}
  .rvSurface{position:relative;isolation:isolate}
  .rvCorner{position:absolute!important;inset:10px 10px auto auto!important;z-index:4;display:inline-flex!important;align-items:center;width:max-content!important;max-width:calc(100% - 16px);margin:0!important;padding:3px!important;gap:0;line-height:1;box-sizing:border-box;border:1px solid #ffffff35;background:#13191ff2;border-radius:9px;box-shadow:0 1px 5px #0003;cursor:default;touch-action:manipulation}
  .rvCorner .rvPair{display:inline-flex;flex-wrap:nowrap;margin:0;gap:2px}
  .rvCorner .rvPair button.rvBtn{margin:0;padding:6px 11px;min-height:30px;background:transparent;border:0;color:#d9dfe4;font-weight:600;font-size:13px}
  .rvCorner .rvPair button.rvBtn:hover{background:#ffffff1c}
  .rvCorner .rvPair button.rvDone[aria-pressed=true]{background:#a3e4c7;color:#112b23}
  .rvCorner .rvPair button.rvOpen[aria-pressed=true]{background:#ffc28d;color:#3b210e}
  .rvPhoto{display:block;position:relative;isolation:isolate}
  .rvPhoto>a{display:block}
  .rvSurface>.rvChip,.rvPhoto>.rvChip,.rvGallery>.rvChip{position:absolute!important;inset:7px 7px auto auto!important;z-index:2;display:inline-flex;align-items:center;justify-content:center;gap:5px;font:600 12px/1.35 -apple-system,BlinkMacSystemFont,sans-serif;margin:0!important;box-sizing:border-box;border:1px solid #ffffff55;border-radius:7px;box-shadow:0 1px 5px #0003;min-height:27px;padding:4px 9px;cursor:pointer;touch-action:manipulation}
  button.rvChip[aria-pressed=false]{color:#542b0d;background:#ffe0bd}
  button.rvChip[aria-pressed=true]{color:#113e2e;background:#b4f0d4}
  button.rvChip::before{content:'';width:7px;height:7px;border:1.5px solid currentColor;border-radius:50%;box-sizing:content-box}
  button.rvChip[aria-pressed=true]::before{width:8px;height:4px;border:0;border-left:2px solid currentColor;border-bottom:2px solid currentColor;border-radius:0;transform:rotate(-45deg) translateY(-1px)}
  button.rvChip:hover{filter:brightness(1.06);box-shadow:0 1px 7px #0005}
  @media(max-width:620px){.rvCorner{inset:6px 6px auto auto!important}.rvCorner .rvPair button.rvBtn{padding:5px 7px;font-size:12px}}
  #tabs button[data-rvtab=open][aria-pressed=true]{background:#ffc28d;color:#3b210e}
  #groups button[data-rv-empty]{opacity:.45}#groups button[data-rv-empty]:hover{opacity:1}

  .rvActive{outline:2px solid #b5e6d6;outline-offset:2px}
  @media(max-width:720px){.rvBar .rvBtn,.rvPair .rvBtn{padding:4px 6px;font-size:12px}.rvBar{gap:4px}}
  `);
  style.textContent += `
  .rvKey{display:inline-grid;place-items:center;box-sizing:border-box;min-width:17px;height:17px;padding:0 3px;line-height:1;font:600 11px/1 ui-monospace,Menlo,monospace;border:1px solid currentColor;border-radius:4px;color:inherit;background:#ffffff16;vertical-align:middle;opacity:.86}
  .rvCorner .rvPair button .rvKey{margin-left:6px}
  .rvKeyGuide{display:inline-flex;align-items:center;gap:5px;font-size:12px;color:#d6dade;white-space:nowrap}
  .rvKeyGuide .rvKey:first-child{margin-right:4px}
  .rvToggleHint{display:inline-flex;align-items:center;gap:5px;white-space:nowrap;font:500 12px/1.2 -apple-system,BlinkMacSystemFont,sans-serif;color:#d6dade}
  .rvCorner .rvToggleHint{padding:0 7px 0 3px}
  @media(max-width:390px){.rvCorner .rvToggleHint{font-size:0;gap:0;padding-right:3px}}
  @media(max-width:620px){.rvCorner .rvPair button .rvKey{margin-left:3px}.rvCorner .rvPair button.rvBtn{padding-inline:5px}}
  `;
  document.head.append(style);
  const cache=new Map(), changes=new Set();
  // The combined list and each project's detail page address the same cut.
  function storageKey(k){
    if(project==='1217_통합'&&k.startsWith('s/')){
      return 'retouch.review.2/'+(k[2]==='D'?'1217_루이엔젤':'1217_비너스')+'/'+k;
    }
    return prefix+k
  }
  let notice='',failed=false;
  function get(k){try{return localStorage.getItem(storageKey(k))??cache.get(k)}catch{return cache.get(k)}}
  function put(k,v){cache.set(k,String(v));try{localStorage.setItem(storageKey(k),String(v))}catch{failed=true}}
  function notify(){
    document.querySelectorAll('.rvNote').forEach(el=>{
      el.textContent=failed?'저장 불가 · CSV로 보관하세요':notice;
      el.classList.toggle('error',failed||notice.includes('실패'))
    })
  }
  function emit(){for(const fn of changes)fn();notify()}
  const on=fn=>changes.add(fn);
  function record(id){try{return JSON.parse(get('s/'+id)||'null')}catch{return null}}
  const state=id=>record(id)?.state==='done'?'done':'open';
  const useServer=server && location.protocol==='http:' && location.hostname==='127.0.0.1';
  const endpoint='/review-status?project='+encodeURIComponent(project);
  function merge(id,r){
    if(r&&['open','done',''].includes(r.state)&&r.at>(record(id)?.at||0)){
      put('s/'+id,JSON.stringify(r));return true
    }
    return false
  }
  let loaded=!useServer;
  async function sync(id,r){
    if(!useServer)return;
    try{
      const res=await fetch(endpoint,id?{method:'POST',keepalive:true,headers:{'Content-Type':'application/json'},body:JSON.stringify({id,...r})}:{cache:'no-store'});
      if(!res.ok)throw Error();
      const data=await res.json();let changed=false;
      for(const [k,v] of Object.entries(data))if(merge(k,v))changed=true;
      notice='';if(!id&&!loaded){loaded=true;changed=true}if(changed)emit();else notify()
    }catch{notice='파일 저장 실패 · 브라우저에만 보관';loaded=true;notify()}
  }
  function mark(id,v){
    if(state(id)===v)return;
    const r={state:v,at:Math.max(Date.now(),(record(id)?.at||0)+1)};
    put('s/'+id,JSON.stringify(r));sync(id,r);emit()
  }
  addEventListener('storage',e=>{if(!e.key||e.key.startsWith(prefix+'s/')||(project==='1217_통합'&&e.key.includes('/s/')))emit()});
  addEventListener('pageshow',()=>{emit();sync()});
  addEventListener('focus',()=>sync());
  const shortcuts={done:'Q',open:'W'};
  const keyBadge=key=>{
    const el=create('kbd','rvKey',key);
    el.setAttribute('aria-hidden','true');
    return el
  };
  function toggleHint(){
    const hint=create('span','rvToggleHint');
    hint.append(keyBadge('Enter'),'전환');
    hint.title='Enter로 보정완료와 미완료 전환';
    return hint
  }
  function keyGuide(){
    const guide=create('span','rvKeyGuide');
    guide.append('보정완료 ',keyBadge(shortcuts.done),' 미완료 ',keyBadge(shortcuts.open),toggleHint());
    guide.title='사진에 마우스를 올린 뒤 단축키를 누르세요';
    return guide
  }
  function shortcut(e){
    if(e.shiftKey||e.target.closest?.('input,textarea,select,[contenteditable],[role=textbox]'))return;
    if(e.key==='Enter'||e.code==='NumpadEnter'){
      if(e.target.closest?.('button,a[href],summary,[role=button],[role=link]'))return;
      return 'toggle'
    }
    const letter=/^Key[QW]$/.test(e.code)?e.code[3]:String(e.key).toUpperCase();
    if(letter===shortcuts.done)return 'done';
    if(letter===shortcuts.open)return 'open'
  }
  function applyShortcut(id,action){
    mark(id,action==='toggle'?(state(id)==='done'?'open':'done'):action)
  }
  function cardKeys(){
    keys((key,e)=>{
      if(q('dialog[open]'))return false;
      const action=shortcut(e);
      if(!action)return false;
      const card=q('.rvPhoto:hover,.rvGallery:hover,article.rvSurface:hover')||
        e.target.closest?.('.rvPhoto,.rvGallery,article.rvSurface');
      const target=card?.querySelector(':scope > .rvChip');
      if(!target||!target.isConnected||!target.getClientRects().length)return false;
      if(!e.repeat)applyShortcut(target.dataset.reviewKey,action);
      return true
    })
  }
  function pair(id){
    const el=create('span','rvPair');
    for(const [s,title] of [['done','보정완료'],['open','미완료']]){
      const b=button(title,()=>mark(id,s),s==='done'?'rvDone':'rvOpen');
      b.setAttribute('aria-pressed',String(state(id)===s));b.title=title+'로 설정 ('+shortcuts[s]+')';
      b.setAttribute('aria-keyshortcuts',shortcuts[s].toLowerCase());
      b.append(keyBadge(shortcuts[s]));el.append(b)
    }
    return el
  }
  function isolate(el){
    for(const name of ['pointerdown','pointerup','mousedown','touchstart','dblclick','auxclick','wheel'])el.addEventListener(name,e=>e.stopPropagation());
    return el
  }
  function chip(id){
    const done=state(id)==='done',next=done?'미완료':'보정완료';
    const el=button(done?'보정완료':'미완료',()=>mark(id,done?'open':'done'),'rvChip');
    el.setAttribute('aria-pressed',String(done));el.title=next+'로 변경 · 보정완료 '+shortcuts.done+' / 미완료 '+shortcuts.open;
    el.title+=' · Enter 전환';
    el.dataset.reviewKey=id;
    el.append(keyBadge(shortcuts[done?'done':'open']));
    return isolate(el)
  }
  function photo(link,id){
    const wrap=create('div','rvPhoto');wrap.append(link,chip(id));return wrap
  }
  const observed=new WeakMap();
  const align=el=>{
    const img=observed.get(el),b=el.querySelector(':scope > .rvChip');
    if(!b||!img||!el.offsetWidth)return;
    const rect=el.getBoundingClientRect(),picture=img.getBoundingClientRect();
    const scale=rect.width/el.offsetWidth||1;
    b.style.setProperty('top',(Math.max(0,(picture.top-rect.top)/scale)+7)+'px','important');
    b.style.setProperty('right',(Math.max(0,(rect.right-picture.right)/scale)+7)+'px','important')
  };
  const watch=new ResizeObserver(changes=>{for(const {target} of changes)align(target)});
  function overlay(el,id){
    el.classList.add('rvSurface');el.querySelector(':scope > .rvChip')?.remove();
    const media=[...el.querySelectorAll('img,canvas')].pop();
    el.append(chip(id));
    if(media&&observed.get(el)!==media){observed.set(el,media);watch.observe(el)}
    requestAnimationFrame(()=>align(el))
  }
  function csv(rows){
    const titles={open:'미완료',done:'보정완료'};
    const sorted=rows.map(t=>[project,t.g,t.num,t.id,titles[state(t.id)]]).sort((a,b)=>['미완료','보정완료'].indexOf(a[4])-['미완료','보정완료'].indexOf(b[4]));
    const text=[['작업','폴더','사진 번호','사진 키','보정 상태'],...sorted].map(row=>row.map(v=>'"'+String(v).replaceAll('"','""')+'"').join(',')).join('\r\n');
    const url=URL.createObjectURL(new Blob(['\ufeff',text],{type:'text/csv;charset=utf-8'}));
    const a=create('a','');a.href=url;a.download=project+'_보정상태.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),5000)
  }
  function keys(fn){
    addEventListener('keydown',e=>{
      if(e.defaultPrevented||e.isComposing||e.altKey||e.metaKey||e.ctrlKey||e.target.isContentEditable||e.target.closest?.('input:not([type=checkbox]):not([type=range]),textarea,select,[contenteditable=true]')||((e.target.type==='range'||e.target.type==='checkbox')&&e.key.startsWith('Arrow'))||q('#eraseDialog[open]'))return;
      let key=e.key;
      if(['+','=','＋'].includes(key)||e.code==='NumpadAdd')key='+';
      if(['-','−','_'].includes(key)||e.code==='NumpadSubtract')key='-';
      if(fn(key,e)){e.preventDefault();e.stopImmediatePropagation()}
    },true)
  }
  function nav(opts){
    const {rows,current,go,host,scale}=opts;
    let only=new URLSearchParams(location.search).get('state')==='open',last='',ready=false;
    let bar=create('span','rvBar'), badge=isolate(create('span','rvCorner')), toggle=button('',()=>filter(!only),'rvOpen');
    const note=create('span','rvNote');note.role='status';
    const surface=opts.surface;
    surface.classList.add('rvSurface');surface.append(badge);
    badge.setAttribute('aria-keyshortcuts','Enter');
    bar.append(toggle);
    if(opts.plus){bar.append(button('−',()=>scale(-1)),button('+',()=>scale(1)))}
    if(opts.export)bar.append(button('상태 CSV ↓',()=>csv(rows())));
    bar.append(note);host.append(bar);
    const groupKey=g=>'last/'+(opts.view||'main')+'/'+g;
    const filtered=()=>rows().filter(t=>!only||state(t.id)==='open');
    const groups=xs=>[...new Set(xs.map(t=>t.g))];
    function url(){
      try{let u=new URL(location.href);if(only)u.searchParams.set('state','open');else u.searchParams.delete('state');
        if(opts.cut&&current())u.searchParams.set('cut',opts.cut(current()));
        if(u.href!==location.href)history.replaceState({},'',u)
      }catch{}
    }
    function choose(t){if(t)go(t,only)}
    function refresh(){
      let t=current();if(!t)return;
      const count=rows().filter(v=>state(v.id)==='open').length;
      if(!count&&only&&ready&&loaded)only=false;
      badge.replaceChildren(pair(t.id),toggleHint());toggle.textContent='미완료만 '+count;toggle.setAttribute('aria-pressed',String(only));
      toggle.title=count?'미완료 사진만 순서대로 보기':'모든 사진이 보정완료 상태입니다';
      toggle.disabled=!count;
      if(opts.decorate)opts.decorate(only,filtered());url();notify()
    }
    function saved(g,xs=filtered()){
      const a=xs.filter(t=>t.g===g);
      return a.find(t=>t.id===get(groupKey(g)))||a[0]
    }
    function jump(dir){
      const a=filtered(),gs=groups(a),i=gs.indexOf(current().g);
      if(gs.length)choose(saved(gs[(i+dir+gs.length)%gs.length],a))
    }
    function step(dir){
      const all=rows(),t=current(),i=all.findIndex(x=>x.id===t.id);
      for(let d=1;d<=all.length;d++){
        const next=all[(i+dir*d+all.length)%all.length];
        if(!only||state(next.id)==='open'){choose(next);return}
      }
      only=false;refresh()
    }
    function folder(g){let t=saved(g);if(!t){only=false;t=saved(g)}choose(t)}
    function filter(value){
      only=value;
      if(only&&state(current().id)!=='open'&&filtered().length)choose(filtered()[0]);else refresh()
    }
    function seen(){
      const t=current();if(!t)return;
      if(only&&ready&&loaded&&state(t.id)!=='open')only=false;
      put(groupKey(t.g),t.id);last=t.id;refresh()
    }
    function start(restore){
      const t=current();if(!t)return;
      const prev=restore&&get(groupKey(t.g))?saved(t.g,rows()):null;
      if(only&&filtered().length&&state(t.id)!=='open')choose(filtered()[0]);
      else if(prev&&prev.id!==t.id)choose(prev);
      ready=true;seen()
    }
    on(()=>{
      if(!ready||!current())return;
      if(only&&last===current().id&&state(last)!=='open'&&filtered().length)step(1);
      else refresh()
    });
    keys((k,e)=>{
      if(!current()||opts.active&&!opts.active())return false;
      const action=shortcut(e);
      if(action){
        if(!e.repeat)applyShortcut(current().id,action);
        return true
      }
      if(k==='+'||k==='-'){scale(k==='+'?1:-1);return true}
      if(k==='ArrowUp'||k==='ArrowDown'){jump(k==='ArrowDown'?1:-1);return true}
      if(k==='ArrowLeft'||k==='ArrowRight'){
        if(!only&&opts.special?.())return false;
        step(k==='ArrowLeft'?-1:1);return true
      }
      return false
    });
    return {seen,folder,jump,step,start,refresh,filter,filtered,isOnly:()=>only,bar}
  }
  function galleryZoom(targets,host){
    let ratio=1;
    const label=create('span','rvNoteZoom','100%');
    function scale(dir){
      ratio=dir?Math.max(.55,Math.min(3,ratio*(dir>0?1.2:1/1.2))):1;
      for(const t of targets())t.style.zoom=String(ratio);
      label.textContent=Math.round(ratio*100)+'%'
    }
    host.append(button('−',()=>scale(-1)),label,button('+',()=>scale(1)),button('맞춤',()=>scale(0)));
    keys(k=>{if(q('dialog[open]')||!['+','-'].includes(k))return false;scale(k==='+'?1:-1);return true})
  }
  return {nav,keys,button,create,state,pair,chip,photo,overlay,mark,on,csv,get,put,galleryZoom,notify,keyGuide,cardKeys}
};
