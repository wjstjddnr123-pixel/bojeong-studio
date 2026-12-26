'use strict'
// Only the app maps actions to handlers. Model text is never evaluated or used as a path.
const optionLabels={arm:'팔',trap:'승모근',waist:'허리',detail:'상세 보정',auto:'전체 자동 진행',raw:'원본부터 시작',guide:'브랜드 지침',preset:'이보토 프리셋',ask:'상세 질문'}
const visibleBrands=()=>brandRows.filter(x=>!x.hidden)
const controlLabel=id=>visibleBrands().find(x=>x.id===id)?.name
const fieldValue=v=>typeof v==='boolean'?(v?'켜짐':'꺼짐'):v||'미지정'
function aiFor(id,k){
 let saved
 try{saved=JSON.parse(localStorage.getItem('bojeong/ai/'+id+'/'+k))}catch{}
 const m=modelDB[k]?.find(x=>x.id===saved?.model)
 return m?{model:m.id,effort:m.efforts.includes(saved.effort)?saved.effort:''}:{model:'',effort:''}
}
const isHere=d=>page==='studio'&&current()===d
function say(d,text,role='assistant',extra={}){
 const r={role,text,...extra}
 d.rows.push(r)
 return r
}
function refreshChat(d){if(isHere(d))studio()}
function chooseScope(d,text){
 const norm=s=>s.normalize().toLowerCase().replace(/[\s._-]+/g,'')
 const names=visibleBrands().filter(r=>[r.name,r.id,...(r.id==='루이엔젤'?['louieangel','louisangel']:r.id==='비너스'?['venus']:[])].some(x=>norm(text).includes(norm(x))))
 if(names.length>1)return null
 if(names.length&&((d.lesson||chatBrand)&&names[0].id!==(d.lesson?.brand||chatBrand)))return null
 return names[0]?.id||d.lesson?.brand||chatBrand||d.scope||''
}
function requestScope(d,callback){
 pop('어느 브랜드에 적용할까요?','<p>설정과 학습 내용은 브랜드별로 저장됩니다.</p><div class="buttons" id="chatScopes"></div>')
 for(const r of visibleBrands()){
  const btn=document.createElement('button');btn.textContent=r.name
  $('chatScopes').append(btn)
  btn.onclick=()=>{modal.close();d.scope=r.id;callback(r.id)}
 }
}
function pathsForLearning(d){
 const paths=[]
 if(d.folder)paths.push(d.folder)
 for(const m of d.input.split(/\r?\n/)){
  let path=m.trim().replace(/^["'<>]|["'<>]$/g,'')
  if(path.startsWith('file:///'))path=decodeURIComponent(path.slice(7))
  if(path.startsWith('/'))paths.push(path.replace(/\\ /g,' '))
 }
 return [...new Set(paths)].map(path=>({path,role:/\.(mov|mp4|avi|mkv|webm|m4v)$/i.test(path)?'video':'auto'}))
}
function openChatLessons(d){
 if(d.busy)return
 const items=pathsForLearning(d)
 const target=chooseScope(d,d.input+' '+(d.folder||''))
 if(target===null)return toast('선택된 브랜드와 요청이 다릅니다. 대상 한 곳을 선택해 주세요.')
 const focus=d.input.split(/\r?\n/).filter(x=>!hasPath(x)).join(' ').slice(0,500)
 const show=brand=>lessonDialog({chatBrand:brand,choice:aiFor(brand,d.which),focus,items,
  onChat:batch=>{
   if(!isHere(d))return
   d.scope=brand;d.folder=''
   d.lesson={...d.lesson,brand,source:[d.lesson?.source,batch.text].filter(Boolean).join('\n'),hashes:[...new Set([...(d.lesson?.hashes||[]),...batch.hashes])]}
   d.input=batch.focus||'자료 '+batch.count+'건에서 반복할 보정 기준을 찾아 질문하며 학습해 주세요.'
   sendStudio(d,true).catch(e=>{d.error=e.message;refreshChat(d)})
  }})
 target?show(target):requestScope(d,show)
}
function mountControl(d){
 $('teachFiles').onclick=()=>openChatLessons(d)
 const thread=$('thread')
 const addButton=(parent,label,fn,primary=false)=>{
  const el=document.createElement('button');el.type='button';el.textContent=label
  if(primary)el.classList.add('primary')
  el.disabled=!!d.busy
  el.onclick=async()=>{el.disabled=true;try{await fn()}catch(e){toast(e.message)}finally{el.disabled=false}}
  parent.append(el);return el
 }
 const scope=d.lesson?.brand||chatBrand||d.scope
 if(scope&&!chatBrand)$('chatBrand').options[0].textContent='Auto · '+controlLabel(scope)
 if(!d.folder)$('notice').textContent='선택 AI에 대화와 첨부 사진 축소본을 보냅니다.'
 if(d.busy){
  for(const id of ['addFile','addFolder','teachFiles','askFirst','quickStart','prepare','chatBrand','prompt'])$(id).disabled=true
  all('#attachments button').forEach(e=>e.disabled=true)
 }
 if(d.undo){
  const block=thread.querySelectorAll('article')[d.rows.indexOf(d.undo.row)]
  if(block){
   const tools=document.createElement('footer');tools.className='chatActions';block.append(tools)
   addButton(tools,'변경 되돌리기',()=>undoConfig(d))
   addButton(tools,'설정 확인',()=>openPage(d.undo.brand,'settings'))
  }
 }
 if(d.lesson){
  const s=d.lesson
  $('prompt').placeholder='질문에 답하거나 반영할 내용을 추가하세요'
  $('notice').textContent=controlLabel(s.brand)+' 학습 중 · 승인 전에는 보정에 반영되지 않습니다.'
  $('quickStart').hidden=true;$('prepare').hidden=true
  $('addFolder').hidden=true
  if(!d.rows.length)thread.querySelector('.welcome')?.remove()
  const card=document.createElement('div')
  card.className='chatLesson'
  card.innerHTML='<div><b>'+h(controlLabel(s.brand))+' 학습 초안</b><small>승인 전</small></div>'+
   '<textarea maxlength="1000" rows="3" aria-label="학습할 내용" placeholder="질문에 답하면 학습 내용이 여기에 정리됩니다."></textarea><div class="chatActions"></div>'
  thread.append(card)
  const area=card.querySelector('textarea'),tools=card.lastChild
  area.value=s.rule||'';area.disabled=d.busy
  addButton(tools,'학습 취소',()=>{if(confirm('저장하지 않은 학습 초안을 취소할까요?')){delete d.lesson;d.input='';refreshChat(d)}})
  const save=addButton(tools,'승인하고 적용',async()=>{
   if(d.input.trim()||d.files.length)return toast('먼저 작성 중인 답변이나 첨부를 보내 주세요.')
   const out=await api('chat-learn',{b:s.brand,project:'',approved:true,rule:s.rule,title:s.title||'대화에서 정한 보정 기준',hashes:s.hashes||[]})
   delete d.lesson
   say(d,out.approved?controlLabel(s.brand)+' 학습에 반영했습니다. 다음 보정부터 사용합니다.':'기존 사례와 충돌해 승인 대기로 저장했습니다. 학습 사례에서 비교해 주세요.')
   await loadBrands();refreshChat(d)
  },true)
  save.id='approveChatLesson'
  area.oninput=()=>{s.rule=area.value;save.disabled=d.busy||!s.rule.trim()}
  area.oninput()
 }
 thread.scrollTop=thread.scrollHeight
}
async function openPage(brand,p,name){
 if(brand){b=localStorage.brand=brand;$('brand').value=b;project=null}
 await go(p,name)
}
async function undoConfig(d){
 const u=d.undo
 if(!u){say(d,'이 대화에 되돌릴 설정이 없습니다.');return refreshChat(d)}
 if(u.after)await api('chat-config',{project:'',b:u.brand,before:u.after,patch:u.before})
 if(u.ask!==undefined){d.ask=u.ask;localStorage['detailAsk/'+u.brand]=String(u.ask)}
 delete d.undo
 say(d,controlLabel(u.brand)+' 설정을 변경 전으로 되돌렸습니다.')
 await loadBrands();refreshChat(d)
}
async function applyConfig(d,id,out){
 const patch={...out.patch}
 const ask=patch.ask;delete patch.ask
 const prev={...out.before,ask:!!d.ask}
 const before=Object.fromEntries(Object.keys(patch).map(k=>[k,prev[k]]))
 const after=Object.keys(patch).length?await api('chat-config',{b:id,project:'',patch,before:out.before}):null
 if(ask!==undefined){d.ask=ask;localStorage['detailAsk/'+id]=String(ask)}
 const lines=Object.keys(out.patch).map(k=>optionLabels[k]+'　'+fieldValue(prev[k])+' → '+fieldValue(out.patch[k]))
 if(!lines.length)return
 const row=say(d,controlLabel(id)+' · 설정 변경\n'+lines.join('\n')+(after?'\n다음 작업부터 적용됩니다.':''))
 d.undo={row,before,after,brand:id,ask:ask===undefined?undefined:prev.ask}
 await loadBrands()
}
function setProvider(d,id,out){
 const k=out.provider||d.which
 if(!Object.hasOwn(labels,k))throw Error('사용할 AI를 다시 지정해 주세요.')
 const a=aiFor(id,k),models=modelDB[k]||[]
 const model=out.model==='default'?'':out.model||a.model
 const effort=out.effort==='default'?'':out.effort||(!out.model||out.model===a.model?a.effort:'')
 const m=model?models.find(v=>v.id===model):models.find(v=>v.default)||models[0]
 if((model&&!m)||(effort&&!m?.efforts.includes(effort)))throw Error('사용 가능한 모델과 추론 노력을 확인해 주세요.')
 localStorage.setItem('bojeong/ai/'+id+'/'+k,JSON.stringify({model:model||(effort?m.id:''),effort}))
 const summary=labels[k]+' · '+(model||(effort?m.id:'기본 모델'))+' · '+(effortNames[effort]||effort||'기본 노력')
 say(d,'메인 AI를 변경했습니다. '+summary)
 b=localStorage.brand=id;$('brand').value=id;project=null
 switchAI(k)
 if(current()!==d)say(current(),'메인 AI를 변경했습니다. '+summary)
 refreshChat(current())
}
async function projectAction(d,id,out){
 const board=await api('board',{b:id,project:''})
 const active=board.jobs.filter(x=>!x.removing)
 const items=[...new Set([...active.map(x=>x.name),...Object.keys(board.projects)])]
 const name=items.includes(out.job)?out.job:!out.job&&items.length===1?items[0]:''
 const j=active.find(x=>x.name===name)
 if(out.intent==='status'){
  say(d,controlLabel(id)+' · 작업 현황\n'+(active.map(x=>x.name+'　'+x.state+'　'+x.rows.filter(r=>r.result).length+'/'+x.rows.length+'컷').join('\n')||'진행 중인 작업이 없습니다.'))
  return
 }
 if(!name){say(d,items.length?'작업 이름을 지정해 주세요.\n'+items.join('\n'):'등록된 작업이 없습니다.');return}
 const done=Object.hasOwn(board.projects,name)||j?.done
 if(['review','recheck','recheckAll'].includes(out.intent)){
  if(out.intent==='recheck'&&!/^\d{1,6}$/.test(out.cut)){say(d,'새 시안을 만들 사진 번호를 알려 주세요.');return}
  await openPage(id,'gallery',name)
  if(reviewSession?.name!==name||!reviewSession.valid())return
  if(out.intent==='recheckAll'){
   if($('rdBatch').disabled)toast('새 시안을 만들 재검 대상이 없습니다.')
   else $('rdBatch').click()
   return
  }
  if(out.cut&&/^\d{1,6}$/.test(out.cut)){
   const hits=(done?rows:j.rows).filter(x=>String(x.stem||x.num||'').match(/\d+/g)?.some(n=>+n===+out.cut))
   if(hits.length>1)return toast('같은 번호가 여러 폴더에 있습니다. 사진을 직접 선택해 주세요.')
   const found=hits[0]
   if((done&&found)||found?.result){
    reviewOpen(name,found.k)
    if(out.intent==='recheck'&&$('rdApply')){
     if(out.rule?.trim()){
      const area=$('rdNote')
      area.value=out.rule.trim().slice(0,1000);area.oninput()
     }
     $('rdApply').click()
    }
   }
   else toast('해당 컷의 시안이 아직 없습니다.')
  }
  return
 }
 if(['jpg','psd'].includes(out.intent)){
  const kind=done?out.intent:out.intent==='jpg'?'draft':'draft-psd'
  await api('reveal',{b:id,project:name,kind});say(d,name+' '+out.intent.toUpperCase()+' 폴더를 열었습니다.');return
 }
 if(!j||(done&&out.intent!=='trash')){say(d,'진행 중인 작업을 지정해 주세요.');return}
 if(out.intent==='trash'){
  if(!confirm(name+'의 시안과 검수 기록을 작업실 휴지통으로 이동할까요?'))return
  await api('trash',{b:id,project:name,id:j.id});say(d,name+' 삭제를 요청했습니다.');return
 }
 if(out.intent==='pause'){
  if(!j.running)throw Error('현재 실행 중인 작업이 아닙니다.')
  await api('next',{b:id,project:name,action:'pause'});say(d,name+' 중단을 요청했습니다.');return
 }
 if(j.state==='답변 대기'){await openPage(id,'queue');if(!modal.open)answerPanel(j);return}
 if(j.running||!['보관','중단','준비','오류'].includes(j.state)){await openPage(id,'queue');return}
 if(!confirm(name+' 작업을 이어서 진행할까요? 설정한 AI로 남은 컷의 자료를 전송합니다.'))return
 if(j.state==='보관'){await api('next',{b:id,project:name,action:'resume'});await openPage(id,'queue');return}
 await api('next',{b:id,project:name,action:'start',ai:true,which:d.which,choice:aiFor(id,d.which)})
 await openPage(id,'queue')
}

async function sendStudio(d,forceLearn=false){
 if(d.busy){
  d.cancelled=true
  await api('cancel',{project:'',b:d.pendingBrand||d.brand,which:d.which});return
 }
 d.error=''
 const input=d.input.trim(),files=d.files.slice()
 if(d.lesson?.rule?.trim()&&!files.length&&/^(?:학습\s*)?(?:승인(?:하고|해서)?\s*적용|승인|적용|저장)(?:해\s*줘|해\s*주세요|할게요)?[.! ]*$/u.test(input)){
  d.input='';$('prompt').value='';$('approveChatLesson')?.click();return
 }
 const text=input||(files.length?'첨부한 사진의 보정 방향을 제안해 주세요.':'')
 const wantStudy=forceLearn||!!d.lesson||/학습(해|시|하|할|해줘|해 줘|으로|용|에 추가| 자료로)|배워|기억해|학습\s*해/.test(text)
 if((d.folder||hasPath(input))&&(wantStudy||/학습해|학습시|배워|기억해/.test(text)))return openChatLessons(d)
 if((d.folder||hasPath(input))&&!wantStudy)return intake(d,false)
 if(!text){$('prompt').focus();return}
 if(accounts[d.which]?.state!=='connected'){accountPanel(d.which);return}
 let scope=chooseScope(d,text)
 if(scope===null)throw Error('브랜드가 여러 곳으로 해석됩니다. 대화창에서 한 곳을 선택해 주세요.')
 if(!scope&&files.length){
  const probe=await api('intake',{project:'',folder:'',brief:text,names:files.map(x=>x.name)})
  scope=probe.detected
 }
 if(!scope&&(files.length||wantStudy))return requestScope(d,()=>sendStudio(d,forceLearn))
 const id=scope||b
 if(!controlLabel(id))throw Error('사용할 브랜드를 다시 선택하세요.')
 const oldLesson=d.lesson,attached=files.filter(x=>!x.sent)
 const history=d.rows.filter(x=>!x.scope||x.scope===id).slice(-10).map(({role,text})=>({role,text}))
 const ctx={b:id,project:'',which:d.which,choice:aiFor(id,d.which),bound:!!scope}
 d.busy=true;d.pendingBrand=id;d.cancelled=false;d.input=''
 const entry=say(d,text,'user',{names:attached.map(x=>x.name).join(' · '),scope:id})
 refreshChat(d)
 let out
 try{
  const encoded=await encodeFiles(attached)
  if(!d.cancelled)out=await api('chat-plan',{...ctx,history,text,consent:true,ask:!!d.ask,learn:wantStudy,
    files:encoded,draft:oldLesson?[oldLesson.source,oldLesson.rule].filter(Boolean).join('\n').slice(-26000):'',exclude:oldLesson?.hashes||[]})
 }catch(e){if(!d.cancelled)d.error=e.message}
 finally{d.busy=false;refreshOne(d.which,true)}
 if(!out||d.cancelled){
  d.rows.splice(d.rows.indexOf(entry),1);d.input=input
  refreshChat(d);return
 }
 if(!isHere(d)){say(d,'화면이 바뀌어 요청을 실행하지 않았습니다. 다시 요청해 주세요.');return}
 const kind=out.intent
 if(!scope&&kind==='status'){
  const summaries=await Promise.all(visibleBrands().map(async v=>{const z=await api('board',{b:v.id,project:''});return v.name+'　'+(z.jobs.map(x=>x.name+' '+x.state+' '+x.rows.filter(r=>r.result).length+'/'+x.rows.length+'컷').join('\n')||'진행 중인 작업이 없습니다.')}))
  say(d,summaries.join('\n'));return refreshChat(d)
 }
 if(!scope&&!['reply','provider','undo','open','start','login','photoshop','update','newBrand','brands'].includes(kind)){
  d.rows.pop();d.input=input;studio()
  return requestScope(d,()=>sendStudio(d,forceLearn))
 }
 if(scope&&d.scope&&id!==d.scope){d.lastPhotoHashes=[];delete d.undo}
 if(scope)d.scope=id
 if(scope&&b!==id){
  b=localStorage.brand=id;$('brand').value=id;project=null
  state=await api('board',{b:id,project:''})
 }
 if(kind==='learn'){
  const hashes=[...new Set([...(oldLesson?.hashes||[]),...(d.lastPhotoHashes||[]),...(out.hashes||[])])]
  if(hashes.length>400)throw Error('자료가 많습니다. 나누어 등록해 주세요.')
  d.lesson={...oldLesson,brand:id,hashes,title:out.title.slice(0,180)||oldLesson?.title,rule:out.rule.trim().slice(0,1000)||oldLesson?.rule||''}
  clearFiles(d);d.lastPhotoHashes=[]
  const questions=out.questions.map((q,i)=>(i+1)+'. '+q).join('\n')
  say(d,[out.reply,questions||'초안을 확인하고 승인하거나 수정할 부분을 말씀해 주세요.'].filter(Boolean).join('\n\n'),'assistant',{scope:id})
  return refreshChat(d)
 }
 if(attached.length&&kind==='reply'){
  attached.forEach(x=>x.sent=true);d.lastPhotoHashes=out.hashes
 }
 if(kind==='reply'){say(d,out.reply||'어떤 작업을 원하시나요?','assistant',{scope:id});return refreshChat(d)}
 if(['settings','ask','start'].includes(kind)){
  if(Object.keys(out.patch).length)await applyConfig(d,id,out)
  else if(kind!=='start')say(d,out.reply||'변경할 설정이 없습니다.')
  if(kind==='start'){
   if(files.length||d.folder){d.input=input;refreshChat(d);return intake(d,false)}
   say(d,'보정할 사진이나 작업 폴더를 첨부해 주세요.')
  }
 }else if(kind==='undo')return undoConfig(d)
 else if(kind==='open'&&Object.hasOwn(titles,out.page))return openPage(id,out.page)
 else if(kind==='brands'){brandPanel()}
 else if(kind==='newBrand'){
  if(!out.brandName||!text.normalize().includes(out.brandName.normalize()))throw Error('추가할 브랜드 이름을 정확히 말씀해 주세요.')
  const saved=await api('brand-edit',{action:'add',name:out.brandName,project:''})
  await loadBrands(saved.items);say(d,out.brandName+' 브랜드를 추가했습니다.');return openPage(saved.id,'settings')
 }else if(kind==='provider')return setProvider(d,id,out)
 else if(kind==='photoshop')psPanel()
 else if(kind==='login')accountPanel(out.provider||d.which)
 else if(kind==='update')nativeCall('update')
 else if(['status','review','recheck','recheckAll','jpg','psd','pause','resume','trash'].includes(kind))await projectAction(d,id,out)
 else say(d,out.reply||'원하는 작업을 조금 더 구체적으로 말씀해 주세요.')
 refreshChat(d)
}
