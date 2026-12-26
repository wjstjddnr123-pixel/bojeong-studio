// WeddingFit normalized strokes. Only JSON accepted on stdin.
import {Field, gridSize, applyOp} from './wf-warp.mjs';
import fs from 'node:fs';
const {w,h,ops,amount}=JSON.parse(fs.readFileSync(0,'utf8'));
const f=new Field(...gridSize(w,h));
// Smooth displacement along the model's contour, with fixed ends and separate regions.
function curve({knots,r,region}){
 const inside=(x,y)=>{
  let ok=false
  for(let i=0,j=region.length-1;i<region.length;j=i++){
   const [a,b]=region[j],[c,d]=region[i]
   if((b>y)!=(d>y)&&x<(c-a)*(y-b)/(d-b)+a)ok=!ok
  }
  return ok
 }
 const {gw,gh}=f
 const X=knots.map(p=>p[0]),Y=knots.map(p=>p[1])
 const slopes=knots.map((p,i)=>[2,3].map(k=>{
  if(!i||i===knots.length-1)return 0
  const a=knots[i-1],b=knots[i+1]
  const u=(p[k]-a[k])/Math.hypot(p[0]-a[0],p[1]-a[1]),v=(b[k]-p[k])/Math.hypot(p[0]-b[0],p[1]-b[1])
  return u*v<=0?0:2*u*v/(u+v)
 }))
 for(let j=Math.max(0,Math.floor((Math.min(...Y)-r)*gw));j<Math.min(gh,(Math.max(...Y)+r)*gw);j++){
  for(let i=Math.max(0,Math.floor((Math.min(...X)-r)*gw));i<Math.min(gw,(Math.max(...X)+r)*gw);i++){
   const x=(i+.5)/gw,y=(j+.5)/gw
   if(!inside(x,y*w/h))continue
   let best=r*r,vx=0,vy=0
   for(let k=1;k<knots.length;k++){
    const a=knots[k-1],b=knots[k],ax=b[0]-a[0],ay=b[1]-a[1],l=ax*ax+ay*ay
    const t=Math.max(0,Math.min(1,((x-a[0])*ax+(y-a[1])*ay)/l))
    const ds=(x-a[0]-t*ax)**2+(y-a[1]-t*ay)**2
    if(ds>=best)continue
    const mix=c=>a[c]+(b[c]-a[c])*t*t*(3-2*t)+Math.sqrt(l)*t*(1-t)*((1-t)*slopes[k-1][c-2]-t*slopes[k][c-2])
    best=ds;vx=mix(2);vy=mix(3)
   }
   const u=1-best/(r*r),weight=u*u*gw,m=j*gw+i
   if(Math.hypot(f.dx[m],f.dy[m])<Math.hypot(vx,vy)*weight){f.dx[m]=-vx*weight;f.dy[m]=-vy*weight}
  }
 }
}
for(const op of ops)op.t==='curve'?curve(op):applyOp(f,op);
if(ops.some(o=>o.t==='curve'))f.blur(2,1);
for (const [a,s] of [[f.dx,w/f.gw],[f.dy,h/f.gh]]){
  for(let i=0;i<a.length;i++)a[i]*=s*amount/100;
  process.stdout.write(Buffer.from(a.buffer));
}
