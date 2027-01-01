const colors=[[0,0,0],[210,97,95],[78,142,217],[208,116,145],[77,174,170],[228,130,82],[153,128,213],[139,199,241],[122,199,163]]
const pink=[255,93,162],coral=[255,114,75],gold=[255,195,97],mint=[70,217,192],slate=[133,160,191],white=[239,247,255]
const css=c=>'rgb('+c.map(Math.round).join(',')+')'
function merge(parts){
 const out=new Uint8Array(parts.reduce((s,p)=>s+p.byteLength,0))
 let k=0;for(const p of parts){out.set(new Uint8Array(p),k);k+=p.byteLength}
 return out.buffer
}
const heart=new Heart($('heart')),second=new Heart($("heartB")),painters=[heart,second],sheet=new Sheet($('surface'),$('paper'))
let study,cam,loading=true,move=false,idle,step=1,frame=0,selectedIds=new Set(),showMasks=true
function attach(view){
 const parts=[],mapping=[],join=(buf,c)=>{parts.push(buf);mapping.push(c)}
 const ring=(points,thickness,c)=>{
  const L=points.length,center=avg(points)
  const n=unit(cross(sub(points[0],center),sub(points[L/4],center)))
  const loop=points.map((p,i)=>{
   const t=unit(sub(points[(i+1)%L],points[(i+L-1)%L])),u=unit(cross(t,n))
   return Array.from({length:13},(_,k)=>plus(plus(p,u,thickness*Math.cos(k*Math.PI/6)),n,thickness*Math.sin(k*Math.PI/6)))
  })
  join(Shape4.mesh([...loop,loop[0]]),c)
 }
  const rim=study.rim,L=rim.length,buf=new ArrayBuffer(8+(L+1)*24+12*L)
  new Uint32Array(buf,0,2).set([L+1,3*L])
  const vertices=new Float32Array(buf,8),idx=new Uint32Array(buf,8+24*(L+1))
  ;[...rim,study.start].forEach((p,k)=>vertices.set([...p,...study.basis[2]],6*k))
  for(let k=0;k<L;k++)idx.set([L,k,(k+1)%L],3*k)
  view.fillLayer=parts.length
  join(buf,pink)
 
 ring(study.rim,Math.max(.20,study.span*.022),pink)
 view.load(merge(parts),{layers:parts.map((_,id)=>({id}))},true)
 view.mapping=mapping
}
function basis(){
 const {front,right,up,yaw,pitch}=cam
 let h=plus(mul(front,Math.cos(yaw)),right,Math.sin(yaw))
 let f=plus(mul(h,Math.cos(pitch)),up,Math.sin(pitch))
 let r=unit(cross(up,f))
 return {front:f,right:r,down:cross(r,f)}
}
function gesture(){
 move=true;clearTimeout(idle);idle=setTimeout(()=>{move=false;redraw()},115);redraw()
}
painters.forEach(view=>{
 let drag=null,c=view.canvas
 c.oncontextmenu=e=>e.preventDefault()
 c.onpointerdown=e=>{if(!cam||loading)return;c.setPointerCapture(e.pointerId);drag=[e.clientX,e.clientY,e.shiftKey||e.button===2]}
 c.onpointermove=e=>{
  if(!drag)return
  let x=e.clientX-drag[0],y=e.clientY-drag[1];drag[0]=e.clientX;drag[1]=e.clientY
  if(drag[2]){cam.dx+=x;cam.dy+=y}
  else{cam.yaw-=x*.009;cam.pitch=clamp(cam.pitch+y*.009,-1.53,1.53);}
  gesture()
 }
 c.onlostpointercapture=c.onpointercancel=c.onpointerup=()=>drag=null
 c.onwheel=e=>{e.preventDefault();if(cam){cam.mag=clamp(cam.mag*Math.exp(-e.deltaY*.0015),.35,8);gesture()}}
 c.ondblclick=()=>inHeart()?routeFit(1):fit()
 c.addEventListener('webglcontextlost',e=>{e.preventDefault();$('foot').textContent='Graphics context lost. Waiting to recover…'})
 c.addEventListener('webglcontextrestored',()=>location.reload())
})

