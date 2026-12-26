'use strict'
let brandRows=[],handoff=null,chatBrand=''
const labels={codex:'Codex',claude:'Claude'},accounts={},pendingLogins={},dialogs=new Map()
let provider=localStorage.gyeolProvider==='claude'?'claude':'codex'
const symbols={send:'M12 20V4m-7 7 7-7 7 7',stop:'M6 6h12v12H6z',clip:'M21 11 12 20A6 6 0 0 1 3 11L12 2a4 4 0 0 1 6 6l-9 9a2 2 0 0 1-3-3l9-9',plus:'M12 5v14M5 12h14',edit:'M15 4H5Q3 4 3 6v13q0 2 2 2h13q2 0 2-2v-8 M10 11l9-9 3 3-9 9-4 1Z',spark:'M11 3Q11 12 2 12q9 0 9 9 0-9 9-9-9 0-9-9ZM19 2v6m-3-3h6',close:'M6 6l12 12M6 18 18 6',refresh:'M20 10a8 8 0 1 0-1 7M20 4v6h-6',brand:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M17.5 14v7M14 17.5h7'}
Object.assign(glyphs,symbols)
$('syncAccount').innerHTML=icon('refresh')
const brandLabel=()=>brandRows.find(r=>r.id===b)?.name||b
function pickBrand(id,p='studio'){b=localStorage.brand=id;project=null;$('brand').value=b;modal.close();go(p)}
async function loadBrands(items){
 brandRows=items||await api('brands',{project:''})
 const live=brandRows.filter(r=>!r.hidden)
 if(chatBrand&&!live.some(r=>r.id===chatBrand))chatBrand=''
 if(!live.some(r=>r.id===b)){b=live[0].id;project=null}
 $('brand').replaceChildren(...live.map(r=>new Option(r.name,r.id,false,b===r.id)))
 $('brand').title=brandLabel()
}

function brandPanel(){
 pop('브랜드 관리','<div class="brandbox"><form id="createBrand"><input name="name" placeholder="새 브랜드 이름" maxlength="30" required><button class="primary">브랜드 추가</button></form><p>설정, 대화, 학습 사례를 브랜드별로 관리합니다. 숨겨도 작업 파일은 유지됩니다.</p>'+brandRows.map((r,i)=>'<div class="brandItem"><span class="mono">'+h(r.name.slice(0,1))+'</span><div><b>'+h(r.name)+'</b><small>'+(r.hidden?'숨김':r.id===b?'사용 중':'등록됨')+'　·　학습 '+r.count+'건</small></div><button data-rename="'+i+'">이름 변경</button><button data-hide="'+i+'">'+(r.hidden?'복구':'숨기기')+'</button>'+(r.hidden?'':'<button data-config="'+i+'">설정</button>')+'</div>').join('')+'</div>')
 async function change(params){
  const updated=await api('brand-edit',{...params,project:''})
  await loadBrands(updated.items)
  if(params.action==='add'){pickBrand(updated.id,'settings');return}
  go(page);brandPanel()
 }
 $('createBrand').onsubmit=e=>{e.preventDefault();change({action:'add',name:e.target.elements.namedItem('name').value})}
 all('[data-config]').forEach(el=>el.onclick=()=>pickBrand(brandRows[el.dataset.config].id,'settings'))
 all('[data-hide]').forEach(el=>el.onclick=()=>{const r=brandRows[el.dataset.hide];change({action:'hide',id:r.id,hidden:!r.hidden})})
 all('[data-rename]').forEach(el=>el.onclick=()=>{
 const r=brandRows[el.dataset.rename],row=el.parentElement
 row.innerHTML='<input maxlength="30" value="'+h(r.name)+'"><button class="primary">저장</button><button>취소</button>'
 const input=row.firstChild;input.focus();input.select()
 row.children[1].onclick=()=>change({action:'rename',id:r.id,name:input.value})
 row.children[2].onclick=brandPanel
 input.onkeydown=e=>{if(e.key==='Enter')row.children[1].click()}
 })
}
function logo(k){
 const shape=k==='codex'?'<rect x="2" y="3" width="20" height="18" rx="6" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="m7 9 3 3-3 3m6 0h4" stroke="currentColor" stroke-width="2" fill="none" stroke-linecap="round"/>':Array.from({length:12},(_,i)=>'<path transform="rotate('+i*30+' 12 12)" d="M11.3 12 11 2 13 1 12.7 12Z" fill="currentColor"/>').join('')
 return '<svg class="providerIcon '+k+'" width="19" height="19" viewBox="0 0 24 24">'+shape+'</svg>'
}
const period=n=>n===10080?'주간':n===300?'5시간':n>=1440?n/1440+'일':n?n+'분':'현재'
const statusText={unknown:'조회 실패',offline:'로그인',method:'구독 로그인',missing:'설치 안내',connected:'연결됨',loading:'확인 중'}
const meterBar=w=>'<div class="track '+(w?'':'unknown')+'"><i style="width:'+(w?w.used:0)+'%"></i></div>'
function drawMeter(k){
 const a=accounts[k]||{state:'loading',bars:[]},on=a.state==='connected'
 const info=a.bars.length?a.bars.map(w=>'<div class="usageLine"><span>'+period(w.minutes)+'</span>'+meterBar(w)+'<b>'+w.used+'%</b></div>').join(''):'<div class="usageLine">'+meterBar()+'<small>'+(on?'수치 대기':'—')+'</small></div>'
 $(k+'Meter').innerHTML='<button class="rateButton"><span class="identity">'+logo(k)+labels[k]+'<span class="'+(on?'linked':'sign')+'">'+statusText[a.state]+'</span></span>'+info+'</button>'
 $(k+'Meter').firstChild.onclick=()=>accountPanel(k)
 if($('modelState')&&provider===k)$('modelState').textContent=on?'연결됨':statusText[a.state]
}
async function refreshOne(k,force=false){
 try{accounts[k]=await api('account',{which:k,force,project:''})}catch{accounts[k]={state:'unknown',bars:[]}}
 drawMeter(k)
 if($('accountView')?.dataset.k===k&&modal.open)accountPanel(k)
 if(accounts[k].state==='connected'&&pendingLogins[k]){clearInterval(pendingLogins[k]);delete pendingLogins[k];toast(labels[k]+' 연결 완료')}
}
function refreshAccounts(force=false){refreshOne(provider,force)}
$('syncAccount').onclick=()=>refreshAccounts(true)
function accountPanel(k){
 const a=accounts[k]||{state:'loading',bars:[]}
 const on=a.state==='connected'
 pop(labels[k]+' 연결','<div id="accountView" data-k="'+k+'"><div class="identity">'+logo(k)+labels[k]+'　'+(on?'연결됨':a.state==='offline'?'로그인 필요':statusText[a.state])+'</div>'+
 (a.bars.length?a.bars.map(w=>'<div class="usageLine"><span>'+period(w.minutes)+'</span>'+meterBar(w)+'<b>'+w.used+'% 사용</b></div><small>'+(w.reset?new Date(w.reset*1000).toLocaleString('ko-KR')+' 초기화':'초기화 시간 미제공')+'</small>').join(''):'<p>'+(on?'현재 서비스에서 사용률을 제공하지 않습니다. '+(k==='claude'?'대화 후에도 표시되지 않으면 Claude Code에서 /usage로 확인하세요.':'잠시 후 다시 확인해 주세요.'):a.state==='missing'?'이 Mac에 '+(k==='codex'?'Codex':'Claude Code')+' CLI를 설치한 후 다시 확인하세요.':'이 Mac의 터미널과 브라우저에서 공식 계정 로그인을 완료하세요. 보정스튜디오에는 비밀번호를 저장하지 않습니다.')+'</p>')+'<div class="buttons"><button id="recheck">연결 확인</button>'+(a.state==='missing'?'':'<button id="signin" class="primary">'+(on?'다시 로그인':'로그인')+'</button>')+'</div></div>')
 $('recheck').onclick=()=>refreshOne(k,true)
 if($('signin'))$('signin').onclick=async()=>{
 if(on&&!confirm('이 Mac에서 '+labels[k]+' 계정 로그인을 다시 진행하시겠습니까?'))return
 await api('sign-in',{which:k,project:''});modal.close();toast('이 Mac에서 로그인을 완료해 주세요.')
 clearInterval(pendingLogins[k]);let i=0
 pendingLogins[k]=setInterval(()=>{if(++i>30)clearInterval(pendingLogins[k]);else refreshOne(k,true)},5000)
 }
}
setInterval(()=>{if(state&&!document.hidden)refreshAccounts()},90000)
window.addEventListener('focus',()=>{if(state)refreshAccounts()})
function decorateHeader(){
 provider=(localStorage.mainProvider||localStorage['provider/'+b])==='claude'?'claude':'codex';if(!accounts[provider])refreshOne(provider)
 composerOptions()
 $('top').innerHTML='<span class="local">작업실 연결됨</span>'+(page==='studio'?'<button id="resetThread">'+icon('edit')+'새 대화</button>':'')
 desktopHeader()
 if($('resetThread'))$('resetThread').onclick=()=>{const d=current();if(d.busy)return toast('먼저 응답을 중지해 주세요.');if(d.rows.length&&!confirm('현재 대화와 첨부를 비울까요?'))return;clearFiles(d);dialogs.delete(d.key);studio()}
}
function current(){
 const key=(chatBrand||'auto')+':'+provider
 if(!dialogs.has(key))dialogs.set(key,{key,brand:chatBrand||b,which:provider,rows:[],files:[],input:'',folder:'',busy:false})
 return dialogs.get(key)
}
function clearFiles(d){for(const f of d.files)URL.revokeObjectURL(f.url);d.files=[]}
const encodeFiles=files=>Promise.all(files.map(async v=>({data:await fileData(v.file),name:v.name})))
function ribbon(){
 const layers=Array.from({length:46},(_,i)=>{
 const u=i/45,a=15*Math.sin(u*3.14)
 return '<path d="M 0 '+(80+u*15)+' C 85 '+(86-u*14)+' 103 '+(8+112*u)+' 175 '+(46+u*42)+' S 258 '+(159-u*184)+' 334 '+(53+u*55)+' S 454 '+(67+a)+' 520 72" stroke="url(#pearl)" stroke-width=".87" opacity="'+(.34+.5*Math.pow(Math.sin(u*3.14),4))+'"/>'
 }).join('')
 return '<svg class="ribbon" viewBox="0 0 520 150" fill="none" aria-hidden="true"><defs><linearGradient id="pearl"><stop stop-color="#fb8756" stop-opacity="0"/><stop offset=".26" stop-color="#f49f77"/><stop offset=".46" stop-color="#ffdec2"/><stop offset=".66" stop-color="#f09e77"/><stop offset="1" stop-color="#ee7955" stop-opacity="0"/></linearGradient></defs>'+layers+'</svg>'
}
function studio(){
 const d=current(),has=d.rows.length>0
 const hint=state.cases.filter(c=>c.source==='기준'||c.approved).length
 body.innerHTML='<div class="conversation '+(has?'started':'')+'"><div id="thread">'+(has?d.rows.map(r=>'<article class="'+r.role+'"><div>'+(r.role==='assistant'?logo(provider)+labels[provider]:'나')+'</div><section>'+h(r.text)+'</section>'+(r.names?'<small>'+h(r.names)+'</small>':'')+'</article>').join(''):'<div class="welcome">'+ribbon()+'<h1>어떤 보정을 시작할까요?</h1><p>'+(chatBrand?h(brandRows.find(x=>x.id===chatBrand)?.name)+'　·　학습 사례 '+(brandRows.find(x=>x.id===chatBrand)?.count||0)+'건':'폴더를 붙여 넣으면 브랜드와 학습 기준을 찾습니다.')+'</p></div>')+(d.busy?'<p class="thinking">답변을 준비하고 있습니다…</p>':'')+'</div><div class="dock">'+
 (d.error?'<p class="warning">'+h(d.error)+'</p>':'')+
 '<form id="composer"><div id="attachments"></div><textarea id="prompt" maxlength="6000" rows="2" placeholder="폴더 경로나 사진을 넣고 보정을 요청하세요"></textarea><div class="bar"><select aria-label="보정 브랜드" id="chatBrand"></select><input hidden multiple type="file" accept="image/jpeg,image/png,image/webp" id="files"><button type="button" id="addFile" title="사진 첨부">'+icon('clip')+'사진</button><button type="button" id="addFolder" title="보정할 원본 폴더 선택">'+icon('folder')+'작업 폴더</button><span class="grow"></span><span id="recipient"></span><button id="send" title="'+(d.busy?'응답 중지':'메시지 보내기')+'">'+icon(d.busy?'stop':'send')+'</button></div></form>'+
 '<div class="subbar"><label class="askCheck"><input type="checkbox" id="askFirst">상세 질문</label><span id="notice">전송 시 선택한 AI에 대화와 첨부 사진의 축소본을 보냅니다.</span><button id="prepare">상세 설정</button><button id="quickStart">보정 시작 '+icon('arrow')+'</button></div>'+
 (!has?'<div id="starts">'+[['spark','보정 방향 추천','사진별로 필요한 보정과 보호할 부분을 짚어 주세요.'],['wave','몸선 검토','팔과 어깨, 허리의 전체 곡선을 보고 꺾인 곳을 표시해 주세요.'],['check','최종 검수','보정 전후를 비교해 배경 왜곡과 번짐, 의상 디테일을 확인해 주세요.']].map(([k,t,q])=>'<button data-fill="'+q+'">'+icon(k)+t+'</button>').join('')+'</div>':'')+'</div></div>'
 const field=$('prompt'),form=$('composer');composerOptions()
 $('askFirst').checked=!!d.ask;$('askFirst').onchange=e=>d.ask=e.target.checked
 const selector=$('chatBrand')
 selector.add(new Option('브랜드 · Auto',''))
 for(const row of brandRows.filter(r=>!r.hidden))selector.add(new Option(row.name,row.id))
 selector.value=chatBrand
 selector.onchange=()=>{
  if(d.busy){selector.value=chatBrand;return toast('응답 중에는 브랜드를 변경할 수 없습니다.')}
  chatBrand=selector.value
  const target=current()
  if(target!==d&&(d.files.length||d.folder||d.input)){
    if(!target.input&&!target.files.length&&!target.folder){
     Object.assign(target,{ask:d.ask,input:d.input,files:d.files,folder:d.folder})
     Object.assign(d,{input:'',files:[],folder:''})
    }else toast('선택한 브랜드의 작성 중인 대화를 불러왔습니다.')
  }
  studio()
 }
 field.value=d.input
 const resize=()=>{field.style.height='auto';field.style.height=Math.min(175,field.scrollHeight)+'px';d.input=field.value}
 field.oninput=resize;resize()
 $('thread').scrollTop=$('thread').scrollHeight
 
 all('[data-fill]').forEach(el=>el.onclick=()=>{field.value=el.dataset.fill;resize();field.focus()})
 function attachments(){
 $('attachments').innerHTML=d.files.map((f,i)=>'<div class="chip"><img src="'+f.url+'"><span>'+h(f.name)+'</span><button type="button" data-remove="'+i+'">×</button></div>').join('')+(d.folder?'<div class="chip">'+icon('folder')+h(d.folder.split('/').filter(Boolean).pop())+'<button type="button" id="removeFolder">×</button></div>':'')
 all('[data-remove]').forEach(el=>el.onclick=()=>{URL.revokeObjectURL(d.files.splice(+el.dataset.remove,1)[0].url);attachments()})
 if($('removeFolder'))$('removeFolder').onclick=()=>{d.folder='';attachments()}
 $('notice').textContent=d.folder?'폴더를 지정하면 폴더 사진만 보정합니다. 전송 전 설정을 확인합니다.':'선택한 AI에 대화와 첨부 사진 축소본, 해당 브랜드의 학습 요약이 전송됩니다.'
 }
 attachments()
 function attach(list){
 for(const f of list){
 if(d.files.length>=8||d.files.reduce((n,z)=>n+z.file.size,0)+f.size>180000000){toast('한 번에 8장, 합계 180MB까지 첨부할 수 있습니다.');break}
 if(!['image/jpeg','image/png','image/webp'].includes(f.type)||f.size>45000000){toast('45MB 이내 JPG, PNG, WebP를 선택하세요.');continue}
 const name=f.name==='image.png'?'붙여넣기-'+Date.now()+'.png':f.name
 d.files.push({name,file:f,url:URL.createObjectURL(f)})
 }
 attachments()
 }
 $('files').onchange=e=>{attach(e.target.files);e.target.value=''}
 $('addFile').onclick=()=>$('files').click()
 $('addFolder').onclick=async()=>{const path=await api('pick');if(path){d.folder=path;if(current()===d&&page==='studio')attachments()}}
 field.onpaste=e=>{if(e.clipboardData.files.length){e.preventDefault();attach(e.clipboardData.files)}}
 form.ondragover=e=>{e.preventDefault();form.classList.add('drag')}
 form.ondragleave=()=>form.classList.remove('drag')
 form.ondrop=e=>{e.preventDefault();form.classList.remove('drag');attach(e.dataTransfer.files)}
 $('quickStart').onclick=()=>intake(d,false)
 $('prepare').onclick=()=>{
 if(hasPath(d.input)||d.folder||d.files.length)return intake(d,true)
 handoff=chatPlan()
 go('new')
 }
 field.onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing&&e.keyCode!==229){e.preventDefault();if(!d.busy)form.requestSubmit()}}
 form.onsubmit=async e=>{
 e.preventDefault()
 const ctx={choice:chosenAI(d.which),which:d.which,b:chatBrand||d.brand,project:'',autoBrand:!chatBrand}
 if(d.busy){d.cancelled=true;await api('cancel',ctx);return}
 if(hasPath(d.input)||d.folder||(d.files.length&&/보정해|보정\s*(시작|진행|부탁)|작업\s*(시작|진행)|수정해/.test(d.input)))return intake(d,false)
 if(accounts[d.which]?.state!=='connected'){accountPanel(d.which);return}
 const text=d.input.trim()||(d.files.length?'첨부한 사진의 보정 방향을 제안해 주세요.':'')
 if(!text){if(d.folder)$('prepare').click();else field.focus();return}
 if(!chatBrand&&d.files.length){
   const probe=await api('intake',{project:'',folder:'',brief:text,names:d.files.map(x=>x.name)})
   if(!probe.detected)return toast('사진에서 브랜드를 구분하기 어렵습니다. 대화창에서 브랜드를 선택해 주세요.')
   ctx.b=probe.detected;ctx.autoBrand=false
 }
 const history=d.rows.slice(-10).map(({role,text})=>({role,text})),files=d.files.slice()
 d.busy=true;d.error='';d.cancelled=false;d.input=''
 d.rows.push({role:'user',text,names:files.map(v=>v.name).join(' · ')});studio()
 try{
 const encoded=await encodeFiles(files)
 if(!d.cancelled){const answer=await api('message',{...ctx,files:encoded,history,text,consent:true})
 if(!d.cancelled)d.rows.push({role:'assistant',text:answer})}
 }catch(err){d.error=d.cancelled?'응답을 중지했습니다.':err.message}
 finally{
 if(d.cancelled||d.error){d.rows.pop();d.input=d.input||text}
 d.busy=false
 if(page==='studio'&&current()===d)studio()
 refreshOne(d.which,true)
 }
 }
}
for(const k in labels)drawMeter(k)

