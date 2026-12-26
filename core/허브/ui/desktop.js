'use strict'
let modelDB={codex:[],claude:[]},batchProvider=provider,computer=null,psState={},updating=false
const effortNames={minimal:'최소',low:'낮음',medium:'보통',high:'높음',xhigh:'매우 높음',max:'최대',ultra:'울트라',persistent:'지속'}
const aiKey=k=>'bojeong/ai/'+b+'/'+k
function chosenAI(k){
 let value
 try{value=JSON.parse(localStorage.getItem(aiKey(k)))}catch{}
 const row=modelDB[k]?.find(m=>m.id===value?.model)
 return row?{model:row.id,effort:row.efforts.includes(value.effort)?value.effort:''}:{model:'',effort:''}
}
function choiceFields(box,k){
 const rows=modelDB[k]||[],value=chosenAI(k)
 const model=document.createElement('select'),level=document.createElement('select')
 model.setAttribute('aria-label','모델');level.setAttribute('aria-label','추론 노력')
 model.title='사용할 모델';level.title='추론 노력'
 model.add(new Option('기본 모델',''))
 for(const m of rows)model.add(new Option(m.name,m.id))
 model.value=value.model
 const render=()=>{
 const current=rows.find(m=>m.id===model.value)||rows.find(m=>m.default)||rows[0]
 level.replaceChildren(new Option('기본 노력',''))
 for(const e of current?.efforts||[])level.add(new Option((effortNames[e]||e)+' · '+e,e))
 level.disabled=!current
 }
 render();level.value=value.effort
 const save=()=>{
 localStorage.setItem(aiKey(k),JSON.stringify({model:model.value,effort:level.value}))
 if($('create'))batchPanel($('create'))
 }
 model.onchange=()=>{render();save()}
 level.onchange=()=>{if(!model.value&&level.value)model.value=(rows.find(m=>m.default)||rows[0]).id;save()}
 box.replaceChildren(model,level)
}
function switchAI(k){
 if(provider===k)return
 const old=current();provider=localStorage.mainProvider=k;localStorage['provider/'+b]=k
 const d=current()
 if(!old.busy&&!old.rows.length&&!d.input&&!d.files.length&&!d.folder){
   d.input=old.input;d.files=old.files;d.folder=old.folder;old.input='';old.files=[];old.folder=''
 }
 if(page==='studio')studio()
 else composerOptions()
 if($('create'))batchPanel($('create'))
 refreshOne(k)
}
function composerOptions(){
 const panel=$('aiOptions')
 panel.innerHTML='<label for="mainAI">메인 AI</label><select id="mainAI"><option value="codex">Codex</option><option value="claude">Claude Code</option></select><div class="options"></div>'
 $('mainAI').value=provider
 $('mainAI').onchange=e=>switchAI(e.target.value)
 for(const k of Object.keys(labels))$(k+'Meter').hidden=k!==provider
 choiceFields(panel.lastChild,provider)
 if($('recipient'))$('recipient').innerHTML=logo(provider)+labels[provider]
}
function batchPanel(f){
 batchProvider=provider
 const choice=chosenAI(provider)
 $('batchOptions').textContent=[labels[provider],choice.model||'기본 모델',choice.effort||'기본 노력'].join(' · ')
 if(f.dataset.ai!==$('batchOptions').textContent)f.ai.checked=false
 f.dataset.ai=$('batchOptions').textContent
 f.ai.required=true
}
function loadDesktop(){
 api('system-info',{project:''}).then(x=>{computer=x;serverBadge()})
 api('models',{project:''}).then(x=>{
 modelDB=x;composerOptions()
 if($('create'))batchPanel($('create'))
 })
 checkPS()
}
function nativeCall(action){
 const handler=window.webkit?.messageHandlers?.studio
 if(handler)handler.postMessage(action)
 else pop('이 Mac에서 실행','<p>'+h(computer?.host)+'의 보정스튜디오 앱에서 이 기능을 이용하세요. 현재 버전은 '+h(computer?.version)+'입니다.</p>')
}
function updateState(busy){updating=busy;const button=$('updateApp');if(button){button.disabled=busy;button.innerHTML=icon('refresh')+(busy?'확인 중…':'업데이트')}}
function serverBadge(){
 if(!$('macName')||!computer)return
 $('appVersion').textContent='v'+computer.version
 $('macName').title=computer.host+' · GitHub 배포 설정'
 $('macName').textContent=computer.host
}
function desktopHeader(){
 const top=$('top');top.querySelector('.local')?.remove()
 top.insertAdjacentHTML('afterbegin','<button id="macName" class="local">이 Mac</button><button id="psLink"><b>Ps</b> Photoshop</button>')
 top.insertAdjacentHTML('beforeend','<small id="appVersion"></small><button id="updateApp"></button>')
 serverBadge();updateState(updating);showPS()
 $('updateApp').onclick=()=>nativeCall('update')
 $('macName').onclick=()=>{
 pop('작업실과 GitHub','<section class="device"><h3>'+h(computer?.host)+'</h3><code>이 Mac에서 직접 실행</code><p>이 Mac에서 Photoshop과 직접 연결합니다. 다른 Mac은 설치본을 받아 별도로 사용하세요.</p><code>'+h(computer?.root)+'</code><div class="buttons"><button id="revealRoot">작업실 열기</button><button id="githubReleases">GitHub 릴리스 열기</button></div><hr><h3>보정스튜디오 '+h(computer?.version)+'</h3><p>GitHub에서 앱과 서명을 받습니다. 이 작업실의 사진과 학습 자료는 GitHub에 전송하지 않습니다.</p><button id="setRepo">GitHub 저장소 설정</button></section>')
 $('setRepo').onclick=()=>nativeCall('repo');$('githubReleases').onclick=()=>nativeCall('releases');$('revealRoot').onclick=()=>nativeCall('show')
 }
 $('psLink').onclick=psPanel
}
async function checkPS(){
 try{const s=await api('ps-info',{project:''});psState={...s,version:s.running?psState.version:null};showPS()}catch{}
}
function showPS(){
 const btn=$('psLink')
 if(!btn)return
 btn.title=psState.version?'연결됨 · Photoshop '+psState.version:psState.running?'실행 중 · 연결 확인':'Photoshop 실행 및 연결'
 btn.classList.toggle('running',!!psState.running)
}
function psPanel(){
 const d=current(),files=page==='studio'?d.files.slice():[],ver=psState.version
 pop('Photoshop 연동','<section class="device"><h3><b>Ps</b> '+(ver?'연결됨 · '+h(ver):psState.running?'실행 중':psState.installed?'설치됨':'설치 확인 필요')+'</h3><p>'+h(computer?.host)+'에 설치된 Photoshop을 사용합니다. 최초 연결 시 Mac의 자동화 권한을 허용해 주세요.</p><div class="buttons"><button id="psConnect">실행 및 연결 확인</button><button id="psGo" class="primary">보정 작업으로 이어가기</button></div><hr><h3>첨부 사진 직접 편집</h3><p>'+(files.length?'첨부 '+files.length+'장을 작업실의 Photoshop 폴더에 레이어가 있는 PSD로 저장하고 엽니다.':'AI 대화에 정방향 RGB JPG를 첨부하세요.')+' 원본은 유지됩니다. 직접 편집한 파일은 자동으로 최종본에 반영되지 않습니다.</p><button id="psDirect" '+(files.length?'':'disabled')+'>첨부 사진을 PSD로 열기</button><p id="psMsg"></p></section>')
 const msg=$('psMsg')
 $('psConnect').onclick=async e=>{
 e.currentTarget.disabled=true;msg.textContent='Photoshop 응답 대기 중…'
 try{psState=await api('ps-connect',{project:''});showPS();if(modal.open&&msg.isConnected)psPanel()}
 catch(err){msg.textContent=err.message;if($('psConnect'))$('psConnect').disabled=false}
 }
 $('psGo').onclick=()=>{modal.close();if($('prepare'))$('prepare').click();else go('new')}
 $('psDirect').onclick=async e=>{
 const btn=e.currentTarget;btn.disabled=true;msg.textContent='작업용 PSD를 준비하고 있습니다…'
 try{const x=await api('ps-attach',{b:d.brand,project:'',files:await encodeFiles(files)});msg.textContent=x.count+'장 열기 완료 · '+x.path;toast('Photoshop으로 보냈습니다.');checkPS()}
 catch(err){msg.textContent=err.message;btn.disabled=false}
 }
}
window.addEventListener('focus',()=>{if(state)checkPS()})


