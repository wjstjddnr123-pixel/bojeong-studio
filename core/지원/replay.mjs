// WeddingFit normalized strokes. Only JSON accepted on stdin.
import {Field, gridSize, applyOp} from './wf-warp.mjs';
import fs from 'node:fs';
const {w,h,ops,amount}=JSON.parse(fs.readFileSync(0,'utf8'));
const f=new Field(...gridSize(w,h));
for(const op of ops)applyOp(f,op);
for (const [a,s] of [[f.dx,w/f.gw],[f.dy,h/f.gh]]){
  for(let i=0;i<a.length;i++)a[i]*=s*amount/100;
  process.stdout.write(Buffer.from(a.buffer));
}
