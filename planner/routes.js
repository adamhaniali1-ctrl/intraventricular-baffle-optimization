const candidate=i=>'Candidate #'+String(i+1).padStart(3,'0')
let routes,dual=false,slot=0,ids=[0,1],useRoutes=true,stars=new Set(),onlyStars=false,part=0,station=18,playTimer,routeMesh,tool=0,routeCache=new Map(),secondReady=false
const inHeart=()=>step>=3&&useRoutes,routeId=()=>ids[slot]
function resetRoutes(bytes,mesh){
 const n=new DataView(bytes.buffer).getUint32(0,true)
 routes=JSON.parse(new TextDecoder().decode(bytes.subarray(4,4+n)))
 const metrics=r=>[r.outside,r.loss,r.volume]
 const fields=[0,1,2].map(i=>routes.rows.map(r=>metrics(r)[i]))
 const mins=fields.map(a=>Math.min(...a)),span=fields.map((a,i)=>Math.max(...a)-mins[i]||1)
 for(let r of routes.rows)r.score=metrics(r).reduce((s,x,i)=>s+(x-mins[i])/span[i]*(i===0?50:25),0)
 routes.points=new Float32Array(bytes.buffer,n+4)
 routeMesh=mesh;secondReady=false;second.clear();stopScan()
 routeCache.clear();ids=[0,1];slot=0;part=0;station=18;dual=false
 $('find').value='';$('intersect').checked=false;$('slots').hidden=true;$('compare').textContent='Compare two designs';$('second').hidden=true
 $('favorites').classList.remove('on');onlyStars=false
 stars=new Set();try{stars=new Set(JSON.parse(localStorage.getItem('heart-favorites-v1-'+key())||'[]'))}catch{}
 group('parts',0);group('pool',useRoutes?0:1);group('slots',0);resetPlanes()
}
function routeGeometry(i){
 if(routeCache.has(i))return routeCache.get(i)
 const x=routes.rows[i],a=routes.points,N=49*64*3,k=x.i*4*N,off=24*N+x.i*49*3
 const grid=Array.from({length:49},(_,j)=>Array.from({length:64},(_,l)=>{
  const addr=k+(j*64+l)*3
  return [addr,addr+1,addr+2].map(t=>a[t]+x.w[0]*(a[t+N]-a[t])+x.w[1]*(a[t+2*N]-a[t])+x.w[2]*(a[t+3*N]-a[t]))
 }))
 const centers=Array.from({length:49},(_,j)=>Array.from(a.subarray(off+j*3,off+j*3+3)))
 const r={...x,grid,centers}
 if(routeCache.size>=8)routeCache.delete(routeCache.keys().next().value)
 routeCache.set(i,r);return r
}
function routeFit(i){
 if(!routes)return
 const a=study.start,b=routes.end,axis=unit(sub(b,a)),mid=mul(plus(a,b),.5),r=routeGeometry(0)
 const e=r.grid[48],direction=unit(cross(sub(e[0],b),sub(e[16],b)))
 const edge=unit(sub(r.grid[0][0],a)),surf=unit(sub(r.grid[24][16],r.centers[24]))
 const lateral=unit(plus(plus(surf,edge,.58),axis,-.30))
 const front=[unit([.3,1,.16]),lateral,mul(study.basis[2],-1),direction][i]
 let up=i===1?axis:i===2?study.basis[1]:[0,0,1]
 if(Math.abs(dot(front,up))>.94)up=[0,1,0]
 if(Math.abs(dot(front,up))>.94)up=[1,0,0]
 const right=unit(cross(up,front))
 const diameter=2*Math.max(...e.map(v=>Math.hypot(...sub(v,b))))
 const span=[heart.extent,Math.max(routes.length*1.56,diameter*1.5,study.span*1.5),study.span*2.05,diameter*1.9][i]
 cam={yaw:0,pitch:0,mag:1,dx:0,dy:0,front,right,up:cross(front,right),target:[heart.center,mid,a,b][i],span}
 group('camera',i);redraw()
}
function routeParts(view,index){
 const data=routeGeometry(ids[index]),G=data.grid,surface=G.map(q=>[...q,q[0]])
 const radius=Math.max(.13,routes.length*.0085),buffers=[],tints=[]
 const add=(mesh,col)=>{buffers.push(mesh);tints.push(col)}
 const tube=(arr,r,c)=>add(Shape4.mesh(Shape4.tube(arr,r,10)),c)
 const ring=(q,r,c)=>tube([...q,q[0]],r,c)
 if(part===3)add(Shape4.mesh(surface),[110,206,255])
 else{
  if(part!==2)add(Shape4.mesh(surface.map(q=>q.slice(0,33))),index?mint:gold)
  if(part!==1)add(Shape4.mesh(surface.map(q=>q.slice(32))),[114,149,186])
 }
 if(checked('seams')&&part!==3)for(const k of [0,32])tube(G.map(q=>q[k]),radius*.8,[255,241,204])
 if(checked('line'))tube(data.centers,radius,white)
 if(checked('rimOn'))ring(G[0],radius*1.65,pink)
 ring(G[48],radius*1.45,coral)
 if(checked('marker')&&station!==0&&station!==48)ring(G[station],radius,white)
 view.fillLayer=-1;view.load(merge(buffers),{layers:tints.map((_,id)=>({id}))},true)
 view.mapping=tints
}
function paintRoute(){
 if(!routes||!inHeart())return
 for(let j=0;j<1+Number(dual);j++){
  const view=painters[j]
  const pane={camera:cam,visible:[1,2,3,4,5,6,7,8],cut:-1,display:'labels',reveal:checked('reveal')}
  view.draw(pane,study,id=>colors[id],move,{plane:null,mid:mul(plus(study.start,routes.end),.5),target:cam.target,span:cam.span,radius:Math.max(routes.length*.62,study.span*.74),alpha:+$('routeOpacity').value/100,through:checked('through'),colors:view.mapping,basis:basis()})
 }
}
function updateRoute(){
 if(!inHeart()||!routes)return
 if(dual&&!secondReady){second.load({geometry:routeMesh.buffer,signal:study.vol,occupancy:study.mask},study);secondReady=true}
 $('second').hidden=!dual;$('images').classList.toggle('duo',dual)
 $('heartTitle').textContent=(dual?'A  ·  ':'')+candidate(ids[0]);$('tagB').textContent='B  ·  '+candidate(ids[1])
 $('routeName').textContent=candidate(routeId())
 $('star').textContent=stars.has(routeId())?'★':'☆'
 const row=routes.rows[routeId()]
 $('routeStats').innerHTML=dl([['Path length',fixed(row.path)+' mm'],['Patch area',fixed(row.patch)+' mm²'],['Tunnel volume',fixed(row.volume,2)+' mL'],['Minimum area',fixed(Math.min(...row.area))+' mm²'],...(step===4?[['Score',fixed(row.score,2)],['Outside RV mask',fixed(row.outside,1)+'%'],['Loss per mL/s',fixed(row.loss,5)]]:[])])
 for(let j=0;j<1+Number(dual);j++)routeParts(painters[j],j)
 $('routeLegend').innerHTML=(part===3?'<span style="--c:#6eceff">Tunnel</span>':(part===2?'':'<span style="--c:#ffc361">Patch'+(dual?' A':'')+'</span>'+(dual?'<span style="--c:#46d9c0">Patch B</span>':''))+(part===1?'':'<span style="--c:#7295ba">Support</span>'))+(checked('rimOn')?'<span style="--c:#ff5da2">VSD</span>':'')+'<span style="--c:#ff724b">Aortic end</span>'
 drawStation();redraw()
}
function drawStation(){
 if(!routes||!inHeart())return
 const r=routeGeometry(routeId()),q=r.grid[station],p=r.centers[station],u=unit(sub(q[0],p)),n=unit(cross(u,sub(q[16],p))),v=unit(cross(n,u))
 reslice({c:$('crossMRI'),p,u,v,n},Math.max(...q.map(x=>Math.hypot(...sub(x,p))))*2.75,q)
 $('dimensions').innerHTML=dl([['Section area',fixed(r.area[station])+' mm²']])
 $('where').textContent=(station+1)+' / 49';$('station').value=station
}
function routeList(scroll=false){
 const needle=$('find').value.trim().toLowerCase().replace('candidate','').replace('#','').trim()
 const el=$('browse')
 el.innerHTML=routes.rows.map((r,i)=>{
 if(onlyStars&&!stars.has(i)||!candidate(i).slice(-3).includes(needle))return ''
 return '<button data-route="'+i+'" class="'+(i===routeId()?'on':'')+'"><span>'+candidate(i)+'</span><small>'+(stars.has(i)?'★ ':'')+(dual&&ids.includes(i)?(ids[0]===i?'A':'B'):step===4?fixed(r.score,2):'')+'</small></button>'
 }).join('')||'<p>No matching candidates.</p>'
 if(step===4&&el.firstElementChild.tagName==='BUTTON')el.insertAdjacentHTML('afterbegin','<div class="rankHead">Ranked designs <span>Score</span></div>')
 if(scroll&&innerWidth>790)el.querySelector('.on')?.scrollIntoView({block:'nearest'})
}
function selectRoute(i){
 if(dual&&ids[1-slot]===i)ids[1-slot]=ids[slot]
 ids[slot]=i;routeList();updateRoute()
}
on('browse',e=>{const b=e.target.closest('[data-route]');if(b)selectRoute(+b.dataset.route)})
function routeKeys(e){
 if(e.target.matches('input,select')||!['ArrowUp','ArrowDown'].includes(e.key))return
 const a=[...$('browse').querySelectorAll('button')],cur=a.findIndex(b=>b.classList.contains('on'))
 if(!a.length)return;e.preventDefault()
 const next=+a[clamp(cur+(e.key==='ArrowUp'?-1:1),0,a.length-1)].dataset.route
 selectRoute(next);routeList(true)
}
function showRoutes(){
 if(!routes)return
 notice('');routeList(true);updateRoute()
 $('foot').textContent='Drag to rotate · Scroll to zoom · Shift + drag to pan'
}
bind('pool',i=>{
 if(useRoutes===(i===0))return
 useRoutes=!i;group('pool',i);stopScan();if(useRoutes)routeFit(0)
 goto(step)
})
bind('camera',routeFit);bind('parts',i=>{part=i;group('parts',i);updateRoute()})
on('focusPatch',()=>routeFit(1))
on('expandPlan',()=>{$('expandPlan').textContent=document.body.classList.toggle('expanded')?'Restore':'Expand';redraw()})
$('routeOpacity').oninput=()=>{$('routeValue').textContent=$('routeOpacity').value+'%';redraw()}
for(const k of ['reveal','through'])$(k).oninput=redraw
for(const k of ['seams','rimOn','marker','line'])$(k).oninput=updateRoute
on('compare',()=>{
 dual=!dual;slot=dual?1:0
 if(dual&&ids[0]===ids[1])ids[1]=(ids[0]+1)%288
 $('slots').hidden=!dual;group('slots',slot);$('compare').textContent=dual?'Close comparison':'Compare two designs'
 routeList(true);updateRoute()
})
bind('slots',i=>{slot=i;group('slots',i);routeList(true);updateRoute()})
$('find').oninput=()=>routeList()
on('favorites',()=>{onlyStars=!onlyStars;$('favorites').classList.toggle('on',onlyStars);routeList()})
on('star',()=>{let i=routeId();stars.has(i)?stars.delete(i):stars.add(i)
 try{localStorage.setItem('heart-favorites-v1-'+key(),JSON.stringify([...stars]))}catch{}
 routeList();updateRoute()
})
function stopScan(){clearInterval(playTimer);playTimer=null;$('scan').textContent='Scan'}
function seek(i){station=i;$('marker').checked=true;updateRoute()}
on('scan',()=>{if(playTimer){stopScan();return}$('scan').textContent='Pause';playTimer=setInterval(()=>seek((station+1)%49),180)})
on('narrow',()=>{stopScan();seek(routes.rows[routeId()].narrow)})
$('station').oninput=()=>{stopScan();seek(+$('station').value)}
on('inspect',()=>{goto(1);centerVsd();$('intersect').checked=true;drawMRI()})
$('intersect').oninput=drawMRI
on('exportRoutes',()=>save('In-heart-ranking.csv',['Candidate,Score,Path mm,Patch mm2,Minimum section mm2,Tunnel mL,Outside RV percent,Estimated viscous loss mmHg per mL per s',...routes.rows.map((r,i)=>[candidate(i),r.score,r.path,r.patch,Math.min(...r.area),r.volume,r.outside,r.loss].join(','))].join('\n'),'text/csv'))
function clearMeasure(){for(const o of slices)o.measure=null;$('clearRuler').hidden=true;drawMRI()}
function resetPlanes(){clearMeasure();for(const o of slices)o.pan=[0,0]}
function setTool(i){
 tool=i;group('imageTools',i)
 for(const o of slices)o.c.style.cursor=['crosshair','grab','zoom-in','ew-resize','crosshair'][i]
 $('foot').textContent=['Scroll for slices · Shift + scroll to zoom','Drag to pan the MRI','Drag vertically to zoom','Drag horizontally for window and vertically for level','Drag across a slice to measure · Esc to clear'][i]
}
bind('imageTools',setTool);on('clearRuler',clearMeasure)
for(const o of slices){
 const c=o.c,locate=c.onpointerdown
 let drag
 function point(e){
  const rect=c.getBoundingClientRect()
  return plus(plus(o.p,o.u,(e.clientX-rect.left-rect.width/2)/o.scale),o.v,(e.clientY-rect.top-rect.height/2)/o.scale)
 }
 c.onpointerdown=e=>{
  if(!o.scale||loading)return
  if(tool===0){locate(e);return}
  c.setPointerCapture(e.pointerId)
  drag={x:e.clientX,y:e.clientY,pan:o.pan||[0,0],zoom:+$('zoom').value,win:+$('win').value,lev:+$('lev').value}
  if(tool===4){o.measure=[point(e),point(e)];$('clearRuler').hidden=false;drawMRI()}
 }
 c.onpointermove=e=>{
  if(!drag)return
  const x=e.clientX-drag.x,y=e.clientY-drag.y
  if(tool===1)o.pan=[drag.pan[0]-x/o.scale,drag.pan[1]-y/o.scale]
  if(tool===2)$('zoom').value=drag.zoom*Math.exp(-.009*y)
  if(tool===3){$('win').value=drag.win+x;$('lev').value=drag.lev-y}
  if(tool===4&&o.measure)o.measure[1]=point(e)
  drawMRI()
 }
 c.onpointerup=e=>{if(drag)c.onpointermove(e);drag=null}
 c.onpointercancel=c.onlostpointercapture=()=>drag=null
}
function drawRuler(ctx,o,project,ratio,W,H){
 if(!o.measure||Math.abs(dot(sub(o.measure[0],o.p),o.n))>.0001)return
 const [a,b]=o.measure.map(project),label=fixed(Math.hypot(...sub(...o.measure)),2)+' mm'
 ctx.save();ctx.strokeStyle=ctx.fillStyle='#ffe285';ctx.lineWidth=2*ratio
 ctx.beginPath();ctx.moveTo(...a);ctx.lineTo(...b);ctx.stroke()
 for(const x of [a,b]){ctx.beginPath();ctx.arc(...x,3.8*ratio,0,Math.PI*2);ctx.fill()}
 ctx.font='bold '+13*ratio+'px -apple-system, BlinkMacSystemFont, Arial, sans-serif';const tw=ctx.measureText(label).width+14*ratio
 const x=clamp((a[0]+b[0]-tw)/2,0,W-tw),y=clamp((a[1]+b[1])/2-34*ratio,0,H-24*ratio)
 ctx.fillRect(x,y,tw,23*ratio);ctx.fillStyle='#171c26';ctx.fillText(label,x+7*ratio,y+16*ratio);ctx.restore()
}