function openLive(j,r){
 const originPage=page
 ++epoch;clearTimeout(refresh)
 const panel=document.createElement('section')
 panel.id='rolling'
 panel.innerHTML='<div class="buttons"><button id="backQueue">‹　작업 현황</button><b id="liveState"></b><span class="grow"></span><small>스페이스 비교　1 · 2 · 3 전환　B 펜　⌘Z 취소　↑↓ 폴더　·　리퀴파이는 저장 후 사용</small><button id="finalView" hidden>완료본 검수</button></div><iframe title="진행 중인 시안 검수"></iframe>'
 document.body.append(panel)
 const frame=panel.lastChild,status=$('liveState')
 let poll,count=0
 async function leave(done){
   if(frame.contentWindow?.saveInk&&!(await frame.contentWindow.saveInk()))return alert('펜 기록을 저장하지 못했습니다. 연결을 확인해 주세요.')
   clearTimeout(poll);panel.remove();go(done?'gallery':originPage,j.name)
 }
 if(originPage==='gallery')$('backQueue').textContent='‹　사진 검수'
 $('backQueue').onclick=()=>leave(false);$('finalView').onclick=()=>leave(true)
 async function update(){
  try{
   const q=await api('live',{project:j.name,count})
   if(!panel.isConnected)return
   if(q.rows){
     frame.contentWindow.postMessage({...q,name:j.name},location.origin)
     count=q.rows.length
   }
   status.textContent=(q.done?'저장 완료':q.state)+'　'+count+' / '+q.total+'컷'
   $('finalView').hidden=!q.done
   if(q.done)return
  }catch(e){status.textContent=e.message}
  if(panel.isConnected)poll=setTimeout(update,2000)
 }
 frame.onload=()=>{frame.contentWindow.focus();reviewTools(frame);update()}
 frame.src='/live/'+enc(j.name)+'/비교/index.html?cut='+enc(r.n)+'&full=1'
}


