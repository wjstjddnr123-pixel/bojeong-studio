const initialMarks={};
const finalPaths={};
function updateAddress(...args){try{history.replaceState(...args)}catch{}}
const reviewProject="1219_비너스_2";
const reviewCache='venus-transfer-1219_2-v1';
// File views keep their local cache. Connect only to this Mac's matching review server.
const useVenusPenServer=location.protocol==='http:'&&location.hostname==='127.0.0.1';
const penEndpoint='/records?project='+encodeURIComponent(reviewProject);
const browserRecords=()=>{
  try{return JSON.parse(localStorage.getItem(reviewCache))||{...initialMarks}}catch{return {...initialMarks}}
};
let startup;
async function portableMarks(url,options={}){
  if(!useVenusPenServer){
    let data=browserRecords();
    if(options.method==='POST'){
      const q=JSON.parse(options.body);
      if(q.mark)data[q.key]=q.mark;else delete data[q.key];
      localStorage.setItem(reviewCache,JSON.stringify(data));
      return {ok:true,json:async()=>({ok:true})};
    }
    return {ok:true,json:async()=>data};
  }
  const post=body=>fetch(penEndpoint,{method:'POST',headers:{'Content-Type':'application/json'},body,keepalive:body.length<50000});
  if(options.method==='POST')return post(options.body);
  if(!startup)startup=(async()=>{
    const migrated=reviewCache+'-imported';
    if(!localStorage.getItem(reviewCache)||localStorage.getItem(migrated))return;
    const resp=await fetch(penEndpoint,{cache:'no-store'});
    if(!resp.ok)throw Error();
    const remote=await resp.json(),local=browserRecords();
    for(const [key,mark] of Object.entries(local)){
      if(JSON.stringify(mark)===JSON.stringify(initialMarks[key]))continue;
      if(remote[key]&&JSON.stringify(remote[key])!==JSON.stringify(initialMarks[key]))continue;
      if(!(await post(JSON.stringify({key,mark}))).ok)throw Error();
    }
    localStorage.setItem(migrated,'1');
  })().catch(e=>{startup=null;throw e});
  await startup;
  return fetch(penEndpoint,{cache:'no-store'});
}
if(location.protocol==='file:'&&!new URLSearchParams(location.search).has('offline')){
  const base='http://127.0.0.1:18765/'+encodeURIComponent(reviewProject)+'/HTML/';
  const relative=decodeURIComponent(location.pathname).normalize('NFC').split('/HTML/').pop();
  const url=new URL(relative,base);
  url.search=location.search;
  let cancel=false;
  for(const name of ['keydown','pointerdown'])addEventListener(name,()=>{cancel=true},{once:true,capture:true});
  const probe=new Image();
  probe.onload=()=>{if(!cancel&&probe.naturalWidth===1)location.replace(url.href)};
  probe.referrerPolicy='no-referrer';probe.src=base+'자료/review-ready.jpg?'+Date.now();
  setTimeout(()=>cancel=true,2000);
}
