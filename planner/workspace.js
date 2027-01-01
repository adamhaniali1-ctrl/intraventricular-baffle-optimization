const offline=typeof embedded!=='undefined', tabs=[...document.querySelectorAll('nav button')]
const key=()=>$('study').value, startKey=new URLSearchParams(location.search).get('study')
if(['025','000','034','035'].includes(startKey))$('study').value=startKey
let serial=0,choice=0,runInfo,result,rows=[],wall,patch,req=0,renderMode=0,cache,prior=null
const dl=items=>'<dl>'+items.map(([a,b])=>'<dt>'+a+'</dt><dd>'+b+'</dd>').join('')+'</dl>'
function group(id,n){[...$(id).children].forEach((b,i)=>{b.classList.toggle('on',i===n);b.setAttribute('aria-pressed',i===n)})}
function bind(id,fn){[...$(id).children].forEach((b,i)=>b.onclick=()=>fn(i))}
async function compressed(id){
 if(!offline){const r=await fetch('/cases/'+id+'.gz');if(!r.ok)throw Error('Study file missing');return new Uint8Array(await r.arrayBuffer())}
 const bin=atob(embedded[id]),buf=new Uint8Array(bin.length)
 for(let i=0;i<bin.length;i++)buf[i]=bin.charCodeAt(i)
 return buf
}
async function unpack(id){
 const buf=await compressed(id)
 return new Uint8Array(await new Response(new Blob([buf]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer())
}
async function read(url,body){
 if(offline||url.endsWith('meta'))return JSON.parse(new TextDecoder().decode(await unpack(url)))
 const r=await fetch(url,body?{method:'POST',headers:{'Content-Type':'application/json','X-Planner':'2'},body:JSON.stringify(body)}:{})
 if(!r.ok)throw Error('Could not open analysis')
 return r.json()
}
function save(name,body,type='application/octet-stream',prefix=key()){
 const a=document.createElement('a'),url=URL.createObjectURL(new Blob([body],{type}))
 a.href=url;a.download='Study-'+prefix+'-'+name;a.click();setTimeout(()=>URL.revokeObjectURL(url),5000)
}
for(const [btn,file] of [['dlMask','labels'],['dlVsd','vsd']])on(btn,async()=>{const k=key();save(file+'.nii.gz',await compressed(k+file),'application/gzip',k)})
function refreshLayers(){
 for(let el of $('layers').children){
  const yes=selectedIds.has(+el.dataset.id)
  el.querySelector('input').checked=yes
  el.classList.toggle('solo',yes&&selectedIds.size===1)
  el.querySelector('button').textContent=yes&&selectedIds.size===1?'All':'Solo'
 }
 $('toggle').textContent=selectedIds.size===study.layers.length+(study.imported?0:1)?'Hide all':'Show all'
 if(renderMode===2&&heart.gl&&study.layers.length){
  const scan=scanPixels(study.vol,study.mask.map(x=>selectedIds.has(x)?255:0),study.shape)
  heart.volume.load(study,scan)
 }
 drawMRI();redraw()
}
function layers(){
 $('layers').replaceChildren()
 const all=()=>new Set([...study.layers.map(x=>x.id),...(study.imported?[]:[9])])
 selectedIds=all()
 for(const {id,name} of [...study.layers,...(study.imported?[]:[{id:9,name:'VSD'}])]){
  const el=document.createElement('div');el.className='layer';el.dataset.id=id
  el.innerHTML='<label><input type="checkbox" checked><i style="--c:'+css(id===9?pink:colors[id])+'"></i>'+name+(id===9?' <small>Saved mask</small>':'')+'</label><button aria-label="Isolate '+name+'">Solo</button>'
  el.querySelector('input').onchange=e=>{e.target.checked?selectedIds.add(id):selectedIds.delete(id);refreshLayers()}
  el.querySelector('button').onclick=()=>{
   selectedIds=selectedIds.size===1&&selectedIds.has(id)?all():new Set([id]);refreshLayers()
   if(id===9&&selectedIds.size===1)centerVsd()
  }
  $('layers').append(el)
 }
 on('toggle',()=>{selectedIds=selectedIds.size===study.layers.length+(study.imported?0:1)?new Set():all();refreshLayers()})
 $('area').innerHTML=dl([['Opening area',fixed(study.area)+' mm²'],['Maximum span',fixed(study.span)+' mm']])
 refreshLayers()
}
function fit(index=0){
 if(!study)return
 let front=unit([[.30,1,.16],[1,.1,.12],[.01,0,1],mul(study.basis[2],-1)][index])
 let up=index===3?study.basis[1]:index===2?[0,1,0]:[0,0,1]
 const right=unit(cross(up,front))
 cam={yaw:0,pitch:0,mag:1,dx:0,dy:0,front,right,up:cross(front,right),target:index===3?study.start:heart.center,span:index===3?study.span*2.6:heart.extent}
 redraw()
}
function redraw(){
 if(frame)return
 frame=requestAnimationFrame(()=>{
  frame=0
  if(!study||loading||!cam)return
  if(inHeart()){paintRoute();return}
  if(step>2)return
  const mode=step===1&&study.layers.length?0:renderMode,cut=checked('cut'),alpha=+$('opacity').value/100
  const pane={camera:cam,visible:[...selectedIds].filter(i=>i!==9),cut:-1,display:['labels','tissue','volume'][mode],reveal:false,threshold:44,absorption:83,light:94,mono:false,isolate:true}
  const plan={plane:cut?+$('depth').value*heart.extent/100:null,target:cam.target,span:cam.span,mid:study.start,alpha,through:checked('overlay')||mode===2,colors:selectedIds.has(9)?[checked('fillVsd')?pink:null,pink]:[],basis:basis()}
  heart.draw(pane,study,id=>colors[id],move,plan)
 })
}
function orient(i){resetPlanes();group('orientation',i);viewMode=i?'rim':'native';cursor=[...study.start];$('zoom').value=100;drawMRI()}
function centerVsd(){
 selectedIds.add(9);showMasks=true;$('labels').classList.add('on');refreshLayers()
 if(step===1){restoreSlices();orient(1)}
 $('cut').checked=true;$('depth').hidden=false;$('depth').value=0;$('overlay').checked=true;$('fillVsd').checked=true
 $('opacity').value=38;$('opacity').oninput();fit(3)
 if(step===2&&renderMode===2)render(0)
}
on('whole',()=>{$('cut').checked=false;$('depth').hidden=true;$('opacity').value=100;$('opacity').oninput();fit(0);if(step===1){restoreSlices();orient(0)}})
$('fillVsd').onchange=redraw
on('center',centerVsd);bind('orientation',orient);bind('angles',fit)
on('open3d',()=>{const big=$('model').classList.contains('large');restoreSlices();if(!big){$('images').classList.add('large');$('model').classList.add('large');$('open3d').textContent='Restore'}redraw();drawMRI()})
function render(i){
 renderMode=i;group('render',i);$('heartTitle').textContent=['3D heart','Tissue view','MRI volume'][i]
 $('overlay').disabled=i===2
 refreshLayers()
}
bind('render',render);$('render').lastElementChild.disabled=!heart.gl
on('labels',()=>{showMasks=!showMasks;$('labels').classList.toggle('on',showMasks);drawMRI()})
$('mask').oninput=()=>{$('maskval').textContent=$('mask').value+'%';drawMRI()}
for(const id of ['win','lev','zoom','crosshair'])$(id).oninput=drawMRI
on('resetImage',()=>{$('win').value=255;$('lev').value=128;drawMRI()})
$('opacity').oninput=()=>{$('opacityVal').textContent=$('opacity').value+'%';redraw()}
$('cut').onchange=()=>{$('depth').hidden=!checked('cut');redraw()}
$('overlay').onchange=$('depth').oninput=redraw
function rank(r){
 return r.rows.filter(x=>x.prediction).map(x=>{
  const t=r.tested.find(t=>t.source===x.source)
  const a=t?t.A.value:x.prediction[0],b=t?t.B.value:x.prediction[1]
  const group=(b<=r.cap?0:2)+(t?0:1)
  return {...x,a,b,group,test:t,meets:b<=r.cap}
 }).sort((x,y)=>x.group-y.group||x.a-y.a||x.b-y.b||x.source.localeCompare(y.source))
}
function notice(title,why='',back=false){
 $('notice').hidden=!title;$('reason').textContent=title;$('explain').textContent=why;$('back').hidden=!back
}
function list(){
 $('count').textContent=rows.length
 $('ordering').textContent=step===3?'Separate chamber simulations. IDs are local to this model.':'Separate chamber ranking'
 $('run').hidden=offline||step!==3
 $('list').innerHTML=rows.map((x,i)=>'<button data-n="'+i+'" aria-label="Candidate '+(i+1)+'"><span>'+candidate(i)+'</span>'+(step===4?'<small class="'+(x.meets?'within':'above')+'">'+(!x.meets?'Over limit':x.test?'Simulated':'Estimated')+'</small>':'')+'</button>').join('')
 for(let el of $('list').children)el.onclick=()=>pick(+el.dataset.n)
}
function mode(i){
 if(!sheet.gl&&i<3)i=4
 sheet.mode=$('modes').children[i].textContent;group('modes',i)
 $('section').hidden=i!==3;$('legend').hidden=i>=3;$('alphaLine').hidden=i>=2
 $('foot').textContent=i>=3?'Local chamber · Normalized dimensions':'Drag to rotate · Scroll to zoom · Local chamber model'
 sheet.draw()
}
bind('modes',mode);if(!sheet.gl)for(let i=0;i<3;i++)$('modes').children[i].disabled=true
$('slice').oninput=()=>{$('pos').textContent=Math.round(100*$('slice').value/112)+'%';sheet.draw()}
$('alpha').oninput=()=>{sheet.alpha=+$('alpha').value/100;sheet.draw()}
function detail(){
 const x=rows[choice];if(!x)return
 for(let b of $('list').children)b.classList.toggle('on',+b.dataset.n===choice)
 $('patchName').textContent=candidate(choice)
 const top=rows.findIndex(v=>v.source===result.choice)
 if(step===3){
  $('summary').innerHTML='<h2>'+candidate(choice)+'</h2><p>The gold patch separates the two pathways in a model of the local chamber.</p>'
  $('metrics').innerHTML='<h3>Geometry</h3>'+dl([['Pattern',x.pattern?'Flat':'—'],['Distortion ratio',fixed(x.K,3)],['Seam error',fixed(x.seam,3)]])+'<p>Use Section to see both pathways, or Pattern to see the flat outline.</p>'
 }else{
  $('summary').innerHTML='<h3>Simulation result</h3>'+(top<0?'<b>No selection</b>':result.review?'<b class="warn">Review needed</b><p>'+candidate(top)+' exceeded the pulmonary limit on repeat. No final selection.</p>':'<b>'+candidate(top)+'</b><p>Lowest tested aortic loss within the limit. Passed the repeat check.</p>')+dl([['Simulated',result.tested.length+' of '+rows.length],['Pulmonary limit',fixed(result.cap,5)],...(result.repeat?[['Repeat loss',fixed(result.repeat.B.value,5)]]:[])])
  $('metrics').innerHTML='<h3>'+candidate(choice)+'</h3><p>'+(x.test?'Simulation':'Model estimate')+' · '+(x.meets?'Within limit':'Over limit')+'</p>'+dl([['Aortic loss',fixed(x.a,5)],['Pulmonary loss',fixed(x.b,5)]])+'<p>Pressure losses in model units.</p>'
 }
}
async function pick(i){
 if(i<0||i>=rows.length)return
 const token=++req,x=rows[i];choice=i;detail();notice('')
 $('obj').disabled=$('svg').disabled=true
 sheet.clear();patch=null
 try{
  const data=cache.get(i)||await read('/api/pipeline/'+key()+'/'+runInfo.run+'/'+x.source)
  if(token!==req||inHeart())return
  if(data.source!==x.source)throw Error('Patch mismatch')
  cache.set(i,data);patch=data;sheet.load(wall,data)
  $('obj').disabled=$('svg').disabled=false
 }catch(e){if(token===req&&!inHeart())notice('Patch unavailable',e.message,true)}
}
async function analysis(recalc=false){
 const id=++serial;req++;const k=key(),url='/api/pipeline/'+k
 $('run').disabled=true;rows=[];choice=0;patch=wall=null;cache=new Map();sheet.clear();$('scores').hidden=true;list()
 if(step>=3&&!inHeart())notice(recalc?'Generating candidates…':'Loading candidates…')
 try{
  let info=await read(url,recalc?{}:undefined)
  while(['queued','running'].includes(info.state)){
   if(id!==serial)return
   if(step>=3&&!inHeart())notice(['Processing…','Reading MRI…','Generating candidates…','Ranking candidates…'][info.stage]||'Processing…')
   await new Promise(r=>setTimeout(r,900));if(id!==serial)return;info=await read(url)
  }
  if(id!==serial)return
  if(info.state!=='ready')throw Error('The local calculation could not finish. Check the configured Python environment.')
  const base=url+'/'+info.run+'/',r=await read(base+'result')
  const w=r.rows.some(x=>x.prediction)?await read(base+'wall'):null
  if(id!==serial)return
  prior={k,info,r,w};applyResult(prior)
 }catch(e){
  if(id!==serial)return
  if(prior?.k===k){applyResult(prior);$('ordering').textContent='Run failed. Showing the previous result.'}
  else if(step>=3&&!inHeart())notice('No completed run',e.message,true)
 }finally{if(id===serial)$('run').disabled=false}
}
function applyResult(obj){
 runInfo=obj.info;result=obj.r;wall=obj.w;rows=rank(result);choice=0
 if(step>=3&&!inHeart())showPlan()
}
function showPlan(){
 if(inHeart()){showRoutes();return}
 list();$('scores').hidden=!rows.length
 if(!rows.length){$('foot').textContent='Study '+key();notice($('run').disabled&&!result?'Loading candidates…':'No qualifying candidates',result?.flags?.length?'The opening extends beyond the modeled chamber. No patch was ranked.':'',true);return}
 notice('');mode([...$('modes').children].findIndex(b=>b.textContent===sheet.mode))
 if(patch){detail();sheet.draw()}else pick(choice)
}
on('run',()=>{result=null;analysis(true)})
on('obj',()=>{if(patch)save('Local-Candidate-'+String(choice+1).padStart(3,'0')+'.obj','# Normalized model coordinates, no anatomical registration.\n# Adapted from Pace et al. HVSMR-2.0 CC BY 4.0\n'+patch.points.map(p=>'v '+p.join(' ')).join('\n')+'\n'+patch.faces.map(t=>'f '+t.map(i=>i+1).join(' ')).join('\n'),'text/plain')})
on('svg',()=>{if(!patch)return;const p=patch.flat,x=p.map(t=>t[0]),y=p.map(t=>t[1]),l=Math.min(...x),b=Math.min(...y)
 save('Local-Candidate-'+String(choice+1).padStart(3,'0')+'.svg','<svg xmlns="http://www.w3.org/2000/svg" viewBox="'+[l-.5,b-.5,Math.max(...x)-l+1,Math.max(...y)-b+1].join(' ')+'"><title>Normalized outline · Adapted from Pace et al. HVSMR-2.0 CC BY 4.0</title><polygon fill="none" stroke="black" stroke-width=".03" points="'+p.map(t=>t.join(',')).join(' ')+'"/></svg>','image/svg+xml')})
on('csv',()=>save('Local-Ranking.csv',['Candidate,Source,Aortic loss (model),Pulmonary loss (model),Pulmonary limit,Within limit,Repeat pulmonary loss,Status',...rows.map((x,i)=>[candidate(i),x.test?'Simulation':'Estimate',x.a,x.b,result.cap,x.meets,x.source===result.choice?result.repeat?.B.value:'',x.source===result.choice?(result.review?'Repeat failed':'Selected'):''].join(','))].join('\n'),'text/csv'))
function goto(n){
 if(loading||study?.imported&&n>=3)return
 $('next').hidden=study.imported&&n===2
 const old=step;stopScan();document.body.classList.remove('expanded');$('expandPlan').textContent='Expand';step=n;
 document.body.classList.toggle('routes',inHeart())
 $('second').hidden=!inHeart()||!dual
 if(old>2&&n<3&&!study.imported){attach(heart);fit(0)}
 if(old<3&&inHeart())routeFit(0)
 document.body.dataset.step=n;document.body.classList.toggle('plan',n>=3)
 tabs.forEach((b,i)=>{b.classList.toggle('on',i===step-1);if(i===step-1)b.setAttribute('aria-current','step');else b.removeAttribute('aria-current')})
 $('next').textContent=n<4?tabs[n].lastChild.textContent+'  →':'Back to MRI'
 $('rail').scrollTop=0;restoreSlices();notice('')
 if(innerWidth<=790)window.scrollTo(0,0)
 if(n<3){
  $('foot').textContent=n===1?'Scroll to move through slices · Shift + scroll to zoom':'Drag to rotate · Scroll to zoom · Shift + drag to pan'
  $('heartTitle').textContent=n===1?(study.imported&&!study.layers.length?'MRI volume':'3D heart'):['3D heart','Tissue view','MRI volume'][renderMode]
  if(old>2)fit();if(n===1)setTool(tool)
  drawMRI();redraw()
 }else{
  showPlan()
  if(!inHeart()&&rows.length&&innerWidth>790)$('list').children[choice]?.scrollIntoView({block:'nearest'})
 }
}
tabs.forEach((b,i)=>b.onclick=()=>goto(i+1));on('next',()=>goto(step%4+1));on('back',()=>{goto(1);centerVsd()})
on('fit',()=>{
 if(inHeart()){routeFit(0);$('routeOpacity').value=21;$('routeOpacity').oninput();$('reveal').checked=false;$('through').checked=true;redraw();return}
 if(step>=3){sheet.alpha=.84;$('alpha').value=84;$('slice').value=56;$('pos').textContent='50%';sheet.reset()}
 else{fit();restoreSlices();$('whole').click();if(step===1){orient(0);$('resetImage').click()}else{$('cut').checked=false;$('depth').hidden=true;$('opacity').value=100;$('opacity').oninput()}}
})
document.addEventListener('keydown',e=>{
 if(e.key==='Escape'){clearMeasure();if(document.body.classList.contains('expanded'))$('expandPlan').click();restoreSlices();drawMRI();redraw()}
 if(inHeart()){routeKeys(e);return}
 if(loading||step<3||!rows.length||e.target.matches('input,select'))return
 if(['ArrowDown','ArrowUp'].includes(e.key)){e.preventDefault();pick(choice+(e.key==='ArrowUp'?-1:1));$('list').children[choice]?.scrollIntoView({block:'nearest'})}
})
let opening=0
async function load(){
 if(key()==='imported'){displayImport();return}
 importMode(false);const k=key(),seq=++opening;serial++;req++;loading=true;prior=null;result=null
 $('busy').hidden=false;$('busy').textContent='Opening study '+k+'…'
 try{
  const [m,v,labels,mesh,routeData,vsd]=await Promise.all([read(k+'meta'),unpack(k+'volume'),unpack(k+'labels'),unpack(k+'mesh'),unpack(k+'routes'),unpack(k+'vsd')])
  if(seq!==opening)return
  const offset=new DataView(labels.buffer).getFloat32(108,true)
  if(v.length!==m.shape.reduce((a,b)=>a*b)||labels.length-offset!==v.length)throw Error('Mismatched MRI grid')
  const vsdOffset=new DataView(vsd.buffer,vsd.byteOffset).getFloat32(108,true)
  if(vsd.length-vsdOffset!==v.length)throw Error('Mismatched VSD grid')
  study={...m,vol:v,mask:labels.subarray(offset),vsdMask:vsd.subarray(vsdOffset),cardiac:true}
  heart.load({geometry:mesh.buffer,signal:v,occupancy:study.mask,scan:scanPixels(v,study.mask.map(i=>i?255:0),m.shape)},study)
  resetRoutes(routeData,mesh);attach(heart);renderMode=0;layers();fit();orient(0);group('render',0)
  showMasks=true;$('labels').classList.add('on');$('cut').checked=false;$('depth').hidden=true;$('opacity').value=100;$('opacity').oninput();$('overlay').disabled=false
  $('mask').oninput();$('resetImage').click();sheet.clear();sheet.reset();sheet.mode='Joined';sheet.alpha=.84;$('alpha').value=84;$('slice').value=56;$('pos').textContent='50%'
  loading=false;$('busy').hidden=true;analysis();if(inHeart())routeFit(0);goto(step)
 }catch(e){$('busy').textContent=e.message;const b=document.createElement('button');b.textContent='Retry';b.onclick=load;$('busy').append(b);console.error(e)}
}
$('study').onchange=load
