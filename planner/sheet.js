const Shape4=(()=>{
 const plus=(a,b,f=1)=>a.map((v,i)=>v+b[i]*f),minus=(a,b)=>plus(a,b,-1)
 const dot=(a,b)=>a.reduce((s,v,i)=>s+v*b[i],0)
 const unit=a=>{let n=Math.hypot(...a)||1;return a.map(v=>v/n)}
 const cross=([a,b,c],[x,y,z])=>[b*z-c*y,c*x-a*z,a*y-b*x]
 function tube(path,r,steps=10){
  let u
  return path.map((p,i)=>{
   let t=unit(minus(path[i+1]||p,path[i-1]||p))
   if(!u){let s=t.map(Math.abs);u=[0,0,0];u[s.indexOf(Math.min(...s))]=1}
   u=unit(plus(u,t,-dot(u,t)))
   const v=cross(t,u)
   const radius=Array.isArray(r)?r[i]:r
   return Array.from({length:steps+1},(_,j)=>plus(plus(p,u,radius*Math.cos(2*j*Math.PI/steps)),v,radius*Math.sin(2*j*Math.PI/steps)))
  })
 }
 function mesh(...grids){
  let pts=[],ix=[]
  for(let rows of grids){
   let offset=pts.length,n=rows[0].length
   for(let row of rows)pts.push(...row)
   for(let i=0;i<rows.length-1;i++)for(let j=0;j<n-1;j++){
    let a=offset+i*n+j
    ix.push(a,a+n,a+n+1,a,a+n+1,a+1)
   }
  }
  const norms=pts.map(()=>[0,0,0])
  for(let i=0;i<ix.length;i+=3){
    const a=ix[i],b=ix[i+1],c=ix[i+2],fn=cross(minus(pts[b],pts[a]),minus(pts[c],pts[a]))
    for(let k of [a,b,c])norms[k]=plus(norms[k],fn)
  }
  const raw=new ArrayBuffer(8+pts.length*24+ix.length*4)
  new Uint32Array(raw,0,2).set([pts.length,ix.length])
  const f=new Float32Array(raw,8)
  pts.forEach((p,i)=>{f.set(p,i*6);f.set(unit(norms[i]),i*6+3)})
  new Uint32Array(raw,8+pts.length*24).set(ix)
  return raw
 }
function design(a,item,edit,meta,mask,mix=1){
  const [center,half,rise]=item.params
  const [width,height,side,depth]=edit
  const spine=[],skin=[],sections=[],flags=[],badRows=[]
  const [nx,ny,nz]=meta.shape,[dx,dy,dz]=meta.spacing
  const delta=minus(a.end,a.start)
  const shift=plus([0,0,0],a.normal,.15*a.length+item.shift[0]+depth)
  for(let i=0;i<=60;i++){
   const bend=plus(item.depth?plus([0,0,0],a.normal,item.depth[i]+depth):shift,a.across,center[i]+item.shift[1]+side)
   spine.push(plus(plus(a.start,delta,i/60),bend,Math.sin(Math.PI*i/60)))
  }
  let area=0,bad=0,arc=0
  for(let i=0;i<=60;i++){
   const p=spine[i],tangent=unit(minus(spine[i+1]||p,spine[i-1]||p))
   const t=unit(plus(tangent.map(x=>x*mix),unit(delta),1-mix))
   const u=unit(cross(a.normal,t)),v=unit(cross(t,u))
   const w=half[i]*width/100,h=rise[i]*height/100,row=[]
   if(i)arc+=Math.hypot(...minus(p,spine[i-1]))
   let count=0
   for(let j=0;j<=30;j++){
    const k=j/15-1
    const q=plus(plus(p,u,w*k),v,h*(.55-k*k))
    if(i&&mix>0&&dot(minus(q,skin[i-1][j]),plus(t,sections[i-1].t))<=.02*a.length/60)
     return design(a,item,edit,meta,mask,mix-.25)
    row.push(q)
    const x=Math.round(q[0]/dx),y=Math.round(q[1]/dy),z=Math.round(q[2]/dz)
    const rv=x>=0&&x<nx&&y>=0&&y<ny&&z>=0&&z<nz&&mask[x+nx*(y+ny*z)]===2
    const flag=i>=6&&i<=54&&!rv
    flags.push(flag)
    if(flag)count++
   }
   bad+=count
   if(count)badRows.push(i)
   skin.push(row);sections.push({p,u,v,w,h,count,arc,t})
  }
  return {mix,spine,skin,sections,flags,badRows,bad,arc,width:Math.max(...half)*width/50,
          height:Math.max(...rise)*height/100,r:a.length*.009}
 }
 function pack(d){
  const {skin,spine,r,flags}=d
  const surf=mesh(skin),nv=new Uint32Array(surf,0,2)[0]
  const ix=new Uint32Array(surf,8+nv*24)
  const pts=skin.flat(),groups=[[],[]]
  let area=0
  for(let i=0;i<ix.length;i+=3){
   let a=ix[i],b=ix[i+1],c=ix[i+2]
   groups[+(flags[a]||flags[b]||flags[c])].push(a,b,c)
   area+=Math.hypot(...cross(minus(pts[b],pts[a]),minus(pts[c],pts[a])))/2
  }
  d.area=area
  function subset(indices){
   let out=new ArrayBuffer(8+nv*24+indices.length*4)
   new Uint8Array(out).set(new Uint8Array(surf,0,8+nv*24))
   new Uint32Array(out,0,2)[1]=indices.length
   new Uint32Array(out,8+nv*24).set(indices)
   return out
  }
  const seam=k=>tube(skin.map(row=>row[k]),r)
  const ring=k=>mesh(tube([...skin[k],skin[k][0]],r*1.5))
  d.parts=[subset(groups[0]),mesh(seam(0),seam(30)),ring(0),ring(60),mesh(tube(spine,r*1.2)),subset(groups[1])]
 }
 function render(d,station,other,openings){
  const row=d.skin[station]
  const parts=[...d.parts,mesh(tube([...row,row[0]],d.r*1.25))]
  if(other){
   const rows=other.skin,r=d.r*.66
   const ribs=rows.filter((_,i)=>i%6===0).map(row=>tube(row,r))
   const rails=[0,15,30].map(j=>tube(rows.map(row=>row[j]),r*1.3))
   parts.push(mesh(...rails,...ribs))
  }
  if(openings)for(const ring of openings)parts.push(mesh(tube(ring,d.r*.98)))
  const buf=new Uint8Array(parts.reduce((s,x)=>s+x.byteLength,0))
  let offset=0
  for(const part of parts){buf.set(new Uint8Array(part),offset);offset+=part.byteLength}
  return buf.buffer
 }
 return {design,pack,render,mesh,tube}
})()

