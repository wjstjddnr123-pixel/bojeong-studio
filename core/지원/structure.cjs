// Read PSD layer records. Change only an open section divider to a closed divider.
const fs=require("fs"),path=require('path'),assert=require('assert'),crypto=require('crypto');
const hash=b=>crypto.createHash('sha256').update(b).digest('hex');
function inspect(file,fold=false){
 const d=fs.readFileSync(file);assert.equal(d.toString("ascii",0,4),"8BPS");assert.equal(d.readUInt16BE(4),1);
 let off=26;
 const u16=()=>{off+=2;return d.readUInt16BE(off-2)},u32=()=>{off+=4;return d.readUInt32BE(off-4)},skip=()=>{let n=u32();off+=n};
 skip();skip();let size=u32(),end=off+size,len=u32(),cnt=Math.abs(d.readInt16BE(off));off+=2;
 const layers=[];
 for(let i=0;i<cnt;i++){
  off+=16;let ch=u16();off+=6*ch;assert.equal(d.toString('ascii',off,off+4),'8BIM');off+=8;
  let op=d[off],flags=d[off+2];off+=4;
  let extra=u32(),stop=off+extra;skip();skip();
  let n=d[off],name=d.toString("latin1",off+1,off+1+n);off+=Math.ceil((1+n)/4)*4;
  let kind=0,pos=null;
  while(off+12<=stop){
   let key=d.toString('ascii',off+4,off+8);off+=8;let sz=u32();
   if(key=='luni'){let chars=d.readUInt32BE(off);name=Buffer.from(d.subarray(off+4,off+4+chars*2)).swap16().toString('utf16le').replace(/\0/g,'')}
   if(key=='lsct'||key=='lsdk'){kind=d.readUInt32BE(off);pos=off}
   off+=sz+(sz%2)
  }
  off=stop;layers.push({name,kind,pos,op,flags})
 }
 if(fold){
  let top=layers.at(-1);
  assert.equal(top.name,'보정');assert.equal(layers[1].kind,3);assert.equal(layers[0].name,'원본');
  assert(layers.slice(2,-1).every(k=>!k.kind));
  if(top.kind===1){
   assert(file.startsWith("grouped/")||file.startsWith("PSD/"));
   let fd=fs.openSync(file,'r+');try{fs.writeSync(fd,Buffer.from([0,0,0,2]),0,4,top.pos);fs.fsyncSync(fd)}finally{fs.closeSync(fd)}
   d.writeUInt32BE(2,top.pos);top.kind=2;
  }
  assert.equal(top.kind,2);assert(layers.find(l=>l.name.includes('35%')&&l.op===89))
 }
 return {layers:layers.map(({name,kind,op,flags})=>[name,kind,op,flags&2]),size:[d.readUInt32BE(18),d.readUInt32BE(14)],composite:hash(d.subarray(end))}
}
module.exports=inspect;
if(require.main===module){
 let rec=[];
 for(const g of process.argv.slice(2)){
  let old=Number(g)<12,dir=(old?'grouped/':'PSD/')+g;
  for(const name of fs.readdirSync(dir).filter(v=>v.endsWith('.psd')).sort()){
   const file=dir+'/'+name,n=Number(name.slice(4,8));
   let before=old?inspect('../PSD/'+g+'/'+name):null;
   let now=inspect(file,true);
   if(old){
    assert.deepEqual(before.layers,[now.layers[0],...now.layers.slice(2,-1)]);
    if(before.composite!==now.composite)console.log('check composite',n)
   }
   rec.push({n,...now,same:old&&before.composite===now.composite})
  }
  console.log('group',g,rec.length)
 }
 fs.writeFileSync('layers-'+process.argv[2]+'.json',JSON.stringify(rec))
}
