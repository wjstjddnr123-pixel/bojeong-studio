'use strict'
let reviewSession,reviewPen=false
function reviewOpen(name,key){if(reviewSession?.name===name)reviewSession.open(key)}
function reviewTools(frame){
 const w=frame.contentWindow,d=w.document
 if(!d.getElementById('plus'))return
 const style=d.createElement('style')
 style.textContent='body,main{background:#121315!important;color:#eee!important}header,section,footer{background:#1c1d20!important;border-color:#323439!important}button,select,input,textarea{border-radius:7px!important;border-color:#36373b!important;background:#25262a!important;color:#dedee2!important;font:13px -apple-system,sans-serif!important}button:hover,button.active,button[aria-pressed=true]{color:#ffb58d!important;background:#392a23!important}input{accent-color:#ffad81}'
 d.head.append(style)
 w.addEventListener('keydown',e=>{
  if(e.ctrlKey||e.metaKey||e.altKey||e.target.closest?.('input,textarea,select,[contenteditable]')||d.querySelector('dialog[open]'))return
  if(!e.defaultPrevented&&['+','=','-'].includes(e.key))d.getElementById(e.key==='-'?'minus':'plus').click()
  if(/^Arrow|^[123=+\-]$/.test(e.key))e.preventDefault()
 })
 if(reviewPen){reviewPen=false;d.getElementById('pen')?.click()}
}
function reviewHint(m,r){
 const t=m.issue||'',lines=[]
 if(m.note&&m.status!=='반영됨')return m.note
 const hints=[
 [/역광|창틀/,'창틀의 직선과 역광 경계가 유지되도록 인물과 창틀을 분리해 주세요.'],
 [/천장|기기/,'천장 기기의 경계를 확인하고 이음새가 드러나는 부분만 주변 질감과 연결해 주세요.'],
 [/드레스 옆선|원단|목끈/,'의상의 패턴과 목끈을 보호하고 몸과 만나는 옷의 외곽선을 정리해 주세요.'],
 [/승모|어깨/,'어깨 끝을 고정하고 목에서 어깨로 이어지는 승모선을 부드럽게 다듬어 주세요.'],
 [/겨드랑|부유방/,'겨드랑이의 주름은 주된 선만 남기고 피부결과 명암이 이어지게 해 주세요.'],
 [/팔|상완|하완/,'팔 전체를 확인해 팔꿈치 전후의 굴곡을 한두 개의 곡선으로 연결해 주세요.'],
 [/허리|옆구리|복부/,'팔과 허리의 경계를 분리하고 옷과 몸의 접점부터 자연스럽게 연결해 주세요.'],
 [/명암|번짐|피부|경계/,'주변의 질감과 밝기를 기준으로 번짐이나 끊긴 경계만 정리해 주세요.'],
 [/벽|커튼|배경|소품|베일|장식|보석|왜곡/,'배경과 장식은 입력 형태로 고정하고 인물 경계만 분리해 주세요.']]
 for(const [re,line] of hints)if(re.test(t))lines.push(line)
 if(m.memo)lines.unshift(m.memo)
 if(m.ink&&m.bounds?.length)lines.unshift('표시 영역 '+m.bounds.map(a=>a.join(', ')).join(' / ')+' 부근을 우선 확인하고 전체 곡선과 연결해 주세요. 좌표는 사진 왼쪽 위 기준 백분율입니다.')
 if(!lines.length)lines.push((m.parts?.length?m.parts.slice(0,3).join('·')+' 부위와 ':'')+'전체 윤곽을 다시 확인하고, 배경이나 의상 손상 없이 보정이 부족한 부분만 조정해 주세요.')
 return lines.slice(0,4).join('\n').slice(0,1000)
}
async function photoDesk(j,seq){
 const name=project,brand=b,pref='review/'+brand+'/'+name+'/',valid=()=>epoch===seq&&page==='gallery'
 localStorage['review/'+brand]=name
 body.innerHTML='<div class="rd"><div class="rdLine"><button id="rdPrev" class="rdArr" title="이전 프로젝트 (＜)">‹</button><select aria-label="프로젝트" id="rdProject"></select><button id="rdNext" class="rdArr" title="다음 프로젝트 (＞)">›</button><span id="rdIndex"></span><div class="grow"></div><div id="rdFolders" class="rdLine"></div></div><div class="rdLine rdStats"><b id="rdCount"></b><span id="rdSummary"></span><div class="grow"></div><button id="rdResume">이어서 검수</button><button class="primary" id="rdBatch" disabled>제안 전체 적용</button></div><div class="rdLine rdTools"><div id="rdTabs"></div><select id="rdFolder" aria-label="폴더"></select><select id="rdMore" aria-label="세부 필터"></select><div class="grow"></div><input type="search" id="rdFind" placeholder="컷 번호, 메모" aria-label="사진 검색"><label>크기 <input id="rdScale" type="range" min="126" max="342" step="6" aria-label="갤러리 크기"></label></div><div id="rdGrid"></div></div>'
 const inputs=(j||state.jobs.find(job=>job.name===name))?.rows||[]
 const other=visibleBrands().find(o=>o.id!==brand&&inputs.some(row=>(row.src||'').normalize().split('/').slice(0,-1).some(dir=>dir===o.name||dir.endsWith('_'+o.name)||dir.endsWith('_'+o.name+'_2'))))
 const warning=other?'입력 경로에 '+other.name+' 폴더가 있습니다. 이 프로젝트는 '+controlLabel(brand)+' 설정으로 보정합니다.':''
 if(warning){
  const line=document.createElement('div');line.className='rdWarning';line.textContent=warning
  $('rdFolders').parentNode.after(line)
 }
 const grid=$('rdGrid'),slider=$('rdScale'),menu=$('rdProject'),folder=$('rdFolder'),more=$('rdMore'),search=$('rdFind')
 let meta={},pictures=[],list=[],tab=localStorage[pref+'tab']||'all',k,reader,poll,submitting=false,refreshId=0
 const details=r=>meta[r.k]||{},title=r=>r.stem||r.num,waiting=m=>m.status==='승인 대기'
 const noteKey=(r,m)=>pref+r.k+'/'+m.stamp
 const note=r=>localStorage[noteKey(r,details(r))]??reviewHint(details(r),r)
 const latest=r=>details(r).stamp||r.v||j?.id
 const url=(r,side='m',thumb=false)=>{
  if(side==='new')return '/proposed?project='+enc(name)+'&k='+enc(r.k)+'&version='+enc(details(r).version)
  if(j)return '/live/'+enc(name)+'/비교/'+(thumb?'thumb':'full')+'/'+r.n+'_'+side+'.jpg?v='+enc(latest(r))
  if(thumb)return '/'+enc(name)+'/HTML/자료/'+(r.k[0]==='B'?'비교/14W1983BK/6/img%20'+r.num+'.jpg':'thumb/'+r.k+'.jpg')+'?v='+enc(latest(r))
  return '/version?project='+enc(name)+'&k='+enc(r.k)+'&side='+side+'&v='+enc(latest(r))
 }
 const batch=()=>pictures.filter(r=>{const m=details(r);return m.needed&&!m.locked&&!m.busy&&!waiting(m)})
 const tag=(r,m)=>m.busy?m.status:waiting(m)?'승인 대기':m.needed?'재검 필요':m.status==='반영됨'?'반영됨':r.result?.verdict==='승인'?'AI 통과':j?'시안':r.passed&&r.status==='done'?'3차 승인':r.status==='done'?'완료':r.status?'검수 중':'미완료'
 const opts=()=>pictures.map(r=>r.g).filter(Boolean)
 let projects=[]
 function change(i){
  if(!projects.length)return
  const [id,n]=projects[(i+projects.length)%projects.length]
  if(n===name)return
  close();return openPage(id,'gallery',n)
 }
 function hop(by){return change(menu.selectedIndex+by)}
 function menus(data){
  projects=visibleBrands().flatMap(r=>(data?.[r.id]||[]).map(n=>[r.id,n]))
  if(!projects.some(a=>a[1]===name))projects.unshift([brand,name])
  for(const [id,n] of projects)menu.add(new Option(controlLabel(id)+'  ·  '+n.slice(0,2)+'월 '+n.slice(2,4)+'일'+(n.endsWith('_2')?'  ·  2차':''),n))
  menu.value=name;menu.onchange=()=>change(menu.selectedIndex)
  $('rdIndex').textContent=(menu.selectedIndex+1)+' / '+projects.length
  $('rdPrev').disabled=$('rdNext').disabled=projects.length<2
  $('rdPrev').onclick=()=>hop(-1);$('rdNext').onclick=()=>hop(1)
 }
 folderLinks($('rdFolders'),name,!j)
 const link=document.createElement('button');link.textContent=j?'작업 현황':'납품 ZIP';$('rdFolders').append(link)
 link.onclick=async()=>{if(j)return go('queue');if(confirm('3차 승인을 확인하고 이 프로젝트의 납품 ZIP을 갱신할까요?'))toast(await api('delivery'))}
 slider.value=localStorage.rdScale||192
 slider.oninput=()=>grid.style.setProperty('--size',(localStorage.rdScale=slider.value)+'px');slider.oninput()
 const filters=j?['세부 필터','펜 · 메모','입력만 사용','이전 방식']:['세부 필터','펜 · 메모','미완료','검수 중','완료','3차 미승인']
 filters.forEach(v=>more.add(new Option(v)))
 more.value=localStorage[pref+'more']||filters[0];if(more.selectedIndex===-1)more.selectedIndex=0
 more.onchange=()=>{localStorage[pref+'more']=more.value;draw()}
 folder.onchange=()=>{localStorage[pref+'folder']=folder.value;draw()};search.oninput=()=>draw()
 $('rdResume').onclick=()=>open(list.find(r=>r.k===localStorage[pref+'last'])?.k||list[0]?.k)
 $('rdBatch').onclick=()=>start(batch(),true)
 function draw(){
  if(!valid())return
  const needed=pictures.filter(r=>details(r).needed).length,pending=pictures.filter(r=>waiting(details(r))).length,doing=pictures.filter(r=>details(r).busy).length
  $('rdCount').textContent=j?(pictures.length+' / '+j.rows.length+'컷'):(pictures.length+'컷')
  $('rdSummary').textContent=[j?j.state:'3차 승인 '+pictures.filter(r=>r.passed&&r.status==='done').length+'컷',doing?'시안 생성 중 '+doing+'컷':'','승인 전까지 기존 사진 유지'].filter(Boolean).join('　·　')
  $('rdBatch').textContent='제안 전체 적용  '+batch().length
  $('rdBatch').disabled=!batch().length||submitting
  $('rdTabs').innerHTML=[['all','전체',pictures.length],['redo','재검 필요',needed],['draft','승인 대기',pending]].map(([id,s,n])=>'<button data-tab="'+id+'" aria-pressed="'+(tab===id)+'">'+s+' <span>'+n+'</span></button>').join('')
  all('#rdTabs button').forEach(el=>el.onclick=()=>{tab=localStorage[pref+'tab']=el.dataset.tab;draw()})
  const q=search.value.toLowerCase().trim()
  list=pictures.filter(r=>{
   const m=details(r)
   return (tab==='all'||(tab==='redo'?m.needed:waiting(m)))&&(!folder.value||r.g===folder.value)&&
    [true,m.memo||m.ink,...(j?[r.result.inputOnly,!r.result.inputOnly]:[!r.status,r.status==='open',r.status==='done',!r.passed||r.status!=='done'])][more.selectedIndex]&&
    [title(r),r.product,r.group,m.memo,m.issue,m.evidence].join(' ').toLowerCase().includes(q)
  })
  $('rdResume').disabled=!list.length
  const cards=new Map(Array.from(grid.children,el=>[el.dataset.key,el]))
  let pos=0
  for(const r of list){
   const m=details(r),src=url(r,'m',true),status=tag(r,m)
   let el=cards.get(r.k);cards.delete(r.k)
   if(!el){el=document.createElement('button');el.dataset.key=r.k;el.className='rdCard';el.innerHTML='<div><img loading="lazy" decoding="async" alt=""><span></span></div><b></b><small></small>';el.onclick=()=>open(r.k)}
   const img=el.querySelector('img')
   if(img.getAttribute('src')!==src)img.src=src
   el.dataset.type=waiting(m)?'draft':m.needed?'redo':'normal'
   el.classList.toggle('chosen',localStorage[pref+'last']===r.k)
   el.querySelector('span').textContent=status
   el.querySelector('b').textContent=title(r)
   el.querySelector('small').textContent=[r.g,m.ink?'펜':'',m.memo?'메모':'',r.sample?'대표':''].filter(Boolean).join('  ·  ')
   if(grid.children[pos]!==el)grid.insertBefore(el,grid.children[pos]||null)
   pos++
  }
  for(const el of cards.values())el.remove()
  if(!list.length)grid.innerHTML='<p>'+(pictures.length?'이 조건에 맞는 사진이 없습니다.':'첫 시안부터 여기에 표시됩니다.')+'</p>'
 }
 function schedule(){
  clearTimeout(poll)
  if(valid()&&(j?.running||pictures.some(r=>details(r).busy)))refresh=poll=setTimeout(()=>load(false).catch(e=>{toast(e.message);schedule()}),2200)
 }
 async function load(first,changed=false){
  const id=++refreshId
  const [next,data,idx]=await Promise.all([!first&&j?api('review-job'):!j&&changed?api('cuts'):null,api('recheck-list'),first?api('review-projects'):null])
  if(!valid()||id!==refreshId)return
  if(next?.done){const last=k;close();await go('gallery',name);if(last&&reviewSession?.valid())reviewOpen(name,last);return}
  const wasRunning=j?.running
  if(j&&next)j=next
  if(!j&&next)rows=next
  if(first)menus(idx)
  const prev=meta[k];meta=data
  pictures=j?j.rows.filter(r=>r.result):rows
  const old=folder.value||localStorage[pref+'folder']
  folder.innerHTML='<option value="">전체 폴더</option>'
  for(const g of new Set(opts()))folder.add(new Option(g+' 폴더',g))
  if(old)folder.value=old
  if(folder.selectedIndex<0)folder.selectedIndex=0
  draw();schedule()
  if(reader&&meta[k]&&(changed||wasRunning!==j?.running||JSON.stringify(prev)!==JSON.stringify(meta[k])))reader.update()
 }
 async function start(target,bulk=false){
  if(submitting||!target.length)return
  const items=target.map(r=>({key:r.k,stamp:details(r).stamp,note:note(r).trim()}))
  if(items.some(x=>!x.note))return toast('수정 제안을 입력해 주세요.')
  const who=localStorage.mainProvider||provider
  const preview=bulk?'':items[0].note+'\n\n'
  if(!confirm((warning?warning+'\n\n':'')+preview+name+' · '+(bulk?'이 프로젝트의 재검 대상 '+items.length+'컷':title(target[0])+' 한 컷')+'\n입력 사진과 수정 지시를 '+labels[who]+'에 보내 새 시안을 만들까요?\n현재 사진은 승인 후에만 교체합니다.'))return
  submitting=true
  try{
   const count=await api('recheck-start',{items,which:who,choice:chosenAI(who),bulk,consent:true})
   toast(count+'컷의 새 시안을 요청했습니다.')
  }finally{submitting=false;if(valid())await load(false,true)}
 }
 function close(){reader?.destroy();reader=null;k=null}
 function open(key){
  if(!valid()||!key)return
  if(!list.some(r=>r.k===key)){
   tab=localStorage[pref+'tab']='all';search.value=folder.value='';more.selectedIndex=0;draw()
  }
  if(!list.some(r=>r.k===key))return
  close()
  reader=reviewReader({
   name,get live(){return j},get pics(){return list},get all(){return pictures},url,title,details,note,tag,waiting,close,start,hop,
   select(r){k=localStorage[pref+'last']=r.k},
   edit(r,v){localStorage[noteKey(r,details(r))]=v},
   advanced(r,pen){close();reviewPen=pen;if(j)openLive(j,r);else view(r)},
   async action(op,r,value){
    const m=details(r),key=noteKey(r,m)
    if(op==='approve'&&!confirm(title(r)+'의 새 시안을 '+(j?'현재 작업':'최종본')+'에 반영할까요? 직전본 한 세트를 보관합니다.'))return
    if(op==='reject'&&!confirm('이 새 시안만 제외하고 이전 사진을 유지할까요?'))return
    await api('recheck-'+op,{key:r.k,stamp:m.stamp,version:m.version,value,approve:op==='approve'})
    if(op==='approve')localStorage.removeItem(key)
    if(valid())await load(false,true)
   }
  },key)
 }
 reviewSession={name,open,hop,valid}
 await load(true)
}


