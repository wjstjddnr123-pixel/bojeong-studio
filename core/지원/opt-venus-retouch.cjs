'use strict'
// Lossless PSD v1, RGB/8 only. Recode raw and PackBits RGB layer planes. Preserve
// transparency, masks, image resources, global blocks and merged preview.
const fs=require('node:fs'), path=require('node:path'), z=require('node:zlib')
const {createHash}=require('node:crypto')
const assert=require('node:assert/strict')
const sha=b=>createHash('sha256').update(b).digest('hex')
function parse(b) {
  assert.equal(b.toString('ascii',0,4),'8BPS')
  assert.equal(b.readUInt16BE(4),1,'PSD v1 only')
  assert.equal(b.readUInt16BE(22),8,'8-bit only')
  assert.equal(b.readUInt16BE(24),3,'RGB only')
  let p=26
  for(let i=0;i<2;i++) p+=4+b.readUInt32BE(p)
  const outer=p, end=p+4+b.readUInt32BE(p)
  assert(end<=b.length-2)
  if(end===p+4||b.readUInt32BE(p+4)===0)return {channels:[]}
  const inner=p+4, fin=inner+4+b.readUInt32BE(inner)
  assert(fin<=end)
  p+=8
  const count=Math.abs(b.readInt16BE(p)),channels=[]
  p+=2
  for(let i=0;i<count;i++){
    const h=b.readInt32BE(p+8)-b.readInt32BE(p)
    const w=b.readInt32BE(p+12)-b.readInt32BE(p+4)
    const n=b.readUInt16BE(p+16)
    p+=18
    for(let j=0;j<n;j++){
      channels.push({i,id:b.readInt16BE(p),len:b.readUInt32BE(p+2),pos:p+2,h,w})
      p+=6
    }
    assert.equal(b.toString('ascii',p,p+4),'8BIM')
    p+=12
    p+=4+b.readUInt32BE(p)
    assert(p<=fin)
  }
  const first=p
  for(const c of channels){
    c.start=p
    assert(c.len>=2 && p+c.len<=fin)
    c.mode=b.readUInt16BE(p)
    p+=c.len
  }
  assert(fin-p<=3 && b.subarray(p,fin).every(v=>v===0),'Unexpected layer padding')
  return {outer,inner,first,fin,end,channels,count}
}
function unpack(b,c){
  const {w,h,start,len}=c
  assert(w>0&&h>0&&w*h<=512*1024*1024)
  if(c.mode===0){
    assert.equal(len,w*h+2)
    return Buffer.from(b.subarray(start+2,start+len))
  }
  let v=Buffer.allocUnsafe(w*h),from=start+2+h*2,to=0
  for(let y=0;y<h;y++){
    const last=from+b.readUInt16BE(start+2+2*y)
    while(from<last){
      const k=b[from++]
      if(k<128){b.copy(v,to,from,from+k+1);from+=k+1;to+=k+1}
      else if(k>128){v.fill(b[from++],to,to+257-k);to+=257-k}
      else if(k!==128)throw Error('Unexpected EOF')
    }
    assert.equal(from,last);assert.equal(to,(y+1)*w)
  }
  assert.equal(from,start+len)
  return v
}
function predict(v,w){
  for(let p=0;p<v.length;p+=w)for(let j=p+w-1;j>p;j--)v[j]-=v[j-1]
}
function restore(v,w){
  for(let p=0;p<v.length;p+=w)for(let j=p+1;j<p+w;j++)v[j]+=v[j-1]
  return v
}
function recode(b,method=3){
  const t=parse(b)
  if(!t.channels.length)return b
  const head=Buffer.from(b.subarray(0,t.first)),pieces=[head]
  let length=t.first
  for(const c of t.channels){
    let plane=b.subarray(c.start,c.start+c.len)
    if((c.mode===1 || (c.mode===0 && c.len===c.w*c.h+2)) && c.id>=0 && c.id<3 && c.w>0 && c.h>0 && c.len>32){
      const raw=unpack(b,c)
      if(method===3)predict(raw,c.w)
      const zip=z.deflateSync(raw,{level:3})
      if(zip.length+2<plane.length){
        plane=Buffer.concat([Buffer.from([0,method]),zip])
        head.writeUInt32BE(plane.length,c.pos)
      }
    }
    pieces.push(plane);length+=plane.length
  }
  // Keep original alignment even for documents with two-byte layer padding.
  const pad=(t.fin-length)%4
  const saved=t.fin-length-pad
  if(saved<=0)return b
  head.writeUInt32BE(b.readUInt32BE(t.outer)-saved,t.outer)
  head.writeUInt32BE(b.readUInt32BE(t.inner)-saved,t.inner)
  pieces.push(Buffer.alloc(pad),b.subarray(t.fin))
  return Buffer.concat(pieces)
}
function check(b,out){
  if(b.equals(out))return 0
  const a=parse(b), d=parse(out)
  assert.equal(d.count,a.count);assert.equal(a.channels.length,d.channels.length)
  assert.equal(a.first,d.first);assert.equal(a.end-a.fin,d.end-d.fin)
  assert(b.subarray(a.fin).equals(out.subarray(d.fin)),'Merged image or global layer information changed')
  const head=Buffer.from(out.subarray(0,d.first))
  for(const p of [a.outer,a.inner])head.writeUInt32BE(b.readUInt32BE(p),p)
  let changed=0
  for(let i=0;i<a.channels.length;i++){
    const s=a.channels[i],c=d.channels[i]
    if(b.subarray(s.start,s.start+s.len).equals(out.subarray(c.start,c.start+c.len)))continue
    assert((s.mode===0||s.mode===1)&&s.id>=0&&s.id<=2&&[2,3].includes(c.mode)&&c.len<s.len)
    const pixels=z.inflateSync(out.subarray(c.start+2,c.start+c.len),{maxOutputLength:s.w*s.h})
    if(c.mode===3)restore(pixels,s.w)
    assert(pixels.equals(unpack(b,s)),'RGB layer pixels changed')
    head.writeUInt32BE(s.len,s.pos);changed++
  }
  assert(b.subarray(0,a.first).equals(head),'Resources or layer records changed')
  return changed
}
function optimize(src,dest,method=3){
  assert([2,3].includes(method))
  assert(fs.lstatSync(src).isFile()&&!fs.existsSync(dest),'Use a new output path')
  const b=fs.readFileSync(src),out=recode(b,method)
  const changed=check(b,out)
  fs.mkdirSync(path.dirname(dest),{recursive:true})
  fs.writeFileSync(dest,out,{flag:'wx'})
  const after=sha(out)
  assert.equal(sha(fs.readFileSync(dest)),after,'Readback failed')
  return {src,dest,before:b.length,after:out.length,changed,source:sha(b),sha:after}
}
module.exports={parse,unpack,check,optimize,restore}
if(require.main===module){
  const [src,dest,mode]=process.argv.slice(2)
  if(!src||!dest)throw Error('Usage: node optimize-psd.cjs input.psd new-output.psd')
  console.log(JSON.stringify(optimize(src,dest,Number(mode||3))))
}