let launching=false
const pathPattern=/(?:file:\/\/[^\r\n"'<>]+|(?:~?\/)[^\r\n"'<>]+)/g
const hasPath=text=>/(?:^|[\s"'(<])(?:file:\/\/|~?\/[^\s])/m.test(text)
async function startRetouch(input,form){
 if(launching)return
 const {brand,files,day,which,choice,folder,brief,raw,auto,base}=input
 if(!day||!folder)throw Error('촬영일과 작업 폴더를 확인하세요.')
 if(brief.length>1400)throw Error('상세방식에서 지침을 1,400자 이내로 정리해 주세요.')
 if(raw&&!input.confirm)throw Error('이보토 사용 범위를 확인해 주세요.')
 launching=true
 try{
  const job=await api(files.length?'upload-job':'create',{b:brand,project:'',date:day.slice(5).replace('-',''),files:files.length?await encodeFiles(files):[],which,choice,folder,base,raw,auto,ask:!!input.ask,confirm:input.confirm,ai:true,brief})
  if(form)form.submitted=true
  drafts.delete(brand)
  if(modal.open)modal.close()
  b=localStorage.brand=brand;$('brand').value=b;$('brand').title=brandLabel()
  localStorage['provider/'+b]=which
  localStorage.setItem(aiKey(which),JSON.stringify(choice))
  project=null
  try{await api('next',{b:brand,project:job.name,action:'start',ai:true,which,choice})}
  finally{await go('queue')}
 }finally{launching=false}
}
async function intake(d,detail){
 if(d.busy||launching)return
 const rawText=d.input.trim()
 const match=hasPath(rawText)?rawText.match(pathPattern)?.[0]?.trim():''
 if((rawText.match(pathPattern)||[]).length>1&&match)return toast('한 번에 폴더 한 개만 지정하세요.')
 const folder=match||d.folder
 const files=folder?[]:d.files.slice()
 if(!folder&&!files.length){if(detail)return go('new');return toast('폴더 경로나 사진을 추가해 주세요.')}
 let text=match?rawText.replace(match,'').replace(/["'<>]/g,'').trim():rawText
 const seq=epoch,which=provider,choice=chosenAI(which)
 const info=await api('intake',{folder,names:files.map(x=>x.name),brief:text,project:''})
 if(seq!==epoch||current()!==d)return
 if(info.note)text=[text,info.note].filter(Boolean).join(' ')
 const rows=brandRows.filter(r=>!r.hidden)
 const picked=chatBrand||info.detected||b
 const source=info.folder||'첨부 사진 '+files.length+'장'
 const briefFor=id=>text||((chatBrand===id||d.brand===id)&&!match?chatPlan().text:'')
 const day=new Date(),iso=[day.getFullYear(),String(day.getMonth()+1).padStart(2,'0'),String(day.getDate()).padStart(2,'0')].join('-')
 let request=0,config
 const load=async id=>{
  const token=++request
  const board=await api('board',{b:id,project:''})
  if(token!==request||seq!==epoch)return
  const a=board.settings,prior=drafts.get(id)
  const date=info.date&&!info.paired?iso.slice(0,5)+info.date.slice(0,2)+'-'+info.date.slice(2):iso
  const same=prior&&prior.folder===source
  const raw=!!info.raw||!!(info.folder&&!info.paired&&a.raw&&!/이보토|evoto/i.test(source))
  config={brand:id,ask:!!d.ask,files,folder:source,day:same?prior.day:date,base:info.paired?(same?prior.base:'original'):'',raw:same?!!prior.source:raw,auto:same?prior.mode==='auto':a.auto,brief:briefFor(id)||(same?prior.brief:''),which,choice,confirm:false}
  return {a,board}
 }
 function settings(){
  if(!config)return
  const c=config
  b=localStorage.brand=c.brand;$('brand').value=b;$('brand').title=brandLabel();project=null
  localStorage['provider/'+b]=which;localStorage.setItem(aiKey(which),JSON.stringify(choice))
  const plan={brand:b,files,folder:info.folder,text:c.brief}
  drafts.set(b,{chatSeed:rawText,ask:c.ask,plan,folder:c.folder,brief:c.brief,source:+c.raw,mode:c.auto?'auto':'review',day:c.day,base:c.base||'original'})
  handoff=null;modal.close();go('new')
 }
 if(detail&&(chatBrand||info.detected)){
   if(await load(picked)){
    const prior=drafts.get(picked)
    if(prior&&prior.folder===source&&prior.chatSeed===rawText){
      b=localStorage.brand=picked;$('brand').value=b;project=null;return go('new')
    }
    settings()
   }
   return
 }
 pop('보정 작업 확인','<p class="quickPath">'+h(source)+'</p><div class="row"><label>브랜드<select id="quickBrand"></select></label><label>촬영일<input type="date" required id="quickDay"></label></div><div id="quickInfo"></div><div class="buttons"><button id="quickDetail">상세방식에서 조정</button><button id="quickRun" class="primary" disabled>사진 전송 승인 및 시작</button></div>')
 const select=$('quickBrand'),run=$('quickRun'),more=$('quickDetail'),date=$('quickDay')
 if(!chatBrand&&!info.detected)select.add(new Option(info.mixed?'브랜드가 섞여 있습니다':'브랜드를 선택하세요',''))
 rows.forEach(r=>select.add(new Option(r.name,r.id)))
 select.value=chatBrand||info.detected
 async function update(){
  run.disabled=more.disabled=true;config=null
  date.onchange=null
  if(!select.value){++request;$('quickInfo').textContent='폴더명과 파일명에서 브랜드를 하나로 정할 수 없습니다.';return}
  const result=await load(select.value)
  if(!result||!modal.open)return
  const {a,board}=result,c=config
  date.value=c.day
  const label=rows.find(r=>r.id===select.value)
  $('quickInfo').innerHTML=(info.detected&&info.detected!==c.brand?'<p class="warm">선택한 브랜드가 폴더의 브랜드와 다릅니다. 적용할 기준을 확인하세요.</p>':'')+'<div class="quickMeta">'+h([labels[which],choice.model||'기본 모델',choice.effort||'기본 노력'].join(' · '))+'<br>'+h(label.name)+' 학습 '+label.count+'건　·　'+(info.jpg+(c.raw?info.raw:0))+'컷　·　'+(c.auto?'전체 자동':'대표 컷 먼저')+(c.ask?' · 상세 질문 후 진행':'')+'<br>'+h(c.raw?'이보토 · '+(a.preset||'프리셋 설정 필요'):c.base==='original'?'1번 입력 재보정 · 완료본은 사후 비교 전용':c.base==='final'?'기존 완료본 추가 보정':'JPG에서 시작')+'</div><p>'+h(a.guide)+'</p><p class="quickBrief">'+h(c.brief||'브랜드 기준으로 컷별 조정')+'</p><small>선택한 AI에 보정 지침, 브랜드 학습 요약, 입력과 이번 시안의 축소·확대 사진을 보냅니다. Photoshop 작업과 검수까지 진행합니다.</small>'+(c.raw?'<label><input type="checkbox" id="evotoOK"> 이보토 자동 입출력과 크레딧 사용 확인</label>':'')+'<p id="quickAlert" class="warm"></p>'
  more.disabled=false
  const check=()=>{
   c.day=date.value;c.confirm=!!$('evotoOK')?.checked
   const name=c.day.slice(5).replace('-','')+'_'+c.brand
   const msg=!date.checkValidity()?'촬영일을 선택하세요.':board.jobs.some(j=>j.name===name)||Object.hasOwn(board.projects,name)?'같은 날짜 작업이 있습니다. 기존 작업은 작업 현황에서 이어가거나 새 날짜를 지정하세요.':c.raw&&!a.preset?'브랜드 설정에서 이보토 프리셋을 지정하세요.':c.brief.length>1400?'상세방식에서 지침을 1,400자 이내로 줄여 주세요.':''
   $('quickAlert').textContent=msg;run.disabled=!!msg||(c.raw&&!c.confirm)
  }
  date.onchange=check;if(c.raw)$('evotoOK').onchange=check
  check()
 }
 select.onchange=update;more.onclick=settings;run.onclick=()=>startRetouch(config)
 await update()
}

