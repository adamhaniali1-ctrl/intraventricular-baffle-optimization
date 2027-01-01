function surfaceData(bytes){
 const [n,m]=new Uint32Array(bytes,0,2)
 return {points:new Float32Array(bytes,8,n*6),tris:new Uint32Array(bytes,8+n*24,m)}
}
function meshOf(q){return surfaceData(Shape4.mesh(q))}
function makeExports(i){
 const r=routeGeometry(i),q=r.grid.map(v=>[...v,v[0]])
 return {patch:meshOf(q.map(v=>v.slice(0,33))),support:meshOf(q.map(v=>v.slice(32))),tunnel:meshOf(q),path:meshOf(Shape4.tube(r.centers,Math.max(.18,routes.length*.009),12)),vsd:meshOf(Shape4.tube(q[0],.25,12)),aorta:meshOf(Shape4.tube(q[48],.25,12))}
}
function toOBJ(mesh,name){
 const v=mesh.points,t=mesh.tris,lines=['# MRI RAS coordinates in mm. Derived from Pace et al., HVSMR-2.0 CC BY 4.0','o '+name]
 for(let j=0;j<v.length;j+=6)lines.push('v '+study.origin.map((o,k)=>(o+v[j+k]).toFixed(6)).join(' '))
 const id=n=>mesh.tris.length===48*64*6?Math.floor(n/65)*65+(n%65)%64+1:n+1
 for(let j=0;j<t.length;j+=3)lines.push('f '+[id(t[j]),id(t[j+1]),id(t[j+2])].join(' '))
 return lines.join('\n')+'\n'
}
function glbModel(i,parts){
 const doc={asset:{version:'2.0',generator:'Surgical Baffle Planner',copyright:'Adapted from Pace et al. HVSMR-2.0, CC BY 4.0 https://doi.org/10.6084/m9.figshare.c.7074755.v2'},scene:0,scenes:[{name:'Study '+key()+' / '+candidate(i),nodes:[]}],nodes:[],meshes:[],accessors:[],bufferViews:[],materials:[],buffers:[]}
 const data=[];let at=0
 function add(a,type,lo,hi){
  const view=doc.bufferViews.push({buffer:0,byteOffset:at,byteLength:a.byteLength,target:type==='VEC3'?34962:34963})-1
  data.push(a);at+=a.byteLength
  return doc.accessors.push({bufferView:view,componentType:type==='VEC3'?5126:5125,count:a.length/(type==='VEC3'?3:1),type,min:lo,max:hi})-1
 }
 function put(name,mesh,c,opacity=1){
  const n=mesh.points.length/6,pos=new Float32Array(n*3),norm=new Float32Array(n*3),lo=[Infinity,Infinity,Infinity],hi=lo.map(x=>-x)
  for(let j=0;j<n;j++){
   const v=mesh.points,k=6*j
   const co=[v[k]-heart.center[0],v[k+2]-heart.center[2],heart.center[1]-v[k+1]]
   const normal=unit([v[k+3],v[k+5],-v[k+4]])
   norm.set(Math.hypot(...normal)>.01?normal:[0,1,0],j*3)
   for(let l=0;l<3;l++){let a=pos[j*3+l]=Math.fround(.001*co[l]);lo[l]=Math.min(lo[l],a);hi[l]=Math.max(hi[l],a)}
  }
  const material=doc.materials.push({name,doubleSided:true,alphaMode:opacity<1?'BLEND':'OPAQUE',pbrMetallicRoughness:{baseColorFactor:[...c.map(x=>(x/255)**2.2),opacity],metallicFactor:0,roughnessFactor:.62}})-1
  const idx=doc.meshes.push({name,primitives:[{attributes:{POSITION:add(pos,'VEC3',lo,hi),NORMAL:add(norm,'VEC3')},indices:add(mesh.tris,'SCALAR'),material}]})-1
  doc.scenes[0].nodes.push(doc.nodes.push({name,mesh:idx})-1)
 }
 put('Patch · '+candidate(i),parts.patch,gold);put('Tunnel support',parts.support,slate,.66);put('Tunnel centerline',parts.path,white)
 put('VSD inlet',parts.vsd,pink);put('Aortic end',parts.aorta,coral)
 // A single translucent tissue material leaves the colored tunnel landmarks visible.
 const tissue=[191,86,82]
 for(const p of heart.pieces)put(study.layers.find(x=>x.id===p.id).name,p,tissue,.16)
 doc.buffers.push({byteLength:at})
 const json=new TextEncoder().encode(JSON.stringify(doc)),n=(json.length+3)&~3
 const file=new Uint8Array(28+n+at)
 new Uint32Array(file.buffer,0,5).set([0x46546c67,2,file.length,n,0x4e4f534a]);file.fill(32,20,20+n);file.set(json,20)
 new Uint32Array(file.buffer,20+n,2).set([at,0x004e4942])
 let cursor=28+n;for(const arr of data){file.set(new Uint8Array(arr.buffer,arr.byteOffset,arr.byteLength),cursor);cursor+=arr.byteLength}
 return file
}
function patchSolid(m){
 // Offset along the local surface normals, then close the four boundary strips.
 const pts=[],faces=[],boundary=new Map(),a=m.points,n=a.length/6
 for(let s of [.5,-.5])for(let j=0;j<a.length;j+=6)pts.push(plus(Array.from(a.slice(j,j+3)),Array.from(a.slice(j+3,j+6)),s))
 for(let j=0;j<m.tris.length;j+=3){
  const tri=Array.from(m.tris.slice(j,j+3));faces.push(tri,tri.map(k=>k+n).reverse())
  for(let l=0;l<3;l++){const b=tri[l],c=tri[(l+1)%3],k=Math.min(b,c)*n+Math.max(b,c);if(boundary.has(k))boundary.delete(k);else boundary.set(k,[b,c])}
 }
 for(const [b,c] of boundary.values())faces.push([c,b,b+n],[c,b+n,c+n])
 const buf=new ArrayBuffer(84+50*faces.length),d=new DataView(buf);d.setUint32(80,faces.length,true)
 let o=84;for(const t of faces){const [x,y,z]=t.map(j=>pts[j]);for(let v of [...unit(cross(sub(y,x),sub(z,x))),...x,...y,...z]){d.setFloat32(o,v,true);o+=4}o+=2}
 return buf
}
let exporting
on('exportSelected',()=>{
 const i=routeId();exporting={i,parts:makeExports(i),name:'Candidate-'+String(i+1).padStart(3,'0')}
 $('exportTitle').textContent=candidate(i);$('exportStudy').textContent='Study '+key()+(dual?' · View '+(slot?'B':'A'):'');$('exportDialog').showModal()
})
for(const [btn,file] of [['patchObj','patch'],['tunnelObj','tunnel']])on(btn,()=>save(exporting.name+'-'+file+'.obj',toOBJ(exporting.parts[file],exporting.name+'-'+file),'text/plain'))
on('patchStl',()=>save(exporting.name+'-patch-1mm.stl',patchSolid(exporting.parts.patch),'model/stl'))
on('glb',()=>save(exporting.name+'-heart.glb',glbModel(exporting.i,exporting.parts),'model/gltf-binary'))

