'use strict'
const $=s=>document.getElementById(s),all=s=>Array.from(document.querySelectorAll(s)),h=v=>String(v??'').replace(/[&<>"']/g,c=>'&#'+c.charCodeAt()+';'),enc=encodeURIComponent
let b=localStorage.brand||'루이엔젤',state,project,rows=[],page='gallery',timer,refresh,selected,epoch=0
const titles={studio:'보정 작업',archive:'사진 보관함',gallery:'사진 검수',new:'새 작업',queue:'작업 현황',settings:'브랜드 설정',library:'학습 사례',guide:'작업 가이드'}
function toast(msg){clearTimeout(timer);$('toast').hidden=false;$('toast').textContent=msg;timer=setTimeout(()=>$('toast').hidden=true,5000)}
window.onunhandledrejection=e=>{if($('modal').open)alert(e.reason.message);else toast(e.reason.message)}
async function api(op,q={}){
 const r=await fetch('/api',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({op,b,project,...q})})
 const data=await r.json();if(!r.ok)throw Error(data.error);return data
}
async function login(code){
 await api('login',{code});$('login').hidden=true;$('app').hidden=false;await loadBrands()
 const ongoing=await api('startup',{project:''})
 if(brandRows.some(r=>!r.hidden&&r.id===ongoing)){b=ongoing;$('brand').value=b;project=null}
 await go('studio');refreshAccounts();loadDesktop()
}
$('access').onsubmit=e=>{e.preventDefault();login(e.target.code.value.trim())}
const token=location.hash.slice(1);history.replaceState(null,'','/');window.addEventListener('DOMContentLoaded',()=>login(token).catch(e=>{if(location.protocol==='bojeong:'){document.body.textContent='작업실 연결 실패 · '+e.message}else $('login').hidden=false}))
$('brand').onchange=e=>{b=e.target.value;localStorage.brand=b;project=null;go(page)}
all('[data-go]').forEach(el=>el.onclick=()=>go(el.dataset.go==='studio'?lastMain:el.dataset.go))
const body=$('body'),modal=$('modal')
function pop(t,html){
 modal.innerHTML='<div class="row"><h2>'+h(t)+'</h2><button id="x">닫기　×</button></div>'+html
 $('x').onclick=()=>modal.close();if(!modal.open)modal.showModal()
}
const drafts=new Map()
let lastMain='studio'
function saveSetup(){
 const f=$('create')
 if(!f||f.submitted)return
 drafts.set(f.brandKey,{chatSeed:drafts.get(f.brandKey)?.chatSeed,ask:f.ask.checked,folder:f.folder.value,day:f.day.value,mode:f.mode.value,brief:f.brief.value,source:$('source').selectedIndex,base:$('inputVersion').value,plan:f.plan})
}
function chatPlan(){
 const d=current(),last=d.rows.filter(m=>m.role==='assistant').at(-1),user=d.rows.filter(m=>m.role==='user').at(-1)
 return {brand:b,ask:!!d.ask,files:d.folder?[]:d.files.slice(),folder:d.folder,text:[d.input,user?.text,last?.text].filter(Boolean).join('\n')}
}
all('[data-work]').forEach(el=>el.onclick=()=>{
 const next=el.dataset.work
 if(next===page)return
 if(next==='new'&&(hasPath(current().input)||current().folder||current().files.length))return intake(current(),true)
 if(next==='new'&&chatBrand&&b!==chatBrand){b=localStorage.brand=chatBrand;$('brand').value=b;project=null}
 if(next==='new'&&!drafts.has(b)){const plan=chatPlan();if(plan.text||plan.folder||plan.files.length)handoff=plan}
 go(next)
})
async function go(p='gallery',n){
 saveSetup()
 const initial=!state
 clearTimeout(refresh);const seq=++epoch;page=p
 if(p==='settings')await loadBrands()
 const res=await api('board',{project:''});if(seq!==epoch)return;state=res
 if(initial&&p==='studio'&&state.jobs.some(j=>j.running||j.state==='답변 대기'))page=p='queue'
 const main=p==='studio'||p==='new'
 if(main)lastMain=p
 $('brand').hidden=main||p==='settings';$('title').hidden=main;$('workTabs').hidden=!main
 all('[data-work]').forEach(el=>el.setAttribute('aria-pressed',String(el.dataset.work===p)))
 body.classList.toggle('studio-page',p==='studio');
 const names=Object.keys(state.projects).sort().reverse()
 const pending=state.jobs.filter(j=>!j.done&&!j.removing&&(j.state!=='보관'||j.rows.some(r=>r.result)))
 const liveNames=pending.map(j=>j.name)
 const first=pending.find(j=>j.running)||pending.find(j=>j.rows.some(r=>r.result))||pending[0]
 names.unshift(...liveNames)
 project=[n,p==='gallery'?first?.name:null,project,localStorage[b],...names].find(v=>names.includes(v));localStorage[b]=project
 $('title').textContent=titles[p]
 $('top').textContent=names.length+'개 촬영　·　'+Object.values(state.projects).reduce((a,z)=>a+z,0)+'컷　·　학습 기준 '+state.cases.filter(x=>x.source==='기준'||x.approved).length+'세트'
 decorateHeader()
 $('pending').textContent=state.jobs.filter(j=>!j.done).length||''
 $('worklist').hidden=!names.length
 $('projects').innerHTML=names.map(v=>'<button data-name="'+h(v)+'" class="'+(v===project&&page==='gallery'?'active':'')+'">'+v.slice(0,2)+'월 '+v.slice(2,4)+'일'+(v.endsWith('_2')?'  ·  2차':'')+'<b>'+(liveNames.includes(v)?'시안 '+pending.find(j=>j.name===v).rows.filter(r=>r.result).length:state.projects[v])+'</b></button>').join('')
 all('[data-name]').forEach(el=>el.onclick=()=>go('gallery',el.dataset.name))
 all('nav button[data-go]').forEach(el=>el.classList.toggle('active',el.dataset.go===(main?'studio':p)))
 if(p==='gallery'&&!project){body.innerHTML='<h1>사진 검수</h1><section class="panel">아직 검수할 작업이 없습니다. 보정을 시작하면 첫 시안부터 여기에 표시됩니다.<p><button id="beginReview" class="primary">새 작업</button></p></section>';$('beginReview').onclick=()=>go('new');return}
 if(p==='gallery'&&liveNames.includes(project)){liveGallery(pending.find(j=>j.name===project),seq);return}
 if(p==='gallery'){let data=await api('cuts');if(seq!==epoch)return;rows=data;gallery()}
 else ({studio,archive,library,settings,new:setup,queue,guide})[p]()
}
function grid(list,render,open){
 const g=$('grid');g.innerHTML=list.map((r,i)=>'<button class="tile" data-i="'+i+'">'+render(r)+'</button>').join('')||'<p>표시할 항목이 없습니다.</p>'
 g.querySelectorAll('button').forEach(el=>el.onclick=()=>open(list[el.dataset.i]))
}
function card(src,title,desc,tag,cl='',badge=''){
 return '<div class="pic"><img loading="lazy" src="'+h(src)+'" alt="'+h(title)+'">'+(tag?'<span class="'+cl+'">'+h(tag)+'</span>':'')+'</div><div class="row"><b>'+h(title)+'</b><small>'+h(badge)+'</small></div><small>'+h(desc)+'</small>'
}
function liveGallery(j,seq){
 rows=[]
 body.innerHTML='<div class="row"><div><div class="over">LIVE　 /　 '+h(j.name)+'</div><h1>사진 검수　<span id="liveCount" class="muted"></span></h1></div><div class="buttons"><button id="toQueue">작업 현황</button><button id="browseLive" class="primary">시안 비교　↗</button></div></div><progress id="liveProgress"></progress><div class="tools"><span id="liveStage"></span><span class="grow"></span><input id="filterLive" placeholder="컷 번호, 메모 검색"></div><p>'+(j.paired?'1 입력본　·　2 기존 완료본　·　3 새 시안':'1 원본　·　2 이보토 입력　·　3 새 시안')+'　 /　스페이스로 전환</p><div class="grid" id="grid"></div>'
 $('toQueue').onclick=()=>go('queue')
 let folderButton=false
 let selectedRows=[],previous=''
 function draw(){
   const needle=$('filterLive').value.toLowerCase().trim()
   selectedRows=j.rows.filter(r=>r.result&&[r.stem,r.result.memo,...r.result.alerts].join(' ').toLowerCase().includes(needle))
   $('browseLive').disabled=!selectedRows.length
   grid(selectedRows,r=>card('/live/'+enc(j.name)+'/비교/thumb/'+r.n+'_m.jpg?v='+enc(j.id),r.stem,r.result.memo,r.result.alerts.length?'확인 필요':'시안',r.result.alerts.length?'warm':'accent',r.sample?'대표 컷':''),r=>openLive(j,r))
   if(!j.rows.some(r=>r.result))$('grid').innerHTML='<p>'+(j.running?'첫 시안을 준비하고 있습니다.':'아직 저장된 시안이 없습니다.')+' 완료되는 컷부터 자동으로 표시됩니다.</p>'
 }
 $('filterLive').oninput=draw
 $('browseLive').onclick=()=>{if(selectedRows.length)openLive(j,selectedRows[0])}
 function paint(){
  const ready=j.rows.filter(r=>r.result)
  if(ready.length&&!folderButton){folderButton=true;folderLinks($('toQueue').parentElement,j.name,false)}
  $('liveCount').textContent=ready.length+' / '+j.rows.length+'컷'
  $('liveProgress').max=j.rows.length;$('liveProgress').value=ready.length
  $('liveStage').textContent=(j.running?'●　':'')+j.state+(j.running&&j.current?'　·　'+j.current:'')
  const badge=all('[data-name]').find(el=>el.dataset.name===j.name)?.querySelector('b')
  if(badge)badge.textContent='시안 '+ready.length
  const key=ready.length+'-'+j.running
  if(previous!==key){previous=key;draw()}
 }
 async function update(){
  try{
   const next=await api('review-job',{project:j.name})
   if(seq!==epoch)return
   if(next.done||next.removing||next.id!==j.id)return go('gallery',j.name)
   j=next;paint()
  }catch(e){if(seq===epoch)$('liveStage').textContent=e.message}
  if(seq===epoch&&j.running)refresh=setTimeout(update,2200)
 }
 paint();if(j.running)refresh=setTimeout(update,2000)
}
function gallery(){
 const done=rows.filter(z=>z.status==='done'&&z.passed).length
 body.innerHTML='<div class="row"><div><div class="over">REVIEW　 /　 '+h(project)+'</div><h1>'+h(brandLabel())+'　<span class="muted">'+rows.length+'컷</span></h1></div><div class="buttons"><small>3차 승인　'+done+' / '+rows.length+'　</small><button id="deliver">납품 ZIP</button><button id="resume" class="primary">이어서 검수　↗</button></div></div><div class="tools">'+['전체','미완료','검수 중','완료','펜 · 메모','3차 미승인'].map((s,i)=>'<button class="'+(i?'':'active')+'" data-filter="'+i+'">'+s+'</button>').join('')+'<span class="grow"></span><select id="folder"><option value="">모든 폴더</option>'+[...new Set(rows.map(z=>z.g))].map(g=>'<option value="'+h(g)+'">'+h(g)+' 폴더</option>').join('')+'</select><input id="find" placeholder="컷 번호, 메모 검색"></div><div class="grid" id="grid"></div>'
 folderLinks($('deliver').parentElement,project,true)
 $('deliver').onclick=async()=>{if(confirm('모든 컷의 3차 승인과 JPG를 확인하고 같은 날짜의 납품 ZIP을 갱신할까요?'))toast(await api('delivery'))};let filter=0,results=[]
 function draw(){
 results=rows.filter(r=>(!$('folder').value||r.g===$('folder').value)&&[true,!r.status,r.status==='open',r.status==='done',r.ink||r.memo,!r.passed||r.status!=='done'][filter]&&[r.num,r.title,r.note,r.memo,r.product].join(' ').toLowerCase().includes($('find').value.toLowerCase()))
 grid(results,r=>card('/'+enc(project)+'/HTML/자료/'+(r.k[0]==='B'?'비교/14W1983BK/6/img%20'+r.num+'.jpg':'thumb/'+r.k+'.jpg')+'?v='+r.v,r.num,r.memo||r.title||r.note,[(r.status==='done'?(r.passed?'3차 승인':'완료'):r.status?'검수 중':''),r.ink?'펜':''].filter(Boolean).join(' · '),r.status==='done'?'accent':'warm',r.g+' 폴더'),view)
 }
 all('[data-filter]').forEach(el=>el.onclick=()=>{filter=+el.dataset.filter;all('[data-filter]').forEach(i=>i.classList.toggle('active',el===i));draw()})
 $('find').oninput=draw;$('folder').onchange=draw;$('resume').onclick=()=>{if(results.length)view(results.find(x=>x.status==='open')||results.find(x=>!x.status)||results[0])};draw()
}
const frame=$('frame')
function view(r){
 selected=r;$('viewer').hidden=false;frame.src='/'+enc(project)+'/HTML/'+r.url;frame.onload=()=>frame.focus()
 $('current').textContent=project+'　·　'+r.num
}
setInterval(()=>{
 if($('viewer').hidden)return
 let u=new URL(frame.contentWindow.location.href),n=u.searchParams.get('cut');$('ps').disabled=$('grade').disabled=$('learn').disabled=$('undo').disabled=$('context').disabled=!n
 const r=rows.find(r=>r.n===n&&u.pathname.includes('14W1983BK')===r.k.startsWith('B'))
 if(r){selected=r;$('current').textContent=project+'　·　'+r.num}
},350)
$('back').onclick=()=>{closeTerms();$('viewer').hidden=true;frame.src='about:blank';go('gallery',project)}
const media=(id,i,full=false)=>'/media?brand='+enc(b)+'&id='+enc(id)+'&ix='+i+(full?'&full=1':'')
function evidence(c){
 pop(c.title,'<p>'+h(c.note)+'</p>'+(c.indices.length?'':'<p class="muted">수치와 판단 기록만 저장된 사례입니다.</p>')+'<div class="compare">'+c.indices.map(i=>'<div>'+c.stages[i]+'<a target="_blank" rel="noopener" href="'+media(c.id,i,true)+'"><img src="'+media(c.id,i,true)+'"></a></div>').join('')+'</div>'+(c.source==='추가'?'<button id="approve" class="primary">'+(c.approved?'승인 취소':'이 브랜드에 승인')+'</button>　'+(c.conflict?'동일한 원본에 다른 사례가 있습니다.':''):''))
 if($('approve'))$('approve').onclick=async()=>{await api('approve',{id:c.id,value:!c.approved});modal.close();await go('library')}
}
const fileData=f=>new Promise((yes,no)=>{let r=new FileReader();r.onload=()=>yes(r.result.split(',')[1]);r.onerror=no;r.readAsDataURL(f)})
async function add(r){
 const refs=r?await api('matches',{k:r.k}):[]
 pop(brandLabel()+' · '+(r?h(r.num):'새 사례'),'<form id="pair">'+(r?'<p>이 컷의 1번과 3번을 비교 사례로 등록합니다. 작업에 참조한 기준이 있으면 아래에 표시합니다.</p>'+refs.map(z=>'<p>'+h(z.note)+'</p>').join(''):'<label>사례 이름<input name="heading" required maxlength="180"></label><label>보정 전 JPG<input required type="file" accept="image/jpeg" name="before"></label><label>보정 후 JPG<input required type="file" accept="image/jpeg" name="after"></label>')+'<label>판단<select name="mode"><option>수정</option><option>유지</option></select></label><label>부위와 판단 이유<textarea required maxlength="1000" name="note" placeholder="예를 들어 앉은 자세에서 골반은 키우지 않고 옷과 살의 경계만 연결합니다."></textarea></label><button type="button" id="analyzePair">선택한 AI로 전후 비교</button> <button class="primary">승인 대기에 등록</button></form>')
 $('analyzePair').onclick=async e=>{
 const f=$('pair'),btn=e.currentTarget
 if(!r&&(!f.before.files.length||!f.after.files.length))return alert('전후 JPG를 선택해 주세요.')
 if(!confirm(labels[provider]+'에 전후 사진 축소본 두 장을 전송해 비교할까요? 결과는 등록 전에 수정할 수 있습니다.'))return
 btn.disabled=true;btn.textContent='전후 비교 중…'
 try{
 const files=r?[]:await encodeFiles([f.before.files[0],f.after.files[0]].map(file=>({file,name:file.name})))
 const note=await api('analyze-pair',{which:provider,choice:chosenAI(provider),consent:true,k:r?.k,files,mode:f.mode.value})
 f.note.value=[f.note.value,note].filter(Boolean).join('\n').slice(0,1000)
 }finally{btn.disabled=false;btn.textContent='선택한 AI로 전후 비교'}
 }
 $('pair').onsubmit=async e=>{e.preventDefault();const f=e.target,q={mode:f.mode.value,note:f.note.value},result=r?await api('case',{k:r.k,...q}):await api('pair',{...q,title:f.heading.value,files:await Promise.all([f.before,f.after].map(i=>fileData(i.files[0])))})
 modal.close();toast(result?'학습 사례에 등록했습니다. 승인 후 추천에 반영됩니다.':'동일한 사례가 있습니다.');if(!r)go('library')}
}
$('undo').onclick=async()=>{if(!confirm(selected.num+'번의 직전 PSD와 JPG를 복원하시겠습니까? 현재 결과가 직전본으로 이동합니다.'))return;await api('restore',{k:selected.k,v:selected.v});$('back').click();toast('복원했습니다.')}
$('learn').onclick=()=>add(selected)
function library(){
 body.innerHTML='<div class="row"><h1>'+h(brandLabel())+' 학습 사례</h1><div class="buttons"><button id="import">ZIP 병합</button><button id="merge-local">Mac ZIP 병합</button><input type="file" id="zip" accept=".zip" hidden><button id="export">추가 사례 내보내기</button><button id="add" class="primary">＋ 전후 사진</button></div></div><p>'+state.cases.length+'건　·　'+(state.usage/1024).toFixed(1)+' KB　·　사진 없이 수치와 판단 기록만 보관합니다. 승인된 사례와 기준만 추천에 사용합니다.</p><div class="tools"><select id="kind"><option>전체</option><option>승인 대기</option><option>승인 완료</option><option>기준</option></select><input id="search" placeholder="검색"></div><div id="grid" class="entries"></div>'
 function draw(){const entries=[...state.cases].reverse().filter(c=>[true,c.approved===false,c.approved,c.source==='기준'][$('kind').selectedIndex]&&(c.title+c.note).includes($('search').value))
 $('grid').innerHTML=entries.map((c,i)=>'<button data-entry="'+i+'"><span class="'+(c.approved===false?'warm':'accent')+'">'+(c.source==='기준'?'기준':c.approved?'승인':'대기')+'</span><b>'+h(c.title)+'</b><span>'+h(c.note)+'</span><i>›</i></button>').join('')||'<p>해당하는 사례가 없습니다.</p>'
 all('[data-entry]').forEach(el=>el.onclick=()=>evidence(entries[+el.dataset.entry]))}
 if(b==='루이엔젤'&&state.cases.some(c=>c.source==='기준')){const btn=document.createElement('button');btn.textContent='드레스별 검증 결과';btn.onclick=benchmark;$('kind').after(btn)}
 $('search').oninput=draw;$('kind').onchange=draw;draw()
 $('add').onclick=()=>add();$('export').onclick=async()=>toast(await api('export'));$('import').onclick=()=>$('zip').click()
 $('merge-local').onclick=async()=>{const r=await api('import-local');toast('신규 '+r.added+'건 · 중복 '+r.duplicates+'건');go('library')}
 $('zip').onchange=async e=>{const f=e.target.files[0];if(f.size>195*1024**2)return toast('큰 파일은 Mac ZIP 병합을 사용하세요.');const r=await api('import',{files:[await fileData(f)]});toast('신규 '+r.added+'건 · 중복 '+r.duplicates+'건');go('library')}
}

const check=(k,v,t)=>'<label class="check"><input type="checkbox" name="'+k+'" '+(v?'checked':'')+'>'+t+'</label>'
function settings(){
 const a=state.settings
 body.innerHTML='<h1>'+h(brandLabel())+' 설정</h1><p>새 작업의 기본값입니다. 이미 시작한 촬영에는 해당 촬영을 만들 때 저장한 설정이 적용됩니다.</p><form id="config" class="panel"><div class="cols"><div><h2>이보토 연결</h2><label>프리셋 이름<input name="preset" value="'+h(a.preset)+'" placeholder="이보토에서 등록한 이름"></label><p>이 Mac의 이보토에서 해당 프리셋으로 자동 입출력을 한 번 설정하세요. 입력·출력 폴더를 각각 연결하고 이름을 유지한 정방향 RGB JPG로 내보냅니다.</p><code>'+h(a.hot)+'</code><br><button type="button" id="hot">작업 폴더 열기</button></div><div><h2>기본 동작</h2>'+check('raw',a.raw,'촬영본부터 시작')+check('auto',a.auto,'완전 자동 진행')+check('arm',a.arm,'팔 윤곽 보정 허용')+(check('trap',a.trap,'어깨 끝을 고정하고 승모근 곡선 시안 만들기')+check('waist',a.waist,'가림 없는 허리 윤곽 보정 허용'))+check('detail',a.detail,'국소 잡티와 접힘 명암 조절 허용')+'<label>브랜드 지침<textarea name="guide" rows="4" maxlength="1600">'+h(a.guide)+'</textarea></label><small>지침은 선택한 AI의 분석과 대화 지시문에 포함됩니다.</small></div></div><hr><button class="primary">'+h(brandLabel())+' 설정 저장</button></form><div class="panel"><h2>설치된 프로그램</h2><div class="buttons">'+Object.entries(state.tools).map(([k,v])=>'<span class="'+(v?'accent':'warm')+'">'+k+' '+(v?'✓':'미확인')+'</span>').join('　')+'</div><p>설치 경로 확인 결과입니다. 로그인과 사용 권한은 각 프로그램에서 확인합니다.</p></div>'
 body.querySelector('h1').outerHTML='<div class="row"><h1>브랜드 설정</h1><button id="editBrands">＋ 추가 및 관리</button></div><div class="brandGrid">'+brandRows.map(r=>{
 const a=r.profile||{}
 return '<button class="brandCard '+(r.id===b?'chosen':'')+'" data-profile="'+h(r.id)+'" '+(r.hidden?'disabled':'')+'><b>'+h(r.name)+'</b><small>'+(r.hidden?'숨김':'학습 '+r.count+'건 · '+(a.auto?'전체 자동':'대표 승인'))+'</small><span>'+h(a.preset||'이보토 미설정')+'</span><small>'+h(a.guide)+'</small></button>'
 }).join('')+'</div><h2>'+h(brandLabel())+' 세부 설정</h2>'
 $('editBrands').onclick=brandPanel
 all('[data-profile]').forEach(el=>el.onclick=()=>pickBrand(el.dataset.profile,'settings'))
 $('hot').onclick=()=>api('hot');$('config').onsubmit=async e=>{e.preventDefault();const f=e.target;await api('config',{settings:{preset:f.preset.value,guide:f.guide.value,arm:f.arm.checked,trap:!!f.trap?.checked,waist:!!f.waist?.checked,auto:f.auto.checked,raw:f.raw.checked,detail:f.detail.checked}});toast(brandLabel()+' 설정을 저장했습니다.');go('settings')}
}
const openedLogs=new Set(),asked=new Set(),answersDraft=new Map()
function folderLinks(bar,name,done){
 for(const [kind,label] of done?[['jpg','JPG 폴더'],['psd','PSD 폴더']]:[['draft','시안 JPG'],['draft-psd','시안 PSD']]){
  const el=document.createElement('button');el.textContent=label+' ↗';el.onclick=()=>api('reveal',{project:name,kind});bar.append(el)
 }
}
function answerPanel(j){
 const saved=answersDraft.get(j.id)||j.questions.map(()=>'')
 answersDraft.set(j.id,saved)
 pop('상세 질문　·　'+j.name,'<p>대표 사진 순서　'+h(j.questionSamples.join(' · '))+'</p><form id="answerForm">'+j.questions.map((q,i)=>'<label>'+(i+1)+'. '+h(q)+'<textarea required maxlength="600" placeholder="답변 또는 브랜드 기준대로">'+h(saved[i])+'</textarea></label>').join('')+'<div class="buttons"><button type="button" id="brandDefaults">빈 답변은 브랜드 기준 적용</button><button class="primary">답변 반영 후 보정 시작</button></div></form>')
 const fields=all('#answerForm textarea')
 fields.forEach((el,i)=>el.oninput=()=>saved[i]=el.value)
 $('brandDefaults').onclick=()=>fields.forEach((el,i)=>{if(!el.value.trim())saved[i]=el.value='브랜드 기준을 따르고 불확실한 부분은 원본을 유지해 주세요.'})
 $('answerForm').onsubmit=async e=>{
  e.preventDefault()
  await api('next',{b:j.brand,project:j.name,action:'answers',id:j.id,answers:fields.map(el=>el.value.trim())})
  answersDraft.delete(j.id);modal.close();go('queue')
 }
}
function queue(){
 body.innerHTML='<h1>작업 현황</h1><p>각 폴더의 첫 컷을 대표로 선택합니다. 완료된 촬영은 왼쪽 프로젝트에 표시됩니다.</p>'
 if(!state.jobs.length)body.innerHTML+='<div class="panel">진행 중인 작업이 없습니다.</div>'
 for(const j of state.jobs){
 const ready=j.rows.filter(r=>r.result),flag=ready.filter(r=>r.result.alerts.length)
 const act=j.state==='보관'?'resume':j.running?'pause':j.state==='대표 승인'?'sample':j.state==='최종 승인'?'publish':'start'
 const box=document.createElement('section');box.className='panel'
 box.innerHTML='<div class="row"><h2>'+h(j.name.slice(0,4)+' '+brandLabel())+'　·　'+h(j.done?'완료 · 검수 폴더 저장됨':(j.resumed?'이어서 처리 중 · ':'')+j.state)+'</h2><b>'+ready.length+' / '+j.rows.length+'컷</b></div><progress max="'+j.rows.length+'" value="'+ready.length+'"></progress><p>'+h(j.paired?'1 입력본 · 2 기존 완료본 · 3 새 시안':j.raw?j.settings.preset:'이보토 JPG')+'　/　'+(j.ai?(h(labels[j.settings.which||'codex'])+' · '+h(j.settings.choice?.model||'기본 모델')+' · '+h(j.settings.choice?.effort||'기본 노력')):'실행 시 AI 연결 필요')+'　/　'+(j.mode==='전체'?'완전 자동':'단계별 승인')+'　/　확인 메모 '+flag.length+'건　'+h(j.current)+'</p><div class="warm">'+h(j.error)+'</div><div class="buttons"><button class="primary">'+({resume:'목록에 복귀',pause:'현재 컷 후 중단',sample:'대표 승인 후 나머지 실행',publish:'승인 후 최종 폴더 저장',start:j.state==='준비'?'실행':'다시 실행'})[act]+'</button><button>전체 파일 목록</button></div><div class="tools"></div>'
 box.querySelector('button').onclick=async()=>{const legacy=!j.ai&&['sample','start'].includes(act)
 if(legacy&&!confirm(labels[provider]+'에 남은 컷의 입력·결과와 학습 요약을 전송해 분석과 보정을 진행할까요?'))return
 await api('next',{project:j.name,action:act,ai:legacy,which:provider,choice:chosenAI(provider)});go('queue')}
 box.querySelectorAll('button')[1].onclick=()=>pop(j.name,j.rows.map(r=>'<p>'+h(r.src)+(r.sample?'　· 대표':'')+'</p>').join(''))
 if(!j.done&&!j.running&&j.state!=='보관'){const hold=document.createElement('button');hold.textContent='진행 보류';hold.onclick=async()=>{await api('next',{project:j.name,action:'hold'});go('queue')};box.querySelector('.buttons').append(hold)}
 const bar=box.querySelector('.buttons'),start=bar.firstChild
 if(j.done){
   start.textContent='완료본 검수'
   start.onclick=()=>go('gallery',j.name)
 }else if(ready.length){
   const browse=document.createElement('button');browse.className='liveReview'
   browse.textContent='실시간 검수  ·  '+ready.length+'컷';browse.onclick=()=>openLive(j,ready[0]);bar.append(browse)
 }
 if(j.done||ready.length)folderLinks(bar,j.name,j.done)
 if(j.state==='답변 대기'&&!j.running){
  start.textContent='상세 질문 답변　'+j.questions.length+'건'
  start.onclick=()=>answerPanel(j)
  if(!modal.open&&!asked.has(j.id)){asked.add(j.id);answerPanel(j)}
 }
 const remove=document.createElement('button');remove.className='trash';remove.textContent=j.removing?'삭제 대기 중':'작업 삭제';bar.append(remove)
 remove.onclick=async()=>{
   if(!confirm(j.name+' 작업과 생성된 시안·PSD·검수 기록을 작업실 휴지통으로 옮길까요? 원본과 학습 자료는 보존됩니다.'+(j.running?' 실행 중인 단계가 끝나면 중단됩니다.':'')))return
   const result=await api('trash',{project:j.name,id:j.id})
   toast(result.waiting?'현재 단계 종료 후 휴지통으로 이동합니다.':'작업실 휴지통으로 이동했습니다.');go('queue')
 }
 if(j.removing)bar.querySelectorAll('button').forEach(el=>el.disabled=true)
 if(!j.done)ready.forEach(r=>{
   const el=document.createElement('button');el.textContent=r.stem+(r.result.alerts.length?' ●':'')
   el.title=[r.result.memo,...r.result.alerts].join(' · ');el.onclick=()=>openLive(j,r);box.lastChild.append(el)
 })
 if(ready.length){
   const log=document.createElement('details');log.className='reviewLog';log.open=openedLogs.has(j.name)
   log.innerHTML='<summary>컷별 검수 내역　'+ready.length+'건</summary>'+ready.slice().reverse().map(r=>'<p><b>'+h(r.stem)+'</b>　'+h(r.result.memo)+'<br><span class="warm">'+h(r.result.alerts.join(' · '))+'</span></p>').join('')
   log.ontoggle=()=>{if(log.isConnected)log.open?openedLogs.add(j.name):openedLogs.delete(j.name)};box.append(log)
 }
 body.append(box)
 }
 if(state.jobs.some(j=>j.running||j.removing))refresh=setTimeout(()=>go('queue'),2500)
}
function guide(){
 body.innerHTML='<h1>작업 가이드</h1>'+[['01　브랜드와 입력','이보토를 사용하는 Mac에서 자동 입출력 폴더와 프리셋을 연결합니다. 프리셋 이름은 기록용입니다. 컷별 이보토 조절은 내보내기 전에 직접 확인합니다.'],['02　대표 승인','촬영 폴더를 의상과 자세별로 나누면 대표 컷 검토가 쉬워집니다. AI 동의는 작업마다 별도로 받습니다. 불확실한 보정은 생략하고 메모를 남깁니다.'],['03　검수','1 입력 · 2 직전 · 3 최종 · 스페이스로 비교 · B 펜 · ⌘Z 취소 · 방향키로 컷과 폴더 이동. 4번 리퀴파이는 적용을 눌러야 저장본에 반영됩니다. 기존 JPG 전달본에는 직전 PSD가 없어 3번에서 시작합니다.'],['04　학습','검수에서 학습에 추가한 뒤 승인합니다. 선택한 모델이 사진을 직접 보고 브랜드별 학습 요약과 승인 메모에서 참고할 사례를 고릅니다. 실패 사례도 유지로 등록하세요.'],['05　세 번의 확인','팔·승모근·의상 외곽과 배경 직선 → 100%에서 피부결·번짐·접힘 → 전체 구도와 원본, PSD와 JPG의 일치 순으로 확인하세요. 컴퓨터 검사는 사람의 미감 판단을 대신할 수 없습니다.']].map(a=>'<div class="panel"><h2>'+a[0]+'</h2><p>'+a[1]+'</p></div>').join('')
}
let terms={},active
$('talk').onclick=()=>{$('chat').hidden=false;active?.fit.fit()}
$('closechat').onclick=()=>$('chat').hidden=true
function stop(t){if(!t)return;t.done=true;clearInterval(t.poll);t.term.dispose();t.el.remove();t.send('stop');delete terms[t.which];if(t===active)active=null}
function closeTerms(){Object.values(terms).forEach(stop);$('chat').hidden=true}
$('stop').onclick=()=>stop(active)
all('[data-cli]').forEach(button=>button.onclick=async()=>{
 const which=button.dataset.cli
 if(!terms[which]){
 if(!confirm(project+'에서 '+which+' 실행을 허용하시겠습니까? 이 Mac의 계정 권한으로 실행되며 입력과 첨부는 해당 서비스로 전송될 수 있습니다.'))return
 if(!Object.keys(terms).length)$('term').replaceChildren()
 const el=document.createElement('div'),term=new Terminal({fontSize:13,theme:{background:'#101213'}}),fit=new FitAddon.FitAddon()
 $('term').append(el);term.loadAddon(fit);term.open(el)
 const t=terms[which]={el,term,fit,which};let pending=Promise.resolve()
 const n=project,brand=b
 t.send=(task,q={})=>pending=pending.catch(()=>{}).then(async()=>{
 if(t.done&&task!=='stop')return
 const r=await api('cli',{project:n,b:brand,task,which,...q})
 if(r.out&&!t.done)term.write(Uint8Array.from(atob(r.out),s=>s.charCodeAt(0)))
 if(r.closed){clearInterval(t.poll);term.writeln('연결이 종료되었습니다. 종료 후 다시 여세요.')}
 return r})
 fit.fit()
 try{await t.send('start',{choice:chosenAI(which),consent:true,rows:term.rows,cols:term.cols})}catch(e){delete terms[which];term.dispose();el.remove();throw e}
 term.onData(input=>t.send('input',{input}));term.onResize(size=>t.send('size',size))
 t.poll=setInterval(()=>{if(t===active&&!t.busy){t.busy=true;t.send('read').catch(e=>{toast(e.message);clearInterval(t.poll)}).finally(()=>t.busy=false)}},140)
 }
 active=terms[which];Object.values(terms).forEach(t=>t.el.hidden=t!==active);active.fit.fit();active.term.focus()
})
$('context').onclick=async()=>{const t=active;if(!t)return toast('대화 탭을 먼저 여세요.');const text=await t.send('context',{k:selected.k});t.term.paste(text);t.term.focus()}
window.onresize=()=>active?.fit.fit()


function stageRef(r){
 const card=r.refs.map(ref=>state.cases.find(c=>c.id===ref.id)).find(c=>c)
 return card?.linked?'<div>'+(card.id===r.exact?'같은 컷의 완성본':'유사 사례')+'<img src="'+media(card.id,card.stages.length-1,true)+'"></div>':''
}
async function benchmark(){
 const a=await api('benchmark')
 pop('루이엔젤 · 드레스별 검증','<p>드레스 6벌을 한 벌씩 제외해 '+a.count+'컷을 대조했습니다. 부위별 이동량 예측의 평균 절대 오차입니다. 작을수록 기준에 가깝습니다. 이 수치는 실제 출력물의 품질 점수가 아닙니다.</p><table><tr><th>부위</th><th>측정 수</th><th>현재 유지</th><th>이동 예측</th></tr>'+Object.entries(a.scores).map(([k,v])=>'<tr><td>'+k+'</td><td>'+v.n+'</td><td>'+v.baseline.toFixed(2)+' px</td><td class="'+(v.estimate<v.baseline?'accent':'warm')+'">'+v.estimate.toFixed(2)+' px</td></tr>').join('')+'</table><p>한 장소와 한 모델의 기준입니다. '+a.samples+'개 부위 기록 중 자세가 유사하고 이동 비율을 계산할 수 있는 표본을 평가했습니다. 다른 드레스로만 판단한 경우 '+a.novel.any+'컷에 국소 변형 후보가 나왔습니다. 나머지 컷도 전체 검수를 거쳐야 합니다.</p>')
}
$('grade').onclick=async()=>{
 const r=selected
 const q=await api('grade',{k:r.k})
 const addr='/version?project='+enc(project)+'&k='+r.k+'&side='
 const refs=q.refs.map(ref=>({...ref,...state.cases.find(i=>i.id===ref.id)})).filter(x=>x.stages)
 const subject=!['루이엔젤','비너스'].includes(b)?'브랜드 지침과 원본, 의상과 배경 확인':b==='루이엔젤'?'양팔·승모근과 어깨 끝을 보고 벽·베일·장식을 마지막에 확인':'팔·겨드랑이와 의상·골반 선을 보고 오브젝트 왜곡 확인'
 const qa=q.qa
 const prompt=[subject,!['루이엔젤','비너스'].includes(b)?'윤곽과 피부결, 번짐, 의상 디테일을 확인':b==='루이엔젤'?'같은 자세와 드레스의 곡선, 후면, 피부결과 번짐 확인':'배꼽과 복부 명암, 눌린 자국, 자수와 실밥 확인','원본·직전·최종을 전체 및 100%로 대조하고 납품 승인']
 function panel(k){
 const ref=refs.find(x=>x.id===k)||refs[0]
 const v=ref?.linked?media(ref.id,ref.stages.length-1,true):''
 pop(brandLabel()+' · '+r.num+'　기준 대조', '<div class="row"><small>사진을 누르면 원본 크기로 열립니다.</small><select id="refno">'+refs.map(a=>'<option value="'+h(a.id)+'" '+(ref===a?'selected':'')+'>'+h(a.title)+'</option>').join('')+'</select></div><div class="compare grade">'+[['1 입력',addr+'a'],['3 현재 수정본',addr+'m'],[q.exact&&q.exact===ref?.id?'동일 촬영 완성본':'참고 완성본',v]].filter(a=>a[1]).map(([name,url])=>'<div>'+name+'<a target="_blank" rel="noopener" href="'+url+'"><img src="'+url+'"></a></div>').join('')+'</div><div class="cols"><div><h3>'+h(ref?.title||'비교 기준')+'</h3><p>'+h(ref?.description||'')+'</p><p class="warm">'+h(q.alerts.join(' · '))+'</p>'+(qa?'<p>첫 시안　'+h(qa.parts.join(' · ')||'윤곽 유지')+'　/　PSD와 JPG 축소 대조 평균차 '+h(qa.error)+'</p>':'')+(ref?.linked&&ref.id===q.exact&&q.gapAvailable?'<button id="measure">같은 촬영본의 남은 차이 측정</button><p id="measures"></p>':'')+'</div><div><h3>현재 사진 검수</h3>'+prompt.map((text,i)=>check('pass'+i,q.stages[i],(i+1)+'차　'+text)).join('')+'<textarea id="reason" maxlength="800" rows="2" placeholder="남은 부위 또는 유지 사유">'+h(q.memo)+'</textarea><div class="row"><small>리퀴파이를 다시 적용하면 재검수합니다.</small><button class="primary" id="record">검수 저장</button></div></div></div>')
 function read(){q.stages=[0,1,2].map(i=>modal.querySelector('[name=pass'+i+']').checked);q.memo=$('reason').value}
 $('refno').onchange=e=>{read();panel(e.target.value)}
 if($('measure'))$('measure').onclick=async e=>{
 e.target.disabled=true;$('measures').textContent='구도와 윤곽을 맞추고 있습니다.'
 const a=await api('gap',{k:q.k,v:q.v})
 $('measures').textContent=a.reason||('윤곽 위치 오차 추정값 상위 10% 경계　'+Object.entries(a.normal).map(([n,d])=>n+' '+d+'px').join(' · ')+'　/　평균 명암차 '+a.tone)
 }
 $('record').onclick=async()=>{
 read();if(q.stages[2]&&!q.stages.every(Boolean))return alert('1차와 2차를 확인한 후 납품을 승인하세요.')
 const status=await api('grade-save',{k:q.k,v:q.v,stages:q.stages,memo:q.memo,rev:q.rev})
 modal.close();r.passed=status.state==='done';r.status=status.state;toast(r.passed?'현재 버전의 3차 승인을 저장했습니다.':'검수 진행 상태를 저장했습니다.')
 if(frame.contentWindow.location.search.includes('cut='))frame.contentWindow.location.reload()
 }
 }
 panel(q.exact)
}

$('ps').onclick=async()=>{
 const r=selected
 pop('포토샵 상세 작업 · '+r.num,'<p>이 Mac의 포토샵에서 별도 작업용 PSD를 엽니다. 보정 폴더 안에서 수정하고 폴더를 접은 뒤 저장하고 닫으세요. 검사를 통과하면 직전본을 보관하고 JPG와 검수 화면을 함께 갱신합니다.</p><button id="prep">작업용 PSD 열기</button><code id="copy"></code><label>수정 내용<textarea id="psnote" maxlength="300" placeholder="예를 들어 베일 결 유지, 왼쪽 승모근 연결"></textarea></label><button id="commit" class="primary">검사 후 수정 반영</button>')
 $('prep').onclick=async()=>{$('copy').textContent='준비 중…';const x=await api('ps-stage',{k:r.k});$('copy').textContent=x.path}
 $('commit').onclick=async e=>{
 if(!$('psnote').value.trim())return alert('수정 내용을 입력하세요.')
 if(!confirm(r.num+'번 작업용 PSD를 현재 결과로 반영할까요?'))return
 e.target.disabled=true
 try{await api('ps-finish',{k:r.k,note:$('psnote').value});modal.close();frame.contentWindow.location.reload();toast('상세 보정을 반영했습니다. 다시 검수하세요.')}
 finally{e.target.disabled=false}
 }
}

const glyphs={studio:'M5 3h14q3 0 3 3v10q0 3-3 3H9l-6 3V6q0-3 2-3Z M7 9h10M7 13h6',archive:'M2 6h8l2 2h10v12H2z M2 10h20',
 gallery:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
 queue:'M4 6h16 M4 12h11 M4 18h8 M16 18l2 2 4-5',
 library:'M2 7l10-5 10 5-10 5z M2 12l10 5 10-5 M2 17l10 5 10-5',
 settings:'M3 6h5m4 0h9M3 12h11m4 0h3M3 18h5m4 0h9 M8 4h4v4H8z M14 10h4v4h-4z M8 16h4v4H8z',
 guide:'M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14',
 folder:'M2 6q0-2 2-2h5l3 3h8q2 0 2 2v9q0 2-2 2H4q-2 0-2-2z M2 10h20',
 new:'M12 4v16M4 12h16', arrow:'M3 12h17m-6-6 6 6-6 6',
 photo:'M3 4h18v16H3z M3 16l6-6 5 5 3-3 4 4 M16 8h.1',
 check:'M5 12l4 4L19 6',pen:'M4 20l4-1L21 6l-3-3L5 16z M14 7l3 3',
 wave:'M2 18C13 18 10 6 22 6M2 15v6m20-18v6'}
function icon(k){return '<svg aria-hidden="true" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round"><path d="'+glyphs[k]+'"/></svg>'}
const iris='<svg width="36" height="36" viewBox="0 0 100 100">'+Array.from({length:6},(_,i)=>'<path transform="rotate('+i*60+' 50 50)" d="M51 4A46 46 0 0 1 88 24L50 25 34 52Z" fill="currentColor"/>').join('')+'</svg>'
document.querySelector('aside strong').innerHTML=iris+'<span>보정스튜디오</span>'
all('aside [data-go]').forEach(btn=>{let k=btn.dataset.go;btn.innerHTML=icon(k)+titles[k]+(k==='queue'?'<b id="pending"></b>':'')})
$('projects').before(Object.assign(document.createElement('div'),{id:'noProject',textContent:'등록된 촬영이 없습니다.'}))
function setup(){
 const a=state.settings,d=new Date()
 const art='<svg class="art" width="190" height="130" viewBox="0 0 220 144" fill="none"><g stroke="#745548" stroke-width="1.6"><rect transform="rotate(-14 95 71)" x="43" y="25" width="102" height="83" rx="9" fill="#2e2726"/><rect x="60" y="22" width="105" height="86" rx="9" fill="#3a302e"/></g><g transform="rotate(9 125 82)" stroke="#ffac86" stroke-width="2"><rect x="72" y="34" width="106" height="86" rx="9" fill="#272629"/><path d="M73 103l33-33 32 32m-12-12 19-19 32 30"/><circle cx="135" cy="57" r="7" fill="#ffac86"/></g><g stroke="#efa988" stroke-width="1.6" stroke-linecap="round"><path d="M194 23v14m-7-7h14M23 89v10m-5-5h10"/></g></svg>'
 body.innerHTML='<form id="create"><section class="intake"><div class="row"><h1>새 작업</h1><div class="switch"><select id="source" aria-label="시작 단계" hidden><option>JPG</option><option>RAW</option></select><button type="button" data-start="1">촬영본</button><button type="button" data-start="0">이보토 완료본</button></div></div><div id="drop">'+art+'<h2 id="folderName">사진 폴더를 선택하세요</h2><span class="muted" id="types"></span><button type="button" id="pick">'+icon('folder')+'폴더 선택</button><button type="button" class="flat" id="specify">경로 직접 입력</button><input id="pathText" hidden name="folder" placeholder="/Users/…"></div><h3>작업 순서</h3><div id="flow"></div></section><section class="inspector"><h2>작업 설정</h2><label>촬영일<input type="date" required name="day" value="'+[d.getFullYear(),String(d.getMonth()+1).padStart(2,'0'),String(d.getDate()).padStart(2,'0')].join('-')+'"></label><div id="hotconfirm"><b>이보토　'+h(a.preset||'브랜드 설정 필요')+'</b>'+check('confirm',false,'입출력 설정과 크레딧 사용 확인')+'</div><h3>진행 방식</h3><label class="choice"><input type="radio" value="review" name="mode" checked><span>대표 컷 승인 후 진행<small>각 폴더의 첫 컷을 먼저 확인합니다.</small></span></label><label class="choice"><input type="radio" value="auto" name="mode"><span>전체 자동 진행<small>불확실한 부위는 메모로 남깁니다.</small></span></label><label>추가 지침<textarea name="brief" maxlength="1400" rows="3" placeholder="이번 촬영에서 특별히 신경 쓸 부분"></textarea></label>'+check('ai',false,'선택한 AI에 이 작업의 사진 전송 승인 (필수)')+check('ask',false,'상세 질문 · 보정 전 대표 사진으로 확인')+'<div id="batchOptions"></div>'+'<small>입력·시안의 축소 사진, 지침과 브랜드 학습 요약을 전송합니다. 컷마다 분석·검수로 2회, 재작업 시 최대 7회 모델을 호출합니다. 같은 컷의 기준본을 연결하면 기준본과 확대 영역도 함께 비교합니다.</small><button class="primary" id="continue">승인하고 보정 시작'+icon('arrow')+'</button></section></form>'
 const f=$('create');f.brandKey=b;batchPanel(f)
 f.querySelector('h1').outerHTML='<select id="detailBrand" aria-label="작업 브랜드"></select>'
 $('detailBrand').replaceChildren(...brandRows.filter(r=>!r.hidden).map(r=>new Option(r.name,r.id,false,r.id===b)))
 $('detailBrand').onchange=e=>pickBrand(e.target.value,'new')
 $('drop').insertAdjacentHTML('afterend','<div id="existing" class="panel" hidden><strong>기존 보정 완료 폴더입니다</strong><label>시작 기준<select id="inputVersion"><option value="original">1번 입력에서 새로 보정</option><option value="final">기존 완료본에 추가 보정</option></select></label><small id="pairNote"></small></div>')
 const checkVersion=()=>{$('pairNote').textContent=$('inputVersion').value==='original'?'1번 입력과 기존 완료본을 짝지어 두 사진의 축소본을 선택한 AI와 비교합니다. 기존 완료본은 2번에서 확인합니다.':'이미 보정된 사진을 다시 처리합니다. 중복 보정에 유의하세요.';f.ai.checked=false}
 $('inputVersion').onchange=checkVersion
 function choose(i){
 $('source').selectedIndex=i;$('hotconfirm').hidden=!i
 $('types').textContent=(i?'RAW · TIFF · JPG':'JPG · JPEG')+'　/　하위 폴더 포함'
 all('[data-start]').forEach(el=>el.classList.toggle('chosen',+el.dataset.start===i))
 $('flow').innerHTML=[['photo','이보토'],['wave','포토샵'],['pen','상세 보정'],['check','3차 검수']].slice(i?0:1).map(([k,t])=>'<span>'+icon(k)+t+'</span>').join('<i>›</i>')
 }
 choose(+a.raw);f.mode.value=a.auto?'auto':'review'
 all('[data-start]').forEach(el=>el.onclick=()=>choose(+el.dataset.start))
 $('specify').onclick=()=>{f.folder.hidden=false;f.folder.focus();$('specify').hidden=true}
 f.folder.oninput=()=>{$('existing').hidden=!f.folder.value.normalize('NFC').split('/').includes('보정최종본');if(!$('existing').hidden){choose(0);checkVersion()};$('folderName').textContent=f.folder.value.split('/').filter(Boolean).pop()||'사진 폴더를 선택하세요'}
 $('pick').onclick=async()=>{const r=await api('pick');if(r){f.folder.value=r;f.folder.oninput();f.folder.hidden=false;$('specify').hidden=true}}
 const draft=drafts.get(b),transfer=handoff?.brand===b?handoff:null
 const plan=f.plan=transfer||draft?.plan;handoff=null;f.ask.checked=!!(transfer?.ask??draft?.ask??current().ask)
 if(draft){f.day.value=draft.day;f.mode.value=draft.mode;choose(draft.source)}
 if(plan){f.brief.insertAdjacentHTML('afterend','<small>대화에서 가져온 지침을 확인하세요. 아래에서 모델과 사진 전송 범위를 확인하세요.</small>');f.brief.value=plan.text.slice(0,1400);if(plan.files.length){choose(0);f.folder.value='첨부 사진 '+plan.files.length+'장';f.folder.oninput();$('types').textContent=plan.files.map(v=>v.name).join(' · ');$('specify').hidden=$('pick').hidden=true;all('[data-start]').forEach(el=>el.disabled=true)}else if(plan.folder){f.folder.value=plan.folder;f.folder.oninput();f.folder.hidden=false;$('specify').hidden=true}}
 if(draft&&!transfer){
  f.brief.value=draft.brief
  if(!plan?.files.length){f.folder.value=draft.folder;f.folder.oninput();f.folder.hidden=!draft.folder;$('specify').hidden=!!draft.folder;$('inputVersion').value=draft.base;checkVersion()}
 }
 if(plan?.files.length){
  const change=document.createElement('button');change.type='button';change.textContent='첨부 대신 폴더 선택'
  change.onclick=()=>{saveSetup();const d=drafts.get(b);d.plan=null;d.folder='';setup();$('pick').click()}
  $('drop').append(change)
 }
 f.onsubmit=async e=>{e.preventDefault();if(!f.ai.checked)return toast('AI 사진 전송을 승인해 주세요.');if(!f.folder.value)return toast('입력 폴더를 선택하세요.');await startRetouch({brand:b,files:plan?.files||[],day:f.day.value,folder:f.folder.value,base:$('existing').hidden?'':$('inputVersion').value,which:provider,choice:chosenAI(provider),raw:!!$('source').selectedIndex,auto:f.mode.value==='auto',ask:f.ask.checked,confirm:f.confirm.checked,brief:f.brief.value},f)}

}


async function archive(){
 const seq=epoch
 body.innerHTML='<div class="row"><h1>사진 보관함</h1><button id="sync">다시 읽기</button></div><p>원본과 추출 폴더에서 직접 불러옵니다. 기존 프로젝트는 원본에 HTML/자료, 추출에 보정최종본을 선택하세요. 동일한 파일명이 여러 곳에 있으면 하위 폴더 경로까지 일치하는 경우에만 비교합니다.</p><div class="cols">'+['original','export'].map((k,i)=>'<section class="panel"><h2>'+(i?'완성본 추출 폴더':'원본 폴더')+'</h2><p>'+h(state.paths[k]||'연결된 폴더 없음')+'</p><button data-pick="'+k+'">폴더 선택</button> '+(state.paths[k]?'<button data-clear="'+k+'">연결 해제</button>':'')+'</section>').join('')+'</div><div class="tools"><span id="sum">불러오는 중…</span><span class="grow"></span><input id="query" placeholder="파일명 검색"></div><div class="grid" id="grid"></div>'
 $('sync').onclick=()=>go('archive')
 all('[data-pick],[data-clear]').forEach(el=>el.onclick=async()=>{
 const path=el.dataset.pick?await api('pick'):''
 if(seq!==epoch||(!path&&el.dataset.pick))return
 await api('link',{path,role:el.dataset.pick||el.dataset.clear});go('archive')
 })
 const photos=await api('folders')
 if(seq!==epoch)return
 const url=(r,i)=>'/external?brand='+enc(b)+'&id='+r.key+'&ix='+i
 $('sum').textContent=photos.length+'건　·　비교 가능 '+photos.filter(r=>r.export&&r.original).length+'건'
 const draw=()=>grid(photos.filter(r=>r.name.toLowerCase().includes($('query').value.toLowerCase())),r=>card(url(r,+r.export),r.name,r.group||'',r.original&&r.export?'비교':r.original?'원본':'완성본'),r=>{
 pop(r.name,'<div class="compare">'+['원본','추출 완성본'].map((t,i)=>(i?r.export:r.original)?'<div>'+t+'<a target="_blank" href="'+url(r,i)+'&full=1"><img src="'+url(r,i)+'&full=1"></a></div>':'').join('')+'</div>')
 })
 $('query').oninput=draw;draw()
}