;
'use strict'
class Sheet {
 constructor(canvas,paper){
  this.canvas=canvas;this.paper=paper;this.mode='Joined';this.alpha=.84
  const gl=this.gl=canvas.getContext('webgl2',{alpha:true,antialias:true})
  if(gl){
   const p=this.program=gl.createProgram()
   const make=(type,src)=>{const s=gl.createShader(type);gl.shaderSource(s,src);gl.compileShader(s);if(!gl.getShaderParameter(s,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(s));gl.attachShader(p,s)}
   make(gl.VERTEX_SHADER,`#version 300 es
   layout(location=0) in vec3 pos;layout(location=1) in vec3 normal;
   uniform mat3 camera;uniform vec2 aspect,center;out vec3 n;out vec3 pt;
   void main(){vec3 v=camera*(pos-vec3(7.,7.,1.));gl_Position=vec4(aspect*(v.xy-center),-.035*v.z,1.);n=camera*normal;pt=pos;}`)
   make(gl.FRAGMENT_SHADER,`#version 300 es
   precision highp float;in vec3 n;in vec3 pt;out vec4 outputColor;uniform vec4 tone;uniform float flatColor;
   void main(){vec3 N=normalize(n);if(!gl_FrontFacing)N=-N;
   float mainLight=max(0.,dot(N,normalize(vec3(-.48,.69,.67))));
   float spec=pow(max(0.,dot(N,normalize(vec3(-.28,.38,.91)))),27.);
   float rim=pow(1.-abs(N.z),2.);
   vec3 col=tone.rgb*(.43+.63*mainLight)+vec3(.22*spec+.14*rim);
   outputColor=vec4(mix(col,tone.rgb,flatColor),tone.a);}`)
   gl.linkProgram(p);if(!gl.getProgramParameter(p,gl.LINK_STATUS))throw Error('Shader link failed')
   gl.useProgram(p);gl.enable(gl.DEPTH_TEST);gl.enable(gl.BLEND);gl.blendFuncSeparate(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA,gl.ONE,gl.ONE_MINUS_SRC_ALPHA)
   this.uniform=name=>gl.getUniformLocation(p,name)
  }
  this.reset()
  let drag
  canvas.onpointerdown=e=>{canvas.setPointerCapture(e.pointerId);drag=[e.clientX,e.clientY]}
  canvas.onlostpointercapture=()=>drag=null
  canvas.onpointermove=e=>{if(!drag)return;this.az+=(e.clientX-drag[0])*.009;this.el=Math.min(1.57,Math.max(-1.57,this.el+(e.clientY-drag[1])*.009));drag=[e.clientX,e.clientY];this.draw()}
  canvas.onwheel=e=>{e.preventDefault();this.zoom=Math.max(.5,Math.min(5,this.zoom*Math.exp(-e.deltaY*.001)));this.draw()}
  new ResizeObserver(()=>this.draw()).observe(canvas.parentElement)
 }
 reset(){this.az=-.32;this.el=.59;this.zoom=1;this.draw()}
 clear(){
  const gl=this.gl
  for(let o of this.items||[]){gl.deleteVertexArray(o.vao);gl.deleteBuffer(o.v);gl.deleteBuffer(o.i)}
  this.items=[];this.data=null
  if(gl)gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT)
  this.paper.getContext('2d').clearRect(0,0,this.paper.width,this.paper.height)
 }
 geometry(points,faces){
  const gl=this.gl,arr=new Float32Array(points.length*6)
  points.forEach((p,i)=>arr.set(p,i*6))
  for(const face of faces){
    const [a,b,c]=face.map(i=>points[i]),x=b[0]-a[0],y=b[1]-a[1],z=b[2]-a[2],X=c[0]-a[0],Y=c[1]-a[1],Z=c[2]-a[2]
    for(const i of face){arr[i*6+3]+=y*Z-z*Y;arr[i*6+4]+=z*X-x*Z;arr[i*6+5]+=x*Y-y*X}
  }
  const vao=gl.createVertexArray(),v=gl.createBuffer(),i=gl.createBuffer()
  gl.bindVertexArray(vao);gl.bindBuffer(gl.ARRAY_BUFFER,v);gl.bufferData(gl.ARRAY_BUFFER,arr,gl.STATIC_DRAW)
  for(let k=0;k<2;k++){gl.enableVertexAttribArray(k);gl.vertexAttribPointer(k,3,gl.FLOAT,false,24,k*12)}
  gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,i);gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,new Uint32Array(faces.flat()),gl.STATIC_DRAW)
  this.items.push({vao,v,i,count:faces.length*3})
 }
 outline(q,r){
  const pts=[],faces=[]
  for(let i=0;i<q.length;i++){
   let [x,y,z]=q[i],next=q[(i+1)%q.length],prev=q[(i+q.length-1)%q.length],a=Math.atan2(next[1]-prev[1],next[0]-prev[0])
   for(let k=0;k<8;k++){
    let d=r*Math.cos(k*Math.PI/4),h=r*Math.sin(k*Math.PI/4)
    pts.push([x-d*Math.sin(a),y+d*Math.cos(a),z+h+.045])
    let u=i*8+k,v=i*8+(k+1)%8,w=(u+8)%(q.length*8),t=(v+8)%(q.length*8)
    faces.push([u,v,t],[u,t,w])
   }
  }
  this.geometry(pts,faces)
 }
 load(w,s){
  this.clear();this.data=s;this.wall=w;this.cross=null
  if(this.gl){
   this.geometry(w.points,w.faces);this.geometry(s.points,s.faces)
   this.outline(s.seam.map(i=>s.points[i]),.049)
   w.ports.forEach(q=>this.outline(q,.092))
  }
  this.draw()
 }
 draw(){
  if(!this.data)return
  const section=this.mode==='Section',flat=this.mode==='Pattern'||section||!this.gl
  this.paper.hidden=!flat;this.canvas.hidden=flat
  const c=flat?this.paper:this.canvas,d=Math.min(window.devicePixelRatio||1,2),w=Math.round(c.clientWidth*d),h=Math.round(c.clientHeight*d)
  if(!w||!h)return
  if(c.width!==w||c.height!==h){c.width=w;c.height=h}
  if(section){
   const ctx=c.getContext('2d')
   ctx.clearRect(0,0,w,h)
   const step=+document.getElementById('slice').value
   if(!this.cross){
    const top=new Map()
    for(const p of this.data.points)top.set(Math.round(p[0]*16)*256+Math.round(p[1]*16),p[2])
    this.cross=top
   }
   const bottom=[],roof=[]
   for(let j=0;j<=112;j++){
    const z=this.wall.points[step*113+j][2]
    bottom.push(z);roof.push(this.cross.get(2*step*256+2*j)??z)
   }
   const mid=(Math.max(...bottom)+Math.min(...bottom)+6)/2
   const sc=Math.min(w/16,(h-62*d)/11)
   const X=i=>w/2+sc*(i/8-7),Y=v=>h/2-sc*(v-mid)
   function region(lo,hi,color){
    ctx.fillStyle=color;ctx.beginPath()
    lo.forEach((z,i)=>ctx.lineTo(X(i),Y(z)))
    for(let i=112;i>=0;i--)ctx.lineTo(X(i),Y(hi[i]))
    ctx.closePath();ctx.fill()
   }
   const upper=bottom.map(z=>z+6)
   region(bottom,roof,'#ac7935');region(roof,upper,'#245377')
   function stroke(path,color,width){
    ctx.beginPath();path.forEach((z,i)=>ctx.lineTo(X(i),Y(z)))
    ctx.lineWidth=width*d;ctx.strokeStyle=color;ctx.stroke()
   }
   stroke(upper,'#8bbedc',2);stroke(roof,'#ffd16a',3);stroke(bottom,'#ef8b91',3)
   ctx.font='bold '+Math.round(12*d)+'px -apple-system, BlinkMacSystemFont, Arial, sans-serif';ctx.textAlign='center'
   const peak=roof.reduce((a,z,i)=>z-bottom[i]>roof[a]-bottom[a]?i:a,0)
   ctx.fillStyle='#fff'
   if(sc*(roof[peak]-bottom[peak])>16*d)ctx.fillText('A',X(peak),Y((roof[peak]+bottom[peak])/2)+4*d)
   ctx.fillText('B',X(18),Y((upper[18]+roof[18])/2)+4*d)
   ctx.font=Math.round(11*d)+'px -apple-system, BlinkMacSystemFont, Arial, sans-serif';ctx.fillStyle='#f3cc89';ctx.fillText('A  Aortic path',w*.30,h-11*d)
   ctx.fillStyle='#86c9fd';ctx.fillText('B  Pulmonary space',w*.69,h-11*d)
   return
  }
  if(flat){
   const ctx=c.getContext('2d'),data=this.data.flat,x=data.map(p=>p[0]),y=data.map(p=>p[1]),lo=Math.min(...x),hi=Math.max(...x),b=Math.min(...y),t=Math.max(...y)
   const scale=.82*Math.min(w/(hi-lo),h/(t-b))
   ctx.clearRect(0,0,w,h);ctx.beginPath()
   data.forEach(([u,v])=>ctx.lineTo(w/2+scale*(u-(lo+hi)/2),h/2-scale*(v-(b+t)/2)))
   ctx.closePath();ctx.fillStyle='#cea14548';ctx.fill();ctx.strokeStyle='#fbc45c';ctx.lineWidth=2*d;ctx.stroke();return
  }
  const gl=this.gl,co=Math.cos(this.az),si=Math.sin(this.az),e=Math.cos(this.el),f=Math.sin(this.el)
  gl.viewport(0,0,w,h);gl.depthMask(true);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT)
  gl.uniformMatrix3fv(this.uniform('camera'),false,[co,si*f,-si*e,-si,co*f,-co*e,0,e,f])
  // Fit against the same fixed wall for every candidate so a change of sheet
  // cannot move the support. Reserve space for the seam legend and title.
  let lo=Infinity,hi=-Infinity
  for(const p of this.wall.points){
   const y=si*f*(p[0]-7)+co*f*(p[1]-7)+e*(p[2]-1)
   lo=Math.min(lo,y);hi=Math.max(hi,y)
  }
  hi+=.85
  gl.uniform2f(this.uniform('center'),0,(hi+lo)/2)
  const scale=this.zoom*Math.min(w/10.1,(h-54*d)*1.94/(hi-lo+1.8))
  gl.uniform2f(this.uniform('aspect'),scale/w,scale/h)
  const show=(i,color,opacity=1)=>{
   const item=this.items[i];gl.bindVertexArray(item.vao)
   gl.uniform4f(this.uniform('tone'),...color,opacity);gl.uniform1f(this.uniform('flatColor'),i>=2?1:0)
   gl.drawElements(gl.TRIANGLES,item.count,gl.UNSIGNED_INT,0)
  }
  if(this.mode!=='Patch'){show(0,[.68,.245,.30]);show(3,[1,.32,.64]);show(4,[.28,.82,1])}
  if(this.mode!=='Wall'&&this.alpha>0){show(1,[1,.72,.16],this.alpha);show(2,[1,.87,.48])}
 }
}

;
'use strict'
const $=s=>document.getElementById(s),on=(id,fn)=>$(id).onclick=fn,checked=id=>$(id).checked
const plus=(a,b,f=1)=>a.map((x,i)=>x+f*b[i]),sub=(a,b)=>plus(a,b,-1),mul=(a,f)=>a.map(x=>x*f)
const dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2],unit=a=>mul(a,1/(Math.hypot(...a)||1))
const cross=([a,b,c],[x,y,z])=>[b*z-c*y,c*x-a*z,a*y-b*x],clamp=(v,a,b)=>Math.max(a,Math.min(b,v))
const avg=a=>mul(a.reduce((s,q)=>plus(s,q),[0,0,0]),1/a.length)
const GRAD=[[49,86,184],[22,188,216],[132,221,160],[255,202,70],[248,77,37]]
const shade=t=>{let v=clamp(t,0,1)*4,k=Math.min(3,Math.floor(v));return plus(GRAD[k],sub(GRAD[k+1],GRAD[k]),v-k)}
const fixed=(x,n=1)=>Number(x).toFixed(n),num=x=>'#'+String(x).padStart(3,'0')
