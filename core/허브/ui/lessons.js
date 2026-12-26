'use strict'
function learningDesk(){
 const count=state.cases.length,pending=state.cases.filter(x=>x.approved===false).length
 body.innerHTML='<section id="learnDesk"><div class="row"><div><h1>'+h(brandLabel())+' 학습</h1><small>사용 중 '+(count-pending)+'건　·　승인 대기 '+pending+'건　·　'+(state.usage/1024).toFixed(1)+' KB</small></div><div class="buttons"><button id="brandOptions">브랜드 설정</button><button id="add">전후 사진</button><button class="primary" id="attachLesson">'+icon('clip')+' 영상·폴더 추가</button></div></div><div class="lessonToolbar"><select id="kind" aria-label="승인 상태"><option>전체</option><option>승인 대기</option><option>승인 완료</option><option>기준</option></select><input id="search" type="search" placeholder="사례와 보정 내용 검색" aria-label="학습 검색"><span id="found"></span><div class="grow"></div><button id="transferLessons">가져오기 · 내보내기</button></div><div class="caseTable"><div class="caseHead"><span>상태</span><span>사례</span><span>자료</span><span>학습 내용</span></div><div id="grid"></div></div></section>'
 $('brandOptions').onclick=()=>go('settings')
 $('add').onclick=()=>add()
 $('attachLesson').onclick=lessonDialog
 $('transferLessons').onclick=()=>{
  pop('학습 자료 관리','<div class="lessonTransfer"><p>브랜드별 요약과 수치만 ZIP으로 옮깁니다. 가져온 사례는 확인 후 승인하세요.</p><div class="buttons"><button id="openLessonZip">ZIP 가져오기</button><button id="macZip">Mac에서 선택</button><button id="exportZip">추가 사례 내보내기</button></div><input type="file" id="zip" accept=".zip" hidden><p id="zipNote"></p></div>')
  const done=r=>{modal.close();toast('신규 '+r.added+'건 · 중복 '+r.duplicates+'건');go('library')}
  $('openLessonZip').onclick=()=>$('zip').click()
  $('macZip').onclick=async()=>done(await api('import-local'))
  $('exportZip').onclick=async()=>{$('zipNote').textContent=await api('export')}
  $('zip').onchange=async e=>{const f=e.target.files[0];if(!f)return;if(f.size>195*1024**2)return alert('큰 파일은 Mac에서 선택해 주세요.');done(await api('import',{files:[await fileData(f)]}))}
 }
 function draw(){
  const term=$('search').value.trim().normalize().toLowerCase()
  const entries=[...state.cases].reverse().filter(c=>[true,c.approved===false,c.approved,c.source==='기준'][$('kind').selectedIndex]&&[c.title,c.note,c.kind].join(' ').normalize().toLowerCase().includes(term))
  $('found').textContent=entries.length+'건'
  $('grid').innerHTML=entries.map((c,i)=>'<button class="caseLine" data-entry="'+i+'"><span class="'+(c.approved===false?'warm':c.approved?'accent':'')+'">'+(c.source==='기준'?'기준':c.approved?'승인':'대기')+'</span><b>'+h(c.title)+'</b><span>'+h(c.kind||'전후 사진')+'</span><span>'+h(c.note)+'</span><i>›</i></button>').join('')||'<p class="emptyCase">표시할 사례가 없습니다.</p>'
  all('[data-entry]').forEach(el=>el.onclick=()=>evidence(entries[+el.dataset.entry]))
 }
 if(b==='루이엔젤'&&state.cases.some(c=>c.source==='기준')){const btn=document.createElement('button');btn.textContent='드레스별 검증';btn.onclick=benchmark;$('transferLessons').before(btn)}
 $('kind').onchange=draw;$('search').oninput=draw;draw()
}
function lessonDialog(options={}){
 const brand=options.chatBrand||b,which=provider,choice=options.choice||chosenAI(which)
 const roles={before:'보정 전',evoto:'이보토',after:'보정 후',video:'작업 영상',auto:'혼합 폴더'}
 let files=[],role,token,entries=[],busy=false,stopping=false,dirty=false
 const call=(op,data={})=>api('lesson-'+op,{...data,b:brand,project:'',batch:token})
 pop((brandRows.find(x=>x.id===brand)?.name||brandLabel())+' 학습 자료 추가','<section id="lessonEditor"><p class="muted">보정 전후 폴더를 선택한 다음 같은 컷의 작업 영상을 연결하세요. 연결한 영상의 체크박스는 별도 사례로도 분석할 때 선택하세요.</p><div id="lessonPick">'+['before','after','video'].map(k=>'<button data-role="'+k+'">'+icon(k==='video'?'clip':'folder')+'<b>'+roles[k]+'</b><span>'+(k==='video'?'MOV · MP4 등':'JPG · PNG · TIFF')+'</span></button>').join('')+'</div><div class="lessonInline"><button data-role="evoto">＋ 이보토 폴더</button><button data-role="auto">＋ 혼합 폴더</button><span class="grow"></span><button id="lessonScan" disabled>파일명으로 짝 맞추기</button></div><div id="picked"></div><div id="lessonPairs"></div><div id="lessonOptions" hidden><label>집중할 부분<input id="lessonFocus" maxlength="500" placeholder="예) 어깨 끝을 유지하면서 승모선을 다듬는 방법"></label><label class="check"><input id="lessonConsent" type="checkbox">'+h(labels[which])+'에 선택한 사진 축소본과 영상당 최대 12개 장면을 보내는 데 동의합니다.</label><small>영상 음성은 보내지 않습니다. 원본은 이동하지 않으며 승인한 요약만 보정에 사용합니다.</small></div><div class="lessonFooter"><span id="lessonProgress" role="status">선택한 자료가 없습니다.</span><button id="lessonStop" hidden>다음 분석 중지</button><button id="lessonRun" class="primary" disabled>선택 항목 분석</button></div></section>')
 const editor=$('lessonEditor')
 if(options.onChat){
  editor.classList.add('chatImport')
  const button=document.createElement('button')
  button.className='primary';button.id='chatTransfer';button.hidden=true;button.textContent='대화에서 질문 이어가기'
  editor.querySelector('.lessonFooter').append(button)
  button.onclick=()=>{
   const chosen=entries.filter(x=>x.note?.trim())
   if(!chosen.length||busy)return
   const text=chosen.map(x=>x.kind+' · '+x.note).join('\n')
   if(text.length>22000||chosen.length>100)return setProgress('자료를 나누어 분석해 주세요. 한 번에 100건, 요약 22,000자까지 가능합니다.')
   modal.close()
   options.onChat({text,hashes:chosen.flatMap(x=>x.hashes||[]),count:chosen.length,focus:$('lessonFocus').value})
  }
  $('lessonFocus').value=(options.focus||'').slice(0,500)
 }
 const alive=()=>editor.isConnected&&modal.open
 const disable=v=>{
  busy=v;$('x').disabled=v
  editor.querySelectorAll('button:not(#lessonStop),input,select,textarea').forEach(el=>{el.disabled=v})
  $('lessonStop').hidden=!v
 }
 const discard=()=>{if(token)call('discard').catch(()=>{});token=null}
 const cancel=e=>{if(busy||entries.some(x=>x.note&&!x.saved)&&!confirm('등록하지 않은 분석 내용을 닫을까요?'))e.preventDefault()}
 modal.addEventListener('cancel',cancel)
 $('x').onclick=()=>{if(!busy&&(!entries.some(x=>x.note&&!x.saved)||confirm('등록하지 않은 분석 내용을 닫을까요?')))modal.close()}
 modal.addEventListener('close',()=>{discard();modal.removeEventListener('cancel',cancel);delete window.lessonFiles;if(dirty&&page==='library')go('library');if(dirty&&page==='settings'&&$('lessonsHere'))$('lessonsHere').textContent='승인 대기 확인'},{once:true})
 const setProgress=t=>{$('lessonProgress').textContent=t}
 function fileList(){
  discard();entries=[];$('lessonPairs').replaceChildren();$('lessonOptions').hidden=true;$('lessonRun').disabled=true
  $('lessonScan').disabled=!files.length
  $('picked').innerHTML=files.map((f,i)=>'<div class="lessonInline"><small>'+roles[f.role]+'</small><span class="grow" title="'+h(f.path)+'">'+h(f.path)+'</span><button data-remove="'+i+'" aria-label="첨부 제외">×</button></div>').join('')
  editor.querySelectorAll('[data-remove]').forEach(btn=>btn.onclick=()=>{if(canReset()){files.splice(+btn.dataset.remove,1);fileList()}})
  if($('chatTransfer'))$('chatTransfer').hidden=true
  setProgress(files.length?'자료 '+files.length+'개를 선택했습니다.':'선택한 자료가 없습니다.')
 }
 const canReset=()=>!busy&&(!entries.some(x=>x.note&&!x.saved)||confirm('미등록 분석을 지우고 목록을 다시 만들까요?'))
 all('[data-role]').forEach(el=>el.onclick=()=>{
  if(!canReset())return
  role=el.dataset.role
  const bridge=window.webkit?.messageHandlers?.studio
  if(!bridge)return setProgress('Mac 앱에서 자료를 선택해 주세요.')
  bridge.postMessage(role==='video'?'lesson-video':'lesson-folder')
 })
 window.lessonFiles=paths=>{
  if(!paths.length||!alive()||busy)return
  for(const path of paths)if(!files.some(f=>f.path===path))files.push({role,path})
  fileList()
 }
 function ready(){
  const n=entries.filter(x=>x.selected&&!x.note).length
  $('lessonRun').disabled=busy||!n||!$('lessonConsent').checked
  $('lessonRun').textContent=n?'선택 '+n+'건 분석':'선택 항목 분석'
 }
 $('lessonConsent').onchange=ready
 let skipped=[]
 function show(){
  const videos=entries.filter(x=>x.kind==='영상')
  const box=$('lessonPairs')
  box.innerHTML=(skipped.length?'<details><summary>제외 '+skipped.length+'건 확인</summary><p>'+skipped.map(h).join('<br>')+'</p></details>':'')+(entries.length?'<div class="lessonInline"><b>분석 목록 '+entries.length+'건</b><span class="grow"></span><button id="toggleAll">전체 선택·해제</button></div>':'')+entries.map((x,i)=>{
   const link=x.kind!=='영상'&&videos.length?'<select aria-label="연결할 영상" data-link="'+i+'"><option value="">영상 연결 안 함</option>'+videos.map(v=>'<option value="'+v.index+'" '+(v.index===x.clip?'selected':'')+'>'+h(v.names[0])+'</option>').join('')+'</select>':''
   return '<article class="lessonRow"><div class="lessonInline"><input type="checkbox" aria-label="분석 선택" data-pick="'+i+'" '+(x.selected?'checked':'')+'><b class="grow" title="'+h(x.names.join(' → '))+'">'+h(x.names.join(' → '))+'</b><small>'+h(x.kind)+'</small>'+link+'</div>'+(x.error?'<small class="warm">'+h(x.error)+'</small>':'')+(x.saved?'<span class="accent">'+h(x.saved)+'</span>':x.note?'<div class="lessonInline"><input class="grow" aria-label="사례 이름" maxlength="180" data-heading="'+i+'" value="'+h(x.title)+'"><select data-mode="'+i+'" aria-label="판단"><option>수정</option><option '+(x.mode==='유지'?'selected':'')+'>유지</option></select><button data-save="'+i+'">승인 대기에 등록</button></div><textarea aria-label="분석 요약" rows="3" maxlength="1000" data-note="'+i+'">'+h(x.note)+'</textarea>':'')+'</article>'
  }).join('')
  if($('toggleAll'))$('toggleAll').onclick=()=>{const on=entries.some(x=>!x.note&&!x.selected);entries.forEach(x=>{if(!x.note)x.selected=on});show()}
  all('[data-pick]').forEach(el=>{const x=entries[+el.dataset.pick];el.disabled=!!x.note||busy;el.onchange=()=>{x.selected=el.checked;ready()}})
  all('[data-link]').forEach(el=>{const x=entries[+el.dataset.link];el.disabled=!!x.note||busy;el.onchange=()=>{x.clip=el.value===''?null:+el.value;if(x.clip!=null)entries[x.clip].selected=false;$('lessonConsent').checked=false;show()}})
  for(const [k,field] of [['note','note'],['heading','title'],['mode','mode']])all('[data-'+k+']').forEach(el=>el.oninput=()=>{entries[+el.dataset[k]][field]=el.value})
  all('[data-save]').forEach(btn=>btn.onclick=async()=>{
   const x=entries[+btn.dataset.save]
   if(!x.note.trim()||!x.title.trim())return alert('이름과 내용을 입력하세요.')
   btn.disabled=true
   try{
    const r=await call('save',{index:x.index,title:x.title,note:x.note,mode:x.mode})
    x.saved=r.added?'승인 대기 · 목록에서 확인하세요.':'이미 등록된 사례입니다.'
    dirty=true;show()
   }finally{btn.disabled=false}
  })
  ready()
 }
 $('lessonScan').onclick=async()=>{
  if(!canReset())return
  discard();setProgress('폴더를 확인하고 있습니다…')
  disable(true);$('lessonStop').hidden=true
  try{
   const r=await call('scan',{items:files})
   token=r.batch;skipped=r.skipped
   entries=r.items.map((x,index)=>({...x,index,mode:'수정',selected:true,title:x.names[0].replace(/\.[^.]+$/,'').slice(0,180),clip:null}))
   const stem=t=>t.normalize().toLowerCase().replace(/[ ._-](before|after|원본|보정전|보정후|작업|완성본|final|evoto)$/,'')
   for(const x of entries.filter(t=>t.kind!=='영상')){
    const matches=entries.filter(t=>t.kind==='영상'&&stem(t.title)===stem(x.title))
    if(matches.length===1){x.clip=matches[0].index;matches[0].selected=false}
   }
   $('lessonOptions').hidden=!entries.length;$('lessonConsent').checked=false
   setProgress(entries.length?'전송할 자료와 연결 영상을 확인하세요.':'짝이 맞는 사진이나 영상이 없습니다.')
  }finally{disable(false);show()}
 }
 $('lessonStop').onclick=()=>{stopping=true;setProgress('진행 중인 항목까지 분석합니다.')}
 $('lessonRun').onclick=async()=>{
  if(busy||!$('lessonConsent').checked)return
  const todo=entries.filter(x=>x.selected&&!x.note)
  const focus=$('lessonFocus').value
  stopping=false;disable(true)
  try{
   for(const [i,x] of todo.entries()){
    if(stopping)break
    setProgress((i+1)+' / '+todo.length+'　'+x.title+' 분석 중…')
    try{
     const res=await call('analyze',{which,choice,focus,index:x.index,clip:x.clip,consent:true})
     x.note=res.note;x.hashes=res.hashes;x.error='';x.selected=false
    }catch(e){x.error=e.message}
   }
   setProgress('분석 완료 '+todo.filter(x=>x.note).length+'건 · 내용을 확인하고 등록하세요.')
  }finally{disable(false);show();$('lessonConsent').checked=false;ready();$('lessonPairs').scrollIntoView({block:'nearest'})
   if($('chatTransfer'))$('chatTransfer').hidden=!entries.some(x=>x.note)
  }
 }
 if(options.items?.length){
  files=options.items
  fileList()
  $('lessonScan').click()
 }
}
