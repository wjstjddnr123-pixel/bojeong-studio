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
 const other=box.closest('#aiOptions')?$('batchOptions'):$('aiOptions')
 if(other&&provider===k&&batchProvider===k)choiceFields(other.lastChild,k)
 }
 model.onchange=()=>{render();save()}
 level.onchange=()=>{if(!model.value&&level.value)model.value=(rows.find(m=>m.default)||rows[0]).id;save()}
 box.replaceChildren(model,level)
}
function switchAI(k){
 if(provider===k)return
 const old=current();provider=k;localStorage['provider/'+b]=k
 const d=current()
 if(!old.busy&&!old.rows.length&&!d.input&&!d.files.length&&!d.folder){
   d.input=old.input;d.files=old.files;d.folder=old.folder;old.input='';old.files=[];old.folder=''
 }
 if(page==='studio')studio()
 else composerOptions()
 if($('batchOptions')){const p=$('batchOptions').firstChild;p.value=k;p.onchange()}
}
function composerOptions(){
 const panel=$('aiOptions')
 panel.innerHTML='<div class="models">'+Object.keys(labels).map(k=>'<button type="button" data-engine="'+k+'" class="'+(k===provider?'selected':'')+'">'+logo(k)+labels[k]+'</button>').join('')+'</div><div class="options"></div>'
 choiceFields(panel.lastChild,provider)
 all('[data-engine]').forEach(el=>el.onclick=()=>switchAI(el.dataset.engine))
 if($('recipient'))$('recipient').innerHTML=logo(provider)+labels[provider]
}
function batchPanel(f){
 batchProvider=provider
 const box=$('batchOptions')
 box.innerHTML='<select aria-label="분석 서비스"><option value="codex">Codex</option><option value="claude">Claude</option></select><div class="options"></div>'
 const p=box.firstChild;p.value=provider
 p.onchange=()=>{batchProvider=p.value;if(provider!==p.value){provider=p.value;localStorage['provider/'+b]=provider;composerOptions()}choiceFields(box.lastChild,p.value)}
 p.onchange()
 f.ai.required=true
}
function loadDesktop(){
 api('system-info',{project:''}).then(x=>{computer=x;serverBadge()})
 api('models',{project:''}).then(x=>{
 modelDB=x;composerOptions()
 if($('batchOptions'))choiceFields($('batchOptions').lastChild,batchProvider)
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
 $('macName').title=computer.host+' · GitHub 배포 설정'
 $('macName').textContent=computer.host
}
function desktopHeader(){
 const top=$('top');top.querySelector('.local')?.remove()
 top.insertAdjacentHTML('afterbegin','<button id="macName" class="local">이 Mac</button><button id="psLink"><b>Ps</b> Photoshop</button>')
 top.insertAdjacentHTML('beforeend','<button id="updateApp"></button>')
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
 ++epoch;clearTimeout(refresh)
 const panel=document.createElement('section')
 panel.id='rolling'
 panel.innerHTML='<div class="buttons"><button id="backQueue">‹　작업 현황</button><b id="liveState"></b><span class="grow"></span><small>스페이스 비교　1 · 2 · 3 전환　B 펜　⌘Z 취소　↑↓ 폴더　·　리퀴파이는 저장 후 사용</small><button id="finalView" hidden>완료본 검수</button></div><iframe title="진행 중인 시안 검수"></iframe>'
 document.body.append(panel)
 const frame=panel.lastChild,status=$('liveState')
 let poll,count=0
 async function leave(done){
   if(frame.contentWindow?.saveInk&&!(await frame.contentWindow.saveInk()))return alert('펜 기록을 저장하지 못했습니다. 연결을 확인해 주세요.')
   clearTimeout(poll);panel.remove();go(done?'gallery':'queue',j.name)
 }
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
 frame.onload=()=>{frame.contentWindow.focus();update()}
 frame.src='/live/'+enc(j.name)+'/비교/index.html?cut='+enc(r.n)+'&full=1'
}