'use strict'
// All views use the same millimetre coordinates relative to the MRI origin.
let viewMode='rim',cursor,zoom=1.35,mprFrame=0
const axes=[[1,0,0],[0,1,0],[0,0,1]]
const slices=Array.from({length:3},(_,i)=>{
 const box=document.createElement('div')
 box.className='slice'
 box.innerHTML='<canvas></canvas><div class="split"><b></b><button>Enlarge</button></div><span class="sliceHint" hidden></span><div class="rail"><button class="zero">0 mm</button><input type="range" step=".1"><output></output></div>'
 $('images').append(box)
 const c=box.querySelector('canvas'),btn=box.querySelector('button'),slider=box.querySelector('input')
 const v={box,c,hint:box.querySelector('.sliceHint'),txt:box.querySelector('b'),slider,out:box.querySelector('output'),btn}
 slider.setAttribute('aria-label','MRI plane '+(i+1))
 function offset(d){
  if(loading||!study||!v.n)return
  cursor=plus(cursor,v.n,clamp(d,+slider.min,+slider.max)-dot(sub(cursor,study.start),v.n))
  drawMRI()
 }
 const zero=box.querySelector('.zero')
 zero.title='Return this plane to the VSD center'
 zero.setAttribute('aria-label','Zero MRI plane '+(i+1))
 zero.onclick=()=>offset(0)
 slider.oninput=()=>offset(+slider.value)
 c.onwheel=e=>{e.preventDefault();if(e.ctrlKey||e.shiftKey){$('zoom').value=clamp(+$('zoom').value-Math.sign(e.deltaY)*10,50,440);drawMRI()}else offset(+slider.value+Math.sign(e.deltaY)*.5)}
 c.onpointerdown=e=>{if(!v.scale)return
  const rect=c.getBoundingClientRect()
  const dx=(e.clientX-rect.left-rect.width/2)/v.scale,dy=(e.clientY-rect.top-rect.height/2)/v.scale
  cursor=plus(plus(v.p,v.u,dx),v.v,dy)
  if(viewMode==='rim'){
   const normal=study.basis[2],z=dot(sub(cursor,study.start),normal)
   if(Math.abs(z)<.05)cursor=plus(cursor,normal,-z)
  }
  drawMRI()
 }
 btn.onclick=()=>{const opening=!box.classList.contains('large');restoreSlices()
  if(opening){box.classList.add('large');$('images').classList.add('large');btn.textContent='Restore'}
  drawMRI()
 }
 return v
})
function restoreSlices(){
 $('images').classList.remove('large');$('model').classList.remove('large');$('open3d').textContent='Enlarge'
 for(let s of slices){s.box.classList.remove('large');s.btn.textContent='Enlarge'}
}
function drawMRI(){
 if(!mprFrame)mprFrame=requestAnimationFrame(()=>{mprFrame=0;if(!loading&&study)drawPlanes()})
}
function drawPlanes(){
 const s=study
 if(step!==1)return
 const [u,v,n]=viewMode==='rim'?s.basis:axes
 const frames=viewMode==='rim'?[[u,mul(v,-1),n,'VSD plane'],[u,n,v,'Across VSD'],[v,n,u,'Along VSD']]:
 [[mul(u,-1),mul(v,-1),n,'Axial'],[mul(u,-1),mul(n,-1),v,'Coronal'],[v,mul(n,-1),u,'Sagittal']]
 $('zoomVal').textContent=fixed(zoom=+$('zoom').value/100,2)+'×'
 $('winVal').textContent=$('win').value;$('levVal').textContent=$('lev').value
 for(let i=0;i<3;i++){
  const a=slices[i]
  if(!a.c.clientWidth)continue
  ;[a.u,a.v,a.n]=frames[i]
  const d=dot(sub(cursor,s.start),a.n)
  const shift=a.pan||[0,0];a.p=plus(plus(plus(s.start,a.n,d),a.u,shift[0]),a.v,shift[1])
  a.txt.textContent=frames[i][3]
  const lo=a.n.map((x,k)=>x*((x<0?(s.shape[k]-1)*s.spacing[k]:0)-s.start[k]))
  const hi=a.n.map((x,k)=>x*((x>0?(s.shape[k]-1)*s.spacing[k]:0)-s.start[k]))
  a.slider.min=lo.reduce((x,y)=>x+y).toFixed(1);a.slider.max=hi.reduce((x,y)=>x+y).toFixed(1)
  const d1=Math.abs(d)<.00001?0:d
  a.slider.value=d1;a.out.textContent=(d1>0?'+':'')+(d1&&Math.abs(d1)<.05?(d1<0?'−':'')+'<0.05':fixed(d1))+' mm'
  a.hint.hidden=true
  if(i===0&&viewMode==='rim'&&Math.abs(d1)>.00001&&(showMasks&&selectedIds.has(9))){
   a.hint.hidden=false
   a.hint.textContent='Off plane · press 0 mm'
  }
  reslice(a,(viewMode==='rim'?Math.max(s.span*3.15,30):Math.max(...s.shape.map((x,k)=>x*s.spacing[k]))*.92)/zoom)
 }
}
function reslice(o,width,section=null){
 const {c,p,u,v,n}=o,s=study
 const w=c.clientWidth,h=c.clientHeight
 if(!w||!h)return
 const ratio=Math.min(devicePixelRatio,2,1300/Math.max(w,h))
 const W=c.width=Math.floor(w*ratio),H=c.height=Math.floor(h*ratio)
 const ctx=c.getContext('2d'),img=ctx.createImageData(W,H),out=img.data
 o.scale=Math.min(w,h)/width
 const scale=ratio*o.scale,vol=s.vol,[nx,ny,nz]=s.shape,zoff=nx*ny
 const du=u.map((x,k)=>x/s.spacing[k]/scale),dv=v.map((x,k)=>x/s.spacing[k]/scale)
 const start=p.map((x,k)=>x/s.spacing[k]-du[k]*(W-1)/2-dv[k]*(H-1)/2)
 const range=+$('win').value,low=+$('lev').value-range/2
 const contours=!section&&showMasks && +$('mask').value>0,ids=contours?new Uint8Array(W*H):null
 // Keep the original labels intact. Sample the separate VSD mask on the same MRI grid.
 const nativeVsd=contours&&viewMode==='native'&&selectedIds.has(9)&&s.vsdMask
 const fillVsd=nativeVsd&&checked('fillVsd')
 let vx=0,vy=0,vc=0
 for(let j=0,d=0;j<H;j++){
  let x=start[0]+j*dv[0],y=start[1]+j*dv[1],z=start[2]+j*dv[2]
  for(let i=0;i<W;i++,d+=4,x+=du[0],y+=du[1],z+=du[2]){
   out[d+3]=255
   if(x<0||y<0||z<0||x>=nx-1||y>=ny-1||z>=nz-1)continue
   const X=x|0,Y=y|0,Z=z|0,a=x-X,b=y-Y,t=z-Z,k=X+nx*Y+zoff*Z,r=k+zoff
   const front=(1-b)*((1-a)*vol[k]+a*vol[k+1])+b*((1-a)*vol[k+nx]+a*vol[k+nx+1])
   const back=(1-b)*((1-a)*vol[r]+a*vol[r+1])+b*((1-a)*vol[r+nx]+a*vol[r+nx+1])
   const val=((1-t)*front+t*back-low)*255/range
   out[d]=out[d+1]=out[d+2]=val
   if(contours){
    const voxel=Math.round(x)+nx*Math.round(y)+zoff*Math.round(z)
    const defect=nativeVsd&&nativeVsd[voxel]
    ids[d/4]=defect?9:s.mask[voxel]
    if(defect){vx+=i;vy+=j;vc++}
   }
  }
 }
 const mix=+$('mask').value/100
 if(contours)for(let i=W;i<ids.length-W;i++){
  const label=ids[i]
  if(!selectedIds.has(label)||i%W===0||i%W===W-1)continue
  const swatch=label===9?pink:colors[label]
  const opacity=label===9?(fillVsd?Math.min(1,mix*1.55):0):mix
  for(let ch=0;ch<3;ch++)out[4*i+ch]=out[4*i+ch]*(1-opacity)+swatch[ch]*opacity
  if(label!==ids[i-1]||label!==ids[i+1]||label!==ids[i-W]||label!==ids[i+W]){
   out.set(swatch,i*4)
   if(ratio>1.3&&i%W<W-2)out.set(swatch,(i+1)*4)
  }
 }
 ctx.putImageData(img,0,0)
 const project=q=>[W/2+dot(sub(q,p),u)*scale,H/2+dot(sub(q,p),v)*scale]
 const polygon=(points,color,fill,closed=true,thickness=1.7)=>{
  if(!points.length)return
  ctx.beginPath();for(let q of points)ctx.lineTo(...project(q))
  if(closed)ctx.closePath()
  if(fill){ctx.fillStyle=fill;ctx.fill()}
  ctx.strokeStyle=color;ctx.lineWidth=ratio*thickness;ctx.stroke()
 }
 const dist=q=>dot(sub(q,p),n)
 function hits(loop){
  const arr=[]
  for(let k=0;k<loop.length;k++){
   const a=loop[k],b=loop[(k+1)%loop.length],x=dist(a),y=dist(b)
   if((x>=0)!==(y>=0))arr.push(plus(a,sub(b,a),x/(x-y)))
  }
  return arr
 }
 if(section){
  polygon(section.slice(0,33),'#ffcc68',null,false,2.2)
  polygon([...section.slice(32),section[0]],'#96c9fc',null,false,2.2)
 }else if(checked('intersect')&&routes){
  const {grid}=routeGeometry(routeId())
  for(let half=0;half<2;half++){
   ctx.lineWidth=ratio*1.8;ctx.strokeStyle=half?'#96c9fc':'#ffcc68';ctx.beginPath()
   for(let j=0;j<48;j++)for(let k=32*half;k<32*(half+1);k++){
    const l=(k+1)%64,A=grid[j],B=grid[j+1]
    for(const tri of [[A[k],A[l],B[l]],[A[k],B[l],B[k]]]){
     const h=hits(tri);if(h.length===2){ctx.moveTo(...project(h[0]));ctx.lineTo(...project(h[1]))}
    }
   }ctx.stroke()
  }
 }
 if(contours&&selectedIds.has(9)&&!nativeVsd){
  const color='#ff5da2',face=Math.abs(dot(n,s.basis[2]))>.9999999
  const onPlane=Math.abs(dist(s.start))<.00001
  function drawCut(loop,normal,tint,size,dots=false){
   const h=hits(loop),along=cross(normal,n)
   h.sort((a,b)=>dot(sub(a,b),along))
   for(let i=1;i<h.length;i+=2)polygon([h[i-1],h[i]],tint,null,false,size)
   if(dots)for(let q of h){ctx.fillStyle=tint;ctx.beginPath();ctx.arc(...project(q),3*ratio,0,Math.PI*2);ctx.fill()}
  }
  if(face&&onPlane)polygon(s.rim,color,'rgba(255,67,153,'+(+$('mask').value/100)+')',true,2.1)
    else if(!face)drawCut(s.rim,s.basis[2],color,2.5,true)
 }
 if(!section&&checked('crosshair')){
  const [x,y]=project(cursor)
  ctx.beginPath();ctx.strokeStyle='#98e2ffb0';ctx.lineWidth=ratio
  for(let sign of [-1,1]){
   ctx.moveTo(x+sign*7*ratio,y);ctx.lineTo(x+sign*W,y)
   ctx.moveTo(x,y+sign*7*ratio);ctx.lineTo(x,y+sign*H)
  }
  ctx.stroke()
 }
 // Place the callout on a real in-plane voxel, never a projected off-slice rim.
 if(vc&&o===slices[1]&&tool!==4&&!o.measure&&W>180*ratio&&H>130*ratio){
  let x=Math.round(vx/vc),y=Math.round(vy/vc)
  if(ids[x+y*W]!==9){
   let best=Infinity
   for(let j=0;j<ids.length;j++)if(ids[j]===9){
    const dx=j%W-vx/vc,dy=Math.floor(j/W)-vy/vc,dist2=dx*dx+dy*dy
    if(dist2<best){best=dist2;x=j%W;y=Math.floor(j/W)}
   }
  }
  ctx.save();ctx.scale(ratio,ratio)
  const w=W/ratio,h=H/ratio,px=x/ratio,py=y/ratio,side=px<w*.59?1:-1
  const tx=clamp(px+side*Math.min(90,w*.23),32,w-32)
  const ty=clamp(py+(py>h*.46?-1:1)*Math.min(60,h*.2),49,h-61)
  ctx.lineJoin='round';ctx.beginPath();ctx.moveTo(px,py);ctx.lineTo(tx-side*33,ty);ctx.lineTo(tx,ty)
  ctx.lineWidth=3;ctx.strokeStyle='rgba(0,0,0,.73)';ctx.stroke()
  ctx.lineWidth=1.4;ctx.strokeStyle='#ff81b8';ctx.stroke()
  ctx.fillStyle='rgba(8,8,8,.94)';ctx.beginPath();ctx.roundRect(tx-23,ty-11,46,22,4);ctx.fill()
  ctx.fillStyle='#ff69ab';ctx.beginPath();ctx.arc(tx-14,ty,3,0,2*Math.PI);ctx.fill()
  ctx.font='600 12px -apple-system, BlinkMacSystemFont, Arial, sans-serif';ctx.fillStyle='white';ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillText('VSD',tx+4,ty+.5)
  ctx.restore()
 }
 if(!section)drawRuler(ctx,o,project,ratio,W,H)
 const tick=[1,2,5,10,20,50].filter(d=>d*scale<.24*W).pop()||1
 const y=H-(section?14:36)*ratio
 ctx.lineWidth=ratio*1.4;ctx.strokeStyle='#fff';ctx.fillStyle='#fff';ctx.font=11*ratio+'px -apple-system, BlinkMacSystemFont, Arial, sans-serif'
 ctx.beginPath();ctx.moveTo(10*ratio,y);ctx.lineTo(10*ratio+tick*scale,y);ctx.stroke();ctx.fillText(tick+' mm',10*ratio,y-5*ratio)
}

;
