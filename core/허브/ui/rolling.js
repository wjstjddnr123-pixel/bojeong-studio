// Append completed cuts without resetting the current frame, zoom, or pen.
window.addEventListener('message',e=>{
 if(e.origin!==location.origin||e.source!==parent||e.data?.name!==reviewProject)return
 const data=e.data
 if(data.rows.length<=items.length)return
 const known=new Map(items.map(x=>[x.n,x]))
 for(const t of data.rows){
  if(known.has(t.n))continue
  areas[t.n]=data.areas[t.n]
  revised[t.n]={title:t.title,note:t.note,pos:areas[t.n].boxes[0].slice(1)}
  if(data.choices[t.n]){choices[t.n]=data.choices[t.n];askRows.push(t)}
  window.livePens?.set(t.mk,t);known.set(t.n,t)
 }
 items.splice(0,items.length,...data.rows.map(t=>known.get(t.n)))
 groups.splice(0,groups.length,...new Set(items.map(t=>t.g)))
 subset=items.filter(t=>t.g===row.g)
 $('groups').replaceChildren();groups.forEach(g=>btn('groups',g,()=>show(items.find(t=>t.g===g)),g===row.g))
 $('pick').replaceChildren(...subset.map(t=>new Option(t.num,t.n,false,t===row)))
 $('count').textContent=(subset.indexOf(row)+1)+' / '+subset.length;queueList()
})