function reviewReader(ctx,key){
 const box=document.createElement('section')
 box.id='proofDesk';box.setAttribute('aria-label','사진 검수')
 box.innerHTML='<div class="rdLine proofTop"><button id="rdBack">‹　갤러리</button><span id="rdName"></span><b id="rdNumber"></b><div class="grow"></div><button id="rdLeft" class="rdArr" title="이전 사진">‹</button><span id="rdPos"></span><button id="rdRight" class="rdArr" title="다음 사진">›</button><button id="rdSkip">다음 재검 →</button></div><div class="proofMain"><div id="rdStage"><div id="rdWait"></div></div><div id="rdSide"></div></div><div class="rdLine proofBottom"><div id="rdViews"></div><div class="grow"></div><button id="rdLess" title="축소 (−)">−</button><button id="rdFit" title="화면 맞춤">맞춤</button><button id="rdActual">100%</button><button id="rdPlus" title="확대 (+)">＋</button><div class="grow"></div><button id="rdPen">펜　B</button><button id="rdAdv"></button></div>'
 document.body.append(box)
 const stage=$('rdStage'),side=$('rdSide'),wait=$('rdWait'),views=$('rdViews')
 const cache=new Map()
 let inspected='',current,mode='m',z=1,dx=0,dy=0,drag,shown,loaded=false,ticket=0,timer,freeze=false
 $('rdBack').onclick=ctx.close;$('rdLeft').onclick=()=>move(-1);$('rdRight').onclick=()=>move(1)
 $('rdSkip').onclick=()=>move(1,'redo')
 $('rdName').textContent=ctx.name
 $('rdPen').onclick=()=>ctx.advanced(current,true)
 $('rdAdv').textContent=ctx.live?'펜 · 메모':'리퀴 · 3차 검수'
 $('rdAdv').onclick=()=>ctx.advanced(current,false)
 $('rdPlus').onclick=()=>zoom(z*1.25);$('rdLess').onclick=()=>zoom(z/1.25);$('rdFit').onclick=()=>zoom(1)
 $('rdActual').onclick=()=>{if(loaded)zoom(1/fit()/devicePixelRatio)}
 function fit(){return Math.min(stage.clientWidth/shown.naturalWidth,stage.clientHeight/shown.naturalHeight)}
 function place(){
  if(!loaded)return
  const scale=z*fit(),w=shown.naturalWidth*scale,h=shown.naturalHeight*scale
  const clamp=(a,b)=>Math.max(-Math.max(b,0),Math.min(a,Math.max(b,0)))
  dx=clamp(dx,(w-stage.clientWidth)/2);dy=clamp(dy,(h-stage.clientHeight)/2)
  shown.style.transform='translate3d('+dx+'px,'+dy+'px,0) scale('+scale+')'
  $('rdFit').textContent=z===1?'맞춤':Math.round(scale*100*devicePixelRatio)+'%'
  $('rdFit').title=shown.naturalWidth+' × '+shown.naturalHeight+'　·　화면 맞춤'
  stage.style.cursor=drag?'grabbing':z===1?'zoom-in':'grab'
 }
 const observer=new ResizeObserver(place);observer.observe(stage)
 function zoom(level,x=0,y=0){
  const next=Math.max(1,Math.min(level,32)),q=next/z
  dx=x+(dx-x)*q;dy=y+(dy-y)*q;z=next;place()
 }
 function local(e){const a=stage.getBoundingClientRect();return [e.clientX-a.left-a.width/2,e.clientY-a.top-a.height/2]}
 stage.onwheel=e=>{e.preventDefault();zoom(z*Math.exp(-e.deltaY*.0025),...local(e))}
 stage.onpointerdown=e=>{
  if(e.button!==0)return
  e.preventDefault();document.activeElement?.blur()
  stage.setPointerCapture(e.pointerId);drag={x:e.clientX,y:e.clientY,dx,dy}
 }
 stage.onpointermove=e=>{
  if(!drag)return
  const x=e.clientX-drag.x,y=e.clientY-drag.y
  if(Math.hypot(x,y)>3)drag.moved=true
  if(drag.moved){dx=drag.dx+x;dy=drag.dy+y;place()}
 }
 stage.onpointercancel=()=>{drag=null;place()}
 stage.onpointerup=e=>{
  if(!drag)return
  const click=!drag.moved;drag=null
  if(click)zoom(z>1?1:2.25,...local(e));else place()
 }
 function fetchPhoto(src,low=false){
  if(cache.has(src)){const im=cache.get(src);cache.delete(src);cache.set(src,im);im.fetchPriority=low?'low':'high';return im}
  const im=new Image();im.draggable=false;im.fetchPriority=low?'low':'high';im.decoding='async';im.src=src;cache.set(src,im)
  while(cache.size>4){const [key,old]=cache.entries().next().value;if(!old.complete&&old!==shown)old.removeAttribute('src');cache.delete(key)}
  return im
 }
 function show(next){
  if(next==='new'&&!ctx.waiting(ctx.details(current)))next='m'
  if($('rdApprove'))$('rdApprove').disabled=inspected!==ctx.details(current).version||!!ctx.live?.running
  mode=next;const stamp=++ticket,r=current
  clearTimeout(timer)
  const entries=[['a','1 입력'],['p',ctx.live?(ctx.live.paired?'2 기존 완료본':'2 이보토'):'2 직전본'],['m',ctx.live?'3 현재 시안':'3 최종본']]
  if(ctx.waiting(ctx.details(r)))entries.push(['new','새 시안'])
  views.innerHTML=entries.map(([v,s])=>'<button data-side="'+v+'" aria-pressed="'+(v===mode)+'">'+s+'</button>').join('')
  for(const el of views.children)el.onclick=()=>show(el.dataset.side)
  const src=ctx.url(r,next)
  const im=fetchPhoto(src)
  if(shown!==im)shown?.remove()
  loaded=false;shown=im;wait.hidden=false;wait.textContent='원본 해상도 불러오는 중…'
  function ready(){
   if(ticket!==stamp||!box.isConnected)return
   if(next==='new'&&$('rdApprove')){
    inspected=ctx.details(r).version
    $('rdApprove').disabled=!!ctx.live?.running
   }
   loaded=true;wait.hidden=true;stage.append(im);place()
   timer=setTimeout(()=>{
    const sibling=next==='m'?(ctx.waiting(ctx.details(r))?'new':'a'):'m'
    fetchPhoto(ctx.url(r,sibling),true)
    const following=ctx.pics[ctx.pics.findIndex(x=>x.k===r.k)+1]
    if(following)fetchPhoto(ctx.url(following,next==='new'&&!ctx.waiting(ctx.details(following))?'m':next),true)
   },160)
  }
  im.onload=ready;im.onerror=()=>{cache.delete(src);if(ticket===stamp)wait.textContent='사진을 열 수 없습니다. 다른 버전을 선택해 주세요.'}
  if(im.complete)im.naturalWidth?ready():im.onerror()
 }
 function move(by,kind){
  const items=kind==='redo'?ctx.all:ctx.pics
  const pos=items.findIndex(r=>r.k===current.k)
  if(!items.length)return
  for(let step=1;step<=items.length;step++){
   const r=items[(pos+step*by+items.length)%items.length]
   if(kind==='redo'&&(!ctx.details(r).needed||ctx.details(r).busy||r.k===current.k))continue
   if(kind==='folder'&&r.g===current.g)continue
   choose(r);return
  }
 }
 function choose(r){
  if(current?.k!==r.k)inspected=''
  current=r;ctx.select(r)
  $('rdNumber').textContent=ctx.title(r)
  const pos=ctx.pics.findIndex(x=>x.k===r.k)
  $('rdPos').textContent=pos<0?'필터 밖':(pos+1)+' / '+ctx.pics.length
  $('rdSkip').disabled=!ctx.all.some(x=>x.k!==r.k&&ctx.details(x).needed&&!ctx.details(x).busy)
  const m=ctx.details(r),pending=ctx.waiting(m),readonly=pending||m.locked||m.busy
  const text=String(m.issue||m.evidence||'검수 의견이 없습니다.').trim()
  const note=ctx.note(r)
  side.innerHTML='<div class="rdLine"><span class="rdBadge" data-warn="'+!!m.needed+'">'+h(ctx.tag(r,m))+'</span><div class="grow"></div><small>'+h(r.g)+' 폴더</small></div><h3>검수 결과</h3><p>'+h(text.slice(0,190))+(text.length>190?'…':'')+'</p>'+
   ((m.parts?.length||m.evidence&&m.evidence!==text||text.length>190)?'<details><summary>세부 기록</summary><p>'+h([m.parts?.join(' · '),text.length>190?text:'',text===m.evidence?'':m.evidence].filter(Boolean).join('\n'))+'</p></details>':'')+
   '<hr><h3>'+(pending||m.busy?'요청한 수정':'수정 제안')+'</h3>'+
   (readonly?'<p>'+h(m.note||note)+'</p>':'<textarea id="rdNote" maxlength="1000" aria-label="수정 제안"></textarea>')+
   (m.error?'<p class="rdError">'+h(m.error)+'</p>':'')+
   (m.locked?'<p>보호 중인 컷입니다.</p>':m.busy?'<p class="rdBusy">'+h(m.progress||'시안 생성 대기 중')+'</p>':pending?
   '<button class="primary" id="rdApprove">'+(ctx.live?'승인 후 작업에 반영':'승인 후 최종본 반영')+'</button><button id="rdReject">새 시안 제외</button><small>스페이스로 현재 사진과 새 시안을 비교하세요.'+(ctx.live?.running?' 진행 중인 작업은 일시정지하거나 완료한 뒤 승인할 수 있습니다.':'')+'</small>':
   '<button class="primary" id="rdApply">이 컷에 적용</button><button id="rdFlag">'+(m.needed?'재검 해제':'재검 필요로 표시')+'</button><small>제안은 편집할 수 있습니다. 적용하면 새 시안이 만들어지고, 승인 전까지 현재 사진은 유지됩니다.</small>')+
   '<div class="rdKeys">← → 사진 이동　 ↑ ↓ 폴더 이동<br>스페이스 비교　 + − 확대·축소</div>'
  if($('rdNote')){
   const area=$('rdNote');area.value=note
   area.oninput=()=>{ctx.edit(r,area.value);$('rdApply').disabled=!area.value.trim()}
  }
  for(const [id,op] of [['rdApply','start'],['rdFlag','flag'],['rdApprove','approve'],['rdReject','reject']]){
   const btn=$(id);if(!btn)continue
   btn.onclick=async()=>{
    if(freeze)return
    freeze=true;btn.disabled=true
    try{if(op==='start')await ctx.start([r]);else await ctx.action(op,r,!m.needed)}
    finally{btn.disabled=false;freeze=false}
   }
  }
  show(pending?'new':mode==='new'?'m':mode)
 }
 function shortcut(e){
  if(e.metaKey||e.ctrlKey||e.altKey||e.target.closest?.('input,select,textarea,[contenteditable]')||modal.open)return
  const keys={ArrowRight:()=>move(1),ArrowLeft:()=>move(-1),ArrowUp:()=>move(-1,'folder'),ArrowDown:()=>move(1,'folder'),
   '1':()=>show('a'),'2':()=>show('p'),'3':()=>show('m'),'+':()=>zoom(z*1.25),'=':()=>zoom(z*1.25),'-':()=>zoom(z/1.25),
   '0':()=>zoom(1),Escape:ctx.close,b:()=>$('rdPen').click(),B:()=>$('rdPen').click(),'<':()=>ctx.hop(-1),'>':()=>ctx.hop(1),
   ' ':()=>show(mode!=='m'?'m':ctx.waiting(ctx.details(current))?'new':'a')}
  if(!Object.hasOwn(keys,e.key))return
  e.preventDefault();e.stopImmediatePropagation()
  if(!(e.repeat&&e.key===' '))keys[e.key]()
 }
 document.addEventListener('keydown',shortcut,true)
 choose(ctx.pics.find(r=>r.k===key))
 return {
  update(){choose(ctx.all.find(r=>r.k===current.k)||current)},
  destroy(){clearTimeout(timer);observer.disconnect();document.removeEventListener('keydown',shortcut,true);cache.clear();box.remove()
   const el=Array.from($('rdGrid')?.children||[]).find(el=>el.dataset.key===current.k)
   if(el){all('.rdCard.chosen').forEach(v=>v.classList.remove('chosen'));el.classList.add('chosen');el.scrollIntoView({block:'nearest'})}
  }
 }
}
document.addEventListener('keydown',e=>{
 if(!reviewSession?.valid()||$('proofDesk')||!$('viewer').hidden||$('rolling')||modal.open||e.metaKey||e.altKey||e.ctrlKey||e.target.closest?.('input,select,textarea,[contenteditable]'))return
 if(e.key==='<'||e.key==='>'){e.preventDefault();reviewSession.hop(e.key==='<'?-1:1)}
},true)
