"use strict";
// All world-space lengths in mm. Independent of the mesh program.
const CTA46 = {
  id: "cta",
  title: "CTA Cardio",
  source: "3D Slicer · CT reference",
  cta: true,
  known: false,
  shape: [252, 164, 131],
  spacing: [0.933594, 0.933594, 1.25],
  center: [118, 76, 64],
  layers: [],
  window: [-180, 720],
  minimum: -1024,
  maximum: 3532,
  resampled: false,
  affine: [
    [0.933594, 0, 0, 238.533267 - 401 * 0.933594],
    [0, 0.933594, 0, 238.533267 - 337 * 0.933594],
    [0, 0, 1.25, -33.75],
    [0, 0, 0, 1],
  ],
};
const quad46 = `#version 300 es
void main(){
 vec2 p=vec2(gl_VertexID==1?3.:-1.,gl_VertexID==2?3.:-1.);
 gl_Position=vec4(p,0.,1.);
}`;
const ray46 = `#version 300 es
precision highp float;
precision highp sampler3D;
uniform sampler3D scan;
uniform vec3 R,D,F,center,span,spacing;
uniform vec4 section,aperture;
uniform vec2 focus;
uniform float density,level,width,pitch,depthScale,scale,brightness;
uniform bool isolate,quick,mono,cinematic;
uniform float slab;
out vec4 color;

bool cut(vec3 p){
 if(dot(section.xyz,p)>section.w||(slab>0.&&section.w-dot(section.xyz,p)>slab))return true;
 if(aperture.w>0.){
  vec3 u=p-aperture.xyz;
  float z=dot(u,F);
  if(z>-.48*aperture.w&&dot(u,u)-z*z<aperture.w*aperture.w)return true;
 }
 return false;
}
vec2 dataAt(vec3 p){
 return textureLod(scan,(p+.5*spacing)/span,0.).rg;
}
float field(vec3 p){
 vec2 n=dataAt(p);
 return isolate?n.r*n.g:n.r;
}
float occ(vec3 p){
 if(cut(p)||any(lessThan(p,vec3(0)))||any(greaterThan(p,span)))return 0.;
 return smoothstep(level,level+width*.65,field(p));
}
vec3 grad(vec3 p,float stepMM){
 vec3 t=vec3(stepMM,0.,0.);
 return vec3(field(p+t)-field(p-t),field(p+t.yxz)-field(p-t.yxz),field(p+t.yzx)-field(p-t.yzx));
}
void main(){
 vec2 px=(gl_FragCoord.xy-focus)*scale;
 vec3 o=center+R*px.x-D*px.y;
 vec3 invF=1./mix(F,vec3(1e-6),lessThan(abs(F),vec3(1e-6)));
 vec3 near=(-o)*invF,far=(span-spacing-o)*invF;
 vec3 a=min(near,far),b=max(near,far);
 float end=max(a.x,max(a.y,a.z)),start=min(b.x,min(b.y,b.z));
 if(end>=start||density<.001)discard;
 float stop=1.,hit=0.;
 float unit=clamp(spacing.x*.92,.48,1.05);
 vec3 light=normalize(-.64*R-.84*D+.82*F);
 vec3 rimL=normalize(.88*R-.1*F-.25*D);
 vec3 shade=vec3(0),shine=vec3(0),normalSum=vec3(0);
 float peak=0.,best=0.;
 float dt=pitch;
 for(int i=0;i<1024;i++){
  float z=start-(float(i)+.5)*dt;
  if(z<end||stop<.012)break;
  vec3 p=o+z*F;
  if(cut(p))continue;
  vec2 s=dataAt(p);
  if(s.r<=level||(isolate&&s.g<=.008))continue;
  float q=clamp((s.r-level)/width,0.,1.);
  float amt=q*q*(isolate?s.g:1.);
  float w=stop*(1.-exp(-density*dt*amt));
  if(stop>.72)hit=z;
  stop-=w;

  if(w>peak){peak=w;best=z;}
  if(w<.0002)continue;
  // Accumulate lighting at the contributing sample, before compositing.
  vec3 g=-grad(p,unit*.62);
  if(!quick)g-=.16*grad(p,unit*1.55);
  if(any(notEqual(section.xyz,vec3(0)))&&abs(dot(section.xyz,p)-section.w)<1.25*unit)g=section.xyz;
  else if(slab>0.&&abs(section.w-dot(section.xyz,p)-slab)<1.25*unit)g=-section.xyz;
  vec3 n=normalize(g+F*.012);
  float diffuse=max(0.,dot(n,light));
  float spec=pow(max(0.,dot(n,normalize(F+light))),21.);
  float edge=pow(max(0.,dot(n,rimL)),3.);
  float t=smoothstep(.03,1.,q);
  vec3 base=mix(vec3(.45,.238,.154),vec3(.78,.585,.44),t);
  if(cinematic){
   base=mix(vec3(.39,.12,.075),vec3(.75,.395,.241),smoothstep(.04,.64,q));
   base=mix(base,vec3(.835,.661,.477),smoothstep(.58,1.,q));
  }
  if(mono)base=vec3(.36+.54*t);
  shade+=w*base*(.285+.1*max(0.,dot(F,n))+.18*edge);
  shine+=w*(base*(.13+.79*diffuse)+.2*spec);
  normalSum+=w*n;
 }
 float alpha=1.-stop;
 if(alpha<.008)discard;
 float z=mix(hit,best,.3);
 vec3 p=o+z*F;
 vec3 N=normalize(normalSum+F*.001);
 float ao=0.,shadow=0.;
 if(!quick){
  vec3 base=p+unit*(N*1.25+F*1.6);
  vec3 T=normalize(cross(N,abs(N.x)>.7?vec3(0,1,0):vec3(1,0,0)));
  vec3 B=cross(N,T);
  for(int j=0;j<14;j++){
   float k=float(j),theta=k*2.39996;
   float r=unit*(1.8+1.15*k);
   shadow=max(shadow,(1.-.048*k)*occ(base+light*unit*(2.+k*(.65+.22*k))));
   ao+=occ(base+r*(T*cos(theta)+B*sin(theta)+N*.55))*.07142857;
  }
 }
 vec3 c=shade+shine*(1.-.79*shadow);
 c*=(1.-.88*ao)*clamp(.91+.48*z/depthScale,.64,1.12);
if(cinematic){
  // A second, wide area key and four short visibility probes soften shadows
  // at side branches. Sample only once at the front of each visible ray.
  float soft=0.,contact=0.;
  vec3 T=normalize(cross(N,abs(N.x)>.7?vec3(0.,1.,0.):vec3(1.,0.,0.)));
  vec3 B=cross(N,T);
  vec3 root=p+unit*(N*.94+F*1.25);
  if(!quick)for(int j=0;j<5;j++){
    float k=float(j);
    vec3 side=T*cos(k*2.4)+B*sin(k*2.4);
    vec3 dir=normalize(light+.36*side);
    float sky=0.;
    for(int a=1;a<=7;a++){
     float t=float(a);
     sky+=occ(root+dir*unit*(1.+t*t*.88));
    }
    soft+=.2*(1.-exp(-.48*sky));
    contact+=.2*occ(root+unit*(side*3.+N*.65));
  }
  float rim=pow(1.-max(0.,dot(N,F)),2.0);
  float visibility=clamp(1.-.55*ao-.25*contact,.22,1.);
  float shadowing=clamp(.28*shadow+.72*soft,0.,1.);
  float rel=z/depthScale;
  vec3 warm=mono?vec3(1.):vec3(1.06,.965,.90);
  vec3 bounce=mono?vec3(.11):vec3(.17,.062,.035);
  c=shade*(.91+visibility*.15)+shine*warm*(1.-.89*shadowing);
  c+=alpha*(bounce*(.20+shadowing*.42)+vec3(.17,.185,.2)*rim*max(0.,dot(N,rimL)));
  c*=visibility*clamp(.91+.66*rel,.48,1.14);
  c=pow(max(vec3(0.),c),vec3(.94));
  if(mono)c=vec3(dot(c,vec3(.299,.587,.114)));
 }
 gl_FragDepth=clamp(.5-hit/(depthScale*4.),0.,.99999);
 color=vec4(c*brightness+vec3(.012,.016,.022)*stop,1.);
}`;
class ScanVolume {
  constructor(gl) {
    this.gl = gl;
    const prog = (this.prog = gl.createProgram());
    for (const [kind, src] of [
      [gl.VERTEX_SHADER, quad46],
      [gl.FRAGMENT_SHADER, ray46],
    ]) {
      const shader = gl.createShader(kind);
      gl.shaderSource(shader, src);
      gl.compileShader(shader);
      if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS))
        throw Error(gl.getShaderInfoLog(shader));
      gl.attachShader(prog, shader);
      gl.deleteShader(shader);
    }
    gl.linkProgram(prog);
    if (!gl.getProgramParameter(prog, gl.LINK_STATUS))
      throw Error(gl.getProgramInfoLog(prog));
    const keys =
      "scan R D F center span spacing section aperture focus density level width pitch depthScale scale brightness isolate quick mono cinematic slab";
    this.u = Object.fromEntries(
      keys.split(" ").map((n) => [n, gl.getUniformLocation(prog, n)]),
    );
    gl.activeTexture(gl.TEXTURE3);
    gl.bindTexture(gl.TEXTURE_3D, gl.createTexture());
    for (const name of [gl.TEXTURE_MIN_FILTER, gl.TEXTURE_MAG_FILTER])
      gl.texParameteri(gl.TEXTURE_3D, name, gl.LINEAR);
    for (const coord of [
      gl.TEXTURE_WRAP_S,
      gl.TEXTURE_WRAP_T,
      gl.TEXTURE_WRAP_R,
    ])
      gl.texParameteri(gl.TEXTURE_3D, coord, gl.CLAMP_TO_EDGE);
    gl.activeTexture(gl.TEXTURE0);
  }
  load(meta, buf) {
    const gl = this.gl;
    gl.activeTexture(gl.TEXTURE3);
    gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
    gl.texImage3D(
      gl.TEXTURE_3D,
      0,
      gl.RG8,
      ...meta.shape,
      0,
      gl.RG,
      gl.UNSIGNED_BYTE,
      buf,
    );
    gl.activeTexture(gl.TEXTURE0);
  }
  draw(
    s,
    m,
    quick,
    center,
    right,
    down,
    front,
    w,
    h,
    pixels,
    dx,
    dy,
    depth,
    section,
    aperture,
    alpha,
  ) {
    const gl = this.gl,
      u = this.u;
    gl.useProgram(this.prog);
    gl.bindVertexArray(null);
    gl.uniform1i(u.scan, 3);
    gl.uniform1i(u.cinematic, s.engine65 !== "classic");
    gl.uniform1f(u.slab, s.cut >= 0 && s.slab65 ? s.slab65 : 0);
    gl.uniform3fv(u.center, center);
    gl.uniform3fv(u.R, right);
    gl.uniform3fv(u.D, down);
    gl.uniform3fv(u.F, front);
    gl.uniform3fv(
      u.span,
      m.spacing.map((x, i) => x * m.shape[i]),
    );
    gl.uniform3fv(u.spacing, m.spacing);
    gl.uniform2f(u.focus, w / 2 + dx, h / 2 - dy);
    gl.uniform1f(u.scale, 1 / pixels);
    gl.uniform4fv(u.section, section);
    gl.uniform4fv(u.aperture, aperture);
    gl.uniform1f(u.depthScale, depth);
    gl.uniform1f(
      u.pitch,
      (quick ? 1.12 : s.engine65 === "classic" ? 0.39 : 0.32) *
        Math.max(0.58, Math.min(...m.spacing)),
    );
    gl.uniform1f(u.level, s.threshold / 100);
    gl.uniform1f(u.width, m.cta ? 0.24 : 0.25);
    gl.uniform1f(u.density, (s.absorption / 27) * alpha);
    gl.uniform1f(u.brightness, s.light / 100);
    gl.uniform1i(u.mono, s.mono);
    gl.uniform1i(u.isolate, s.isolate);
    gl.uniform1i(u.quick, quick);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }
}
function scanPixels(signal, mask, shape) {
  const n = signal.length,
    data = new Uint8Array(2 * n);
  // A small separable low-pass filter for the display volume, never for MPR.
  let src = signal,
    tmp = new Uint8Array(n),
    stride = 1;
  for (const len of shape) {
    for (let i = 0; i < n; i++) {
      const j = Math.floor(i / stride) % len;
      tmp[i] =
        (src[i] * 4 +
          src[j ? i - stride : i] +
          src[j + 1 < len ? i + stride : i] +
          3) /
        6;
    }
    stride *= len;
    const swap = src;
    src = tmp;
    tmp = swap === signal ? new Uint8Array(n) : swap;
  }
  for (let i = 0; i < n; i++) {
    data[2 * i] = 0.66 * signal[i] + 0.34 * src[i] + 0.5;
    data[2 * i + 1] = mask ? mask[i] : 255;
  }
  return data;
}

("use strict");
// Points are millimetres from the first RAS voxel. The world origin is added
// only for coordinate readout. The model and MPR share the same grid.
class Heart {
  constructor(canvas) {
    this.canvas = canvas;
    this.pieces = [];
    this.patch = [];
    this.labels = null;
    this.hasScan = false;
    this.gl = canvas.getContext("webgl2", { antialias: true, alpha: false });
    if (this.gl) this.prepare();
  }
  prepare() {
    const gl = this.gl;
    const program = gl.createProgram();
    for (const [type, src] of [
      [
        gl.VERTEX_SHADER,
        `#version 300 es
   layout(location=0) in vec3 pos;
   layout(location=1) in vec3 nor;
   uniform vec3 rightV,downV,front,center,scale;
   uniform vec2 offset;
   layout(location=2) in vec3 surfaceColor;
   out vec3 diffuseColor;
   out vec3 normal;
   out vec3 loc;
   void main(){
    vec3 p=pos-center;
    loc=pos;
    diffuseColor=surfaceColor;
    normal=vec3(dot(nor,rightV),dot(nor,downV),dot(nor,front));
    vec3 q=vec3(dot(p,rightV),-dot(p,downV),-dot(p,front));
    gl_Position=vec4(q*scale+vec3(offset,0.),1.);
   }`,
      ],
      [
        gl.FRAGMENT_SHADER,
        `#version 300 es
precision highp float;
   precision highp sampler3D;
   in vec3 diffuseColor;
   in vec3 normal;
   in vec3 loc;
   uniform vec3 rgb,rightV,downV,front,gridExtent,halfVoxel;
   uniform float opacity,tissue,anatomy,reach,depthBias;
   uniform vec4 section,aperture;
   uniform sampler3D volume,grain,signalMRI;
   out vec4 pixel;
   bool removed(vec3 p){
    if(dot(section.xyz,p)>section.w)return true;
    vec3 u=p-aperture.xyz;
    float z=dot(u,front);
    return aperture.w>0. && z>-.45*aperture.w && dot(u,u)-z*z<aperture.w*aperture.w;
   }
   float sampleAt(vec3 p){
    vec3 t=(p+halfVoxel)/gridExtent;
    if(removed(p)||any(lessThan(t,vec3(0)))||any(greaterThan(t,vec3(1))))return 0.;
    return texture(volume,t).r;
   }
   float noiseAt(vec3 p){return texture(grain,p/48.).r-.5;}
   void main(){
    if(anatomy>.5 && removed(loc))discard;
    vec3 n=normalize(normal);
    bool inside=n.z<0.;
    // In the sectional view, opposing blood-pool surfaces can be coincident.
    // Prefer the interior face within one voxel, without moving the mesh.
    gl_FragDepth=gl_FragCoord.z-((inside&&anatomy>.5)?depthBias:0.);
    if(inside)n=-n;
    vec3 L=normalize(vec3(-.51,-.73,.72));
    float edge=pow(clamp(1.-n.z,0.,1.),2.5);
    vec3 c=rgb;
    float shine=1.,shadow=0.,ao=0.;
    if(tissue>.5){
     vec3 p=loc/reach;
     float blot=noiseAt(p*.48),grain0=noiseAt(p*4.);
     float detail=noiseAt(p*1.55);
     vec3 strand=vec3(.28*p.x+.11*p.z,p.y*1.7,p.z*4.9-1.38*p.x+1.15*blot);
     float scan=texture(signalMRI,(loc+halfVoxel)/gridExtent).r;
     float fibre=noiseAt(strand);
     c*=1.+.072*blot+.055*detail+.12*grain0+.13*fibre+.26*(scan-.5);
     c+=vec3(.08,.052,.015)*detail;
     n=normalize(n+vec3(fibre*.108+grain0*.08,detail*.08+grain0*.10,0.));
     shine=.7+.5*blot+.65*grain0;
    }
    if(anatomy>.5 && opacity>.98 && !inside){
     vec3 N=n.x*rightV+n.y*downV+n.z*front;
     vec3 light=L.x*rightV+L.y*downV+L.z*front;
     vec3 b=loc+N*reach*1.35;
     for(int j=0;j<7;j++){
      float k=float(j);
      shadow=max(shadow,(1.-.095*k)*sampleAt(b+light*reach*(1.+k*(1.+.43*k))));
     }
     vec3 t=normalize(cross(N,abs(N.z)<.8?vec3(0,0,1):vec3(1,0,0)));
     vec3 v=cross(N,t);
     for(int j=0;j<10;j++){
      float k=float(j),a=k*2.39996;
      vec3 ray=cos(a)*t+sin(a)*v;
      ao+=.1*sampleAt(b+reach*(2.+k*1.26)*(ray+.43*N));
     }
    }
    float diffuse=max(0.,dot(n,L));
    float spec=max(0.,dot(n,normalize(L+vec3(0,0,1))));
    if(tissue>.5){
     float key=clamp(.18+.82*dot(n,L),0.,1.)*(1.-.78*shadow);
     float rim=pow(max(0.,dot(n,normalize(vec3(.88,-.22,-.17)))),2.);
     vec3 warm=vec3(1.06,1.,.94);
     vec3 fill=vec3(.28,.234,.24)+vec3(.12,.09,.09)*n.z;
     c=c*(fill+.86*warm*key)+vec3(.19,.105,.075)*rim
       +(.065*pow(spec,10.)+.24*pow(spec,76.))*warm*shine*(1.-shadow)
       +vec3(.11,.075,.064)*edge;
     c*=1.-.77*ao;
    }else{
     c=(rgb*(.39+.67*diffuse*(1.-.57*shadow)+.11*n.z)+.19*pow(spec,26.)+.12*edge)*(1.-.58*ao);
    }
    if(anatomy<.5){
     float gleam=pow(spec,48.);
     c=rgb*(.44+.58*diffuse+.13*n.z)+vec3(.34,.32,.28)*gleam+vec3(.21,.2,.16)*edge;
     if(inside)c=mix(c,rgb*.65,.37);
    }else if(inside)c*=.63;
    if(anatomy>.5&&aperture.w>0.){
     vec3 a=loc-aperture.xyz;
     float z=dot(a,front),r=length(a-z*front);
     if(z>-.45*aperture.w&&r>=aperture.w){
      float mm=(r-aperture.w)/reach;
      c=mix(c,vec3(.91,.56,.36),.50*(1.-smoothstep(.12,.5,mm)));
      c*=1.-.15*exp(-pow(abs(mm-.72)*1.75,2.));
     }
    }
    if(diffuseColor.r>0.)c=diffuseColor*(.62+.36*diffuse+.1*n.z)+vec3(.12*edge);
    pixel=vec4(c,opacity<.999?min(.93,opacity*(.8+1.75*edge)):1.);
   }
`,
      ],
    ]) {
      const sh = gl.createShader(type);
      gl.shaderSource(sh, src);
      gl.compileShader(sh);
      if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS))
        throw Error(gl.getShaderInfoLog(sh));
      gl.attachShader(program, sh);
      gl.deleteShader(sh);
    }
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS))
      throw Error("Model shader unavailable.");
    this.program = program;
    gl.useProgram(program);
    this.uni = Object.fromEntries(
      "rightV downV front center scale rgb opacity section offset tissue anatomy reach depthBias volume grain signalMRI aperture gridExtent halfVoxel"
        .split(" ")
        .map((n) => [n, gl.getUniformLocation(program, n)]),
    );
    gl.uniform1i(this.uni.volume, 0);
    gl.uniform1i(this.uni.grain, 1);
    gl.uniform1i(this.uni.signalMRI, 2);
    gl.activeTexture(gl.TEXTURE2);
    gl.bindTexture(gl.TEXTURE_3D, gl.createTexture());
    gl.texParameteri(gl.TEXTURE_3D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    for (const coord of [
      gl.TEXTURE_WRAP_S,
      gl.TEXTURE_WRAP_T,
      gl.TEXTURE_WRAP_R,
    ])
      gl.texParameteri(gl.TEXTURE_3D, coord, gl.CLAMP_TO_EDGE);
    gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
    this.grid = gl.createTexture();
    gl.activeTexture(gl.TEXTURE1);
    gl.bindTexture(gl.TEXTURE_3D, gl.createTexture());
    gl.texParameteri(gl.TEXTURE_3D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    let seed = 10921;
    const noise = Uint8Array.from(
      { length: 48 ** 3 },
      () => (seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) >>> 24,
    );
    gl.texImage3D(
      gl.TEXTURE_3D,
      0,
      gl.R8,
      48,
      48,
      48,
      0,
      gl.RED,
      gl.UNSIGNED_BYTE,
      noise,
    );
    gl.activeTexture(gl.TEXTURE0);
    gl.bindTexture(gl.TEXTURE_3D, this.grid);
    gl.texParameteri(gl.TEXTURE_3D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    for (const coord of [
      gl.TEXTURE_WRAP_S,
      gl.TEXTURE_WRAP_T,
      gl.TEXTURE_WRAP_R,
    ])
      gl.texParameteri(gl.TEXTURE_3D, coord, gl.CLAMP_TO_EDGE);
    gl.clearColor(0.018, 0.026, 0.038, 1);
    gl.enable(gl.DEPTH_TEST);
  }
  clear() {
    const gl = this.gl;
    if (gl)
      for (const p of [...this.pieces, ...this.patch]) {
        if (p.tint) gl.deleteBuffer(p.tint);
        gl.deleteBuffer(p.v);
        gl.deleteBuffer(p.e);
        gl.deleteVertexArray(p.vao);
      }
    this.pieces = [];
    this.patch = [];
    this.labels = null;
    this.hasScan = false;
  }
  releasePatch() {
    const gl = this.gl;
    if (gl)
      for (const p of this.patch) {
        if (p.tint) gl.deleteBuffer(p.tint);
        gl.deleteBuffer(p.v);
        gl.deleteBuffer(p.e);
        gl.deleteVertexArray(p.vao);
      }
    this.patch = [];
  }
  occupancy(meta, visible) {
    const gl = this.gl,
      ids = visible.map((p) => p.id),
      key = ids.join(",");
    if (key === this.occKey) return;
    this.occKey = key;
    const table = new Uint8Array(256);
    for (const i of ids) table[i] = 255;
    const data = this.labels,
      bytes = new Uint8Array(data.length);
    for (let j = 0; j < data.length; j++) bytes[j] = table[data[j]];
    gl.texImage3D(
      gl.TEXTURE_3D,
      0,
      gl.R8,
      ...meta.shape,
      0,
      gl.RED,
      gl.UNSIGNED_BYTE,
      bytes,
    );
  }
  load(buf, meta, extra = false) {
    if (extra) this.releasePatch();
    else this.clear();
    if (!extra) {
      this.occKey = null;
      this.labels = buf.occupancy;
      this.hasScan = !!buf.scan && !!this.gl;
      if (this.hasScan) {
        if (!this.volume) this.volume = new ScanVolume(this.gl);
        this.volume.load(meta, buf.scan);
      }
      if (this.gl) {
        const gl = this.gl;
        gl.activeTexture(gl.TEXTURE2);
        gl.texImage3D(
          gl.TEXTURE_3D,
          0,
          gl.R8,
          ...meta.shape,
          0,
          gl.RED,
          gl.UNSIGNED_BYTE,
          buf.signal,
        );
        gl.activeTexture(gl.TEXTURE0);
      }
      buf = buf.geometry;
      if (meta.known) meta = { ...meta, layers: [...meta.layers, { id: 9 }] };
    }
    let off = 0,
      lo = [Infinity, Infinity, Infinity],
      hi = [-Infinity, -Infinity, -Infinity];
    for (const layer of meta.layers) {
      const [nv, ne] = new Uint32Array(buf, off, 2);
      off += 8;
      const points = new Float32Array(buf, off, 6 * nv);
      off += nv * 24;
      const tris = new Uint32Array(buf, off, ne);
      off += ne * 4;
      const p = { points, tris, id: layer.id };
      for (let i = 0; i < points.length; i += 6)
        for (let j = 0; j < 3; j++) {
          lo[j] = Math.min(lo[j], points[i + j]);
          hi[j] = Math.max(hi[j], points[i + j]);
        }
      const gl = this.gl;
      if (gl) {
        p.vao = gl.createVertexArray();
        gl.bindVertexArray(p.vao);
        p.v = gl.createBuffer();
        gl.bindBuffer(gl.ARRAY_BUFFER, p.v);
        gl.bufferData(gl.ARRAY_BUFFER, points, gl.STATIC_DRAW);
        for (let i = 0; i < 2; i++) {
          gl.enableVertexAttribArray(i);
          gl.vertexAttribPointer(i, 3, gl.FLOAT, false, 24, i * 12);
        }
        p.e = gl.createBuffer();
        gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, p.e);
        gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, tris, gl.STATIC_DRAW);
      } else p.projected = new Float32Array(nv * 4);
      (extra ? this.patch : this.pieces).push(p);
    }
    if (extra) return;
    if (!this.pieces.length) {
      this.center = meta.center.map((x, k) => x * meta.spacing[k]);
      this.extent = meta.detail65
        ? 78
        : meta.cta
          ? 161
          : Math.max(...meta.spacing.map((x, k) => x * meta.shape[k]));
      return;
    }
    this.center = lo.map((n, i) => (n + hi[i]) / 2);
    this.extent = Math.max(...lo.map((n, i) => hi[i] - n));
  }
  draw(state, meta, colors, moving, plan = null) {
    const ray = this.hasScan && state.display === "volume";
    if (!this.pieces.length && !ray) return;
    const c = this.canvas,
      gl = this.gl;
    const ratio = ray
      ? moving
        ? 0.53
        : Math.min(devicePixelRatio, 1.5, 1370 / Math.max(1, c.clientWidth))
      : gl
        ? Math.min(devicePixelRatio, 2)
        : moving
          ? 0.62
          : 1;
    const w = Math.round(c.clientWidth * ratio),
      h = Math.round(c.clientHeight * ratio);
    if (w < 2 || h < 2) return;
    if (c.width !== w || c.height !== h) {
      c.width = w;
      c.height = h;
    }
    const { yaw, pitch, mag, dx, dy } = state.camera;
    const a = Math.cos(yaw),
      b = Math.sin(yaw),
      f = Math.cos(pitch),
      g = Math.sin(pitch);
    const { right, down, front } = plan.basis;
    const center = plan?.target || this.center;
    const d =
      (Math.min(w, h) * 0.88 * mag) /
      (plan?.span ||
        (meta.cta && !state.isolate
          ? meta.detail65
            ? 92
            : 206
          : this.extent));
    const tissue = state.display === "tissue";
    const alpha = plan ? plan.alpha : (state.heartOpacity ?? 1);
    const windowed = !!plan && state.reveal;
    const aperture = windowed ? [...plan.mid, plan.radius] : [0, 0, 0, 0];
    const tones = [
      [0, 0, 0],
      [181, 85, 66],
      [179, 86, 69],
      [168, 80, 67],
      [164, 84, 74],
      [202, 144, 106],
      [178, 126, 97],
      [169, 105, 87],
      [162, 100, 83],
      [155, 79, 58],
      [246, 187, 114],
    ];
    if (tissue) {
      colors = (i) =>
        meta.known || meta.cardiac ? tones[i] || tones[9] : tones[5];
    }
    const extras = this.patch.filter((p) => plan.colors[p.id]);
    const ghost = [],
      depthMode = !plan.through;
    const axis = state.cut;
    const section =
      plan.plane != null
        ? [...front, dot(front, plan.mid) + plan.plane]
        : [0, 0, 0, 1];
    if (axis >= 0) {
      section[axis] = state.reverse ? -1 : 1;
      section[3] = section[axis] * meta.spacing[axis] * state.point[axis];
    }
    const visible = this.pieces.filter((p) =>
      meta.known && p.id === 9
        ? tissue &&
          state.wall &&
          state.visible.includes(1) &&
          state.visible.includes(2)
        : state.visible.includes(p.id),
    );
    section.aperture = aperture;
    if (!gl) {
      const ctx = c.getContext("2d");
      if (depthMode) {
        const patch = this.raster(
          extras,
          w,
          h,
          right,
          down,
          front,
          d,
          dx * ratio,
          dy * ratio,
          [0, 0, 0, 1],
          (i) => plan.colors[i],
          center,
        );
        const heart = this.raster(
          visible,
          w,
          h,
          right,
          down,
          front,
          d,
          dx * ratio,
          dy * ratio,
          section,
          colors,
          center,
        );
        for (let k = 0; k < w * h; k++) {
          if (heart.depth[k] <= patch.depth[k]) continue;
          const j = 4 * k;
          for (let c = 0; c < 3; c++)
            patch.image.data[j + c] =
              alpha * heart.image.data[j + c] +
              (1 - alpha) * patch.image.data[j + c];
          patch.image.data[j + 3] = 255;
        }
        ctx.putImageData(patch.image, 0, 0);
        return;
      }
      this.raster(
        visible,
        w,
        h,
        right,
        down,
        front,
        d,
        dx * ratio,
        dy * ratio,
        section,
        colors,
        center,
      );
      if (!extras.length) return;
      const copy = document.createElement("canvas");
      copy.width = w;
      copy.height = h;
      copy.getContext("2d").drawImage(c, 0, 0);
      this.raster(
        extras,
        w,
        h,
        right,
        down,
        front,
        d,
        dx * ratio,
        dy * ratio,
        [0, 0, 0, 1],
        (i) => plan.colors[i],
        center,
      );
      ctx.globalCompositeOperation = "destination-over";
      ctx.globalAlpha = alpha;
      ctx.drawImage(copy, 0, 0);
      ctx.globalAlpha = 1;
      ctx.globalCompositeOperation = "source-over";
      return;
    }
    gl.viewport(0, 0, w, h);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    if (ray && alpha > 0) {
      this.volume.draw(
        state,
        meta,
        moving,
        center,
        right,
        down,
        front,
        w,
        h,
        d,
        dx * ratio,
        dy * ratio,
        this.extent,
        section,
        aperture,
        alpha,
      );
      gl.useProgram(this.program);
      if (!extras.length) return;
    } else this.occupancy(meta, visible);
    const u = this.uni;
    gl.uniform1f(
      u.depthBias,
      plan.plane != null ? Math.min(...meta.spacing) / (4 * this.extent) : 0,
    );
    gl.uniform3fv(
      u.gridExtent,
      meta.spacing.map((x, i) => x * meta.shape[i]),
    );
    gl.uniform3fv(
      u.halfVoxel,
      meta.spacing.map((x) => 0.5 * x),
    );
    gl.uniform1f(u.reach, Math.max(0.6, this.extent / 140));
    gl.uniform4fv(u.aperture, aperture);
    gl.uniform3fv(u.rightV, right);
    gl.uniform3fv(u.downV, down);
    gl.uniform3fv(u.front, front);
    gl.uniform3fv(u.center, center);
    gl.uniform4fv(u.section, section);
    gl.uniform3f(u.scale, (d * 2) / w, (d * 2) / h, 1 / (this.extent * 2));
    gl.uniform2f(u.offset, (dx * ratio * 2) / w, (-dy * ratio * 2) / h);
    const render = (objects, palette) => {
      gl.uniform1f(u.anatomy, objects === visible ? 1 : 0);
      gl.uniform1f(u.tissue, objects === visible && tissue ? 1 : 0);
      for (const p of objects) {
        gl.bindVertexArray(p.vao);
        gl.uniform3fv(
          u.rgb,
          palette(p.id).map((x) => x / 255),
        );
        const fill =
          objects === extras &&
          (this.fillLayer === p.id || this.bandLayer === p.id);
        if (fill) {
          gl.enable(gl.BLEND);
          gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
          gl.depthMask(false);
          gl.uniform1f(u.opacity, 0.68);
        }
        gl.drawElements(gl.TRIANGLES, p.tris.length, gl.UNSIGNED_INT, 0);
        if (fill) {
          gl.uniform1f(u.opacity, 1);
          gl.depthMask(true);
          gl.disable(gl.BLEND);
        }
      }
    };
    if (depthMode) {
      gl.uniform4f(u.section, 0, 0, 0, 1);
      gl.uniform1f(u.opacity, 1);
      render(extras, (i) => plan.colors[i]);
      gl.uniform4fv(u.section, section);
    }
    gl.uniform1f(u.opacity, alpha);
    if (!ray && alpha > 0 && alpha < 0.999) {
      gl.enable(gl.BLEND);
      gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
      gl.depthMask(false);
      gl.enable(gl.CULL_FACE);
      gl.cullFace(gl.BACK);
      render(visible, colors);
      gl.disable(gl.CULL_FACE);
      gl.depthMask(true);
      gl.disable(gl.BLEND);
    } else if (!ray && alpha >= 0.999) render(visible, colors);
    if (extras.length && !depthMode) {
      gl.uniform4f(u.section, 0, 0, 0, 1);
      gl.clear(gl.DEPTH_BUFFER_BIT);
      gl.uniform1f(u.opacity, 1);
      render(extras, (i) => plan.colors[i]);
    }
    if (plan && ghost.length) {
      gl.clear(gl.DEPTH_BUFFER_BIT);
      gl.uniform4f(u.section, 0, 0, 0, 1);
      gl.uniform1f(u.opacity, 1);
      render(ghost, (i) => plan.colors[i]);
    }
  }
  // Software z-buffer for machines without WebGL 2.
  raster(parts, w, h, r, t, v, d, dx, dy, cut, colors, center) {
    const ctx = this.canvas.getContext("2d"),
      image = ctx.createImageData(w, h);
    const pixels = image.data,
      depth = new Float32Array(w * h).fill(-Infinity);
    const ap = cut.aperture;
    let hole = null;
    if (ap?.[3] > 0) {
      const delta = ap.slice(0, 3).map((x, i) => x - center[i]);
      const dot = (a) => a.reduce((sum, x, k) => sum + delta[k] * x, 0);
      hole = [
        w / 2 + dx + d * dot(r),
        h / 2 + dy + d * dot(t),
        dot(v) - 0.45 * ap[3],
        (d * ap[3]) ** 2,
      ];
    }
    for (const p of parts) {
      const a = p.points,
        b = p.projected,
        tri = p.tris,
        color = colors(p.id);
      for (let i = 0, j = 0; i < a.length; i += 6, j += 4) {
        let x = a[i] - center[0],
          y = a[i + 1] - center[1],
          z = a[i + 2] - center[2];
        b[j] = w / 2 + dx + d * (x * r[0] + y * r[1] + z * r[2]);
        b[j + 1] = h / 2 + dy + d * (x * t[0] + y * t[1] + z * t[2]);
        b[j + 2] = x * v[0] + y * v[1] + z * v[2];
        x = a[i + 3];
        y = a[i + 4];
        z = a[i + 5];
        let nx = x * r[0] + y * r[1] + z * r[2],
          ny = x * t[0] + y * t[1] + z * t[2],
          nz = x * v[0] + y * v[1] + z * v[2];
        b[j + 3] =
          0.4 +
          0.64 *
            Math.max(0, (-0.38 * nx - 0.55 * ny + 0.69 * nz) * Math.sign(nz)) +
          0.12 * Math.abs(nz);
      }
      for (let i = 0; i < tri.length; i += 3) {
        let u = tri[i] * 4,
          m = tri[i + 1] * 4,
          n = tri[i + 2] * 4;
        const x = b[u],
          y = b[u + 1],
          ax = b[m] - x,
          ay = b[m + 1] - y,
          bx = b[n] - x,
          by = b[n + 1] - y;
        let det = ax * by - ay * bx;
        if (Math.abs(det) < 1e-6) continue;
        let x1 = Math.max(0, Math.ceil(Math.min(x, b[m], b[n]))),
          x2 = Math.min(w - 1, Math.max(x, b[m], b[n]));
        let y1 = Math.max(0, Math.ceil(Math.min(y, b[m + 1], b[n + 1]))),
          y2 = Math.min(h - 1, Math.max(y, b[m + 1], b[n + 1]));
        for (let j = y1; j <= y2; j++)
          for (let k = x1; k <= x2; k++) {
            let s = ((k - x) * by - (j - y) * bx) / det,
              q = ((j - y) * ax - (k - x) * ay) / det,
              l = 1 - s - q;
            if (s < 0 || q < 0 || l < 0) continue;
            let z = b[u + 2] * l + b[m + 2] * s + b[n + 2] * q,
              index = j * w + k;
            if (
              z <= depth[index] ||
              (hole &&
                z > hole[2] &&
                (k - hole[0]) ** 2 + (j - hole[1]) ** 2 < hole[3])
            )
              continue;
            if (cut[0] || cut[1] || cut[2]) {
              let projection = 0;
              for (let axis = 0; axis < 3; axis++)
                projection +=
                  cut[axis] *
                  (a[u * 1.5 + axis] * l +
                    a[m * 1.5 + axis] * s +
                    a[n * 1.5 + axis] * q);
              if (projection > cut[3]) continue;
            }
            depth[index] = z;
            let lit = b[u + 3] * l + b[m + 3] * s + b[n + 3] * q;
            for (let ch = 0; ch < 3; ch++)
              pixels[4 * index + ch] = lit * color[ch];
            pixels[4 * index + 3] = 255;
          }
      }
    }
    ctx.putImageData(image, 0, 0);
    return { image, depth };
  }
}

const Shape4 = (() => {
  const plus = (a, b, f = 1) => a.map((v, i) => v + b[i] * f),
    minus = (a, b) => plus(a, b, -1);
  const dot = (a, b) => a.reduce((s, v, i) => s + v * b[i], 0);
  const unit = (a) => {
    let n = Math.hypot(...a) || 1;
    return a.map((v) => v / n);
  };
  const cross = ([a, b, c], [x, y, z]) => [
    b * z - c * y,
    c * x - a * z,
    a * y - b * x,
  ];
  function tube(path, r, steps = 10) {
    let u;
    return path.map((p, i) => {
      let t = unit(minus(path[i + 1] || p, path[i - 1] || p));
      if (!u) {
        let s = t.map(Math.abs);
        u = [0, 0, 0];
        u[s.indexOf(Math.min(...s))] = 1;
      }
      u = unit(plus(u, t, -dot(u, t)));
      const v = cross(t, u);
      const radius = Array.isArray(r) ? r[i] : r;
      return Array.from({ length: steps + 1 }, (_, j) =>
        plus(
          plus(p, u, radius * Math.cos((2 * j * Math.PI) / steps)),
          v,
          radius * Math.sin((2 * j * Math.PI) / steps),
        ),
      );
    });
  }
  function mesh(...grids) {
    let pts = [],
      ix = [];
    for (let rows of grids) {
      let offset = pts.length,
        n = rows[0].length;
      for (let row of rows) pts.push(...row);
      for (let i = 0; i < rows.length - 1; i++)
        for (let j = 0; j < n - 1; j++) {
          let a = offset + i * n + j;
          ix.push(a, a + n, a + n + 1, a, a + n + 1, a + 1);
        }
    }
    const norms = pts.map(() => [0, 0, 0]);
    for (let i = 0; i < ix.length; i += 3) {
      const a = ix[i],
        b = ix[i + 1],
        c = ix[i + 2],
        fn = cross(minus(pts[b], pts[a]), minus(pts[c], pts[a]));
      for (let k of [a, b, c]) norms[k] = plus(norms[k], fn);
    }
    const raw = new ArrayBuffer(8 + pts.length * 24 + ix.length * 4);
    new Uint32Array(raw, 0, 2).set([pts.length, ix.length]);
    const f = new Float32Array(raw, 8);
    pts.forEach((p, i) => {
      f.set(p, i * 6);
      f.set(unit(norms[i]), i * 6 + 3);
    });
    new Uint32Array(raw, 8 + pts.length * 24).set(ix);
    return raw;
  }
  function design(a, item, edit, meta, mask, mix = 1) {
    const [center, half, rise] = item.params;
    const [width, height, side, depth] = edit;
    const spine = [],
      skin = [],
      sections = [],
      flags = [],
      badRows = [];
    const [nx, ny, nz] = meta.shape,
      [dx, dy, dz] = meta.spacing;
    const delta = minus(a.end, a.start);
    const shift = plus(
      [0, 0, 0],
      a.normal,
      0.15 * a.length + item.shift[0] + depth,
    );
    for (let i = 0; i <= 60; i++) {
      const bend = plus(
        item.depth ? plus([0, 0, 0], a.normal, item.depth[i] + depth) : shift,
        a.across,
        center[i] + item.shift[1] + side,
      );
      spine.push(
        plus(plus(a.start, delta, i / 60), bend, Math.sin((Math.PI * i) / 60)),
      );
    }
    let area = 0,
      bad = 0,
      arc = 0;
    for (let i = 0; i <= 60; i++) {
      const p = spine[i],
        tangent = unit(minus(spine[i + 1] || p, spine[i - 1] || p));
      const t = unit(
        plus(
          tangent.map((x) => x * mix),
          unit(delta),
          1 - mix,
        ),
      );
      const u = unit(cross(a.normal, t)),
        v = unit(cross(t, u));
      const w = (half[i] * width) / 100,
        h = (rise[i] * height) / 100,
        row = [];
      if (i) arc += Math.hypot(...minus(p, spine[i - 1]));
      let count = 0;
      for (let j = 0; j <= 30; j++) {
        const k = j / 15 - 1;
        const q = plus(plus(p, u, w * k), v, h * (0.55 - k * k));
        if (
          i &&
          mix > 0 &&
          dot(minus(q, skin[i - 1][j]), plus(t, sections[i - 1].t)) <=
            (0.02 * a.length) / 60
        )
          return design(a, item, edit, meta, mask, mix - 0.25);
        row.push(q);
        const x = Math.round(q[0] / dx),
          y = Math.round(q[1] / dy),
          z = Math.round(q[2] / dz);
        const rv =
          x >= 0 &&
          x < nx &&
          y >= 0 &&
          y < ny &&
          z >= 0 &&
          z < nz &&
          mask[x + nx * (y + ny * z)] === 2;
        const flag = i >= 6 && i <= 54 && !rv;
        flags.push(flag);
        if (flag) count++;
      }
      bad += count;
      if (count) badRows.push(i);
      skin.push(row);
      sections.push({ p, u, v, w, h, count, arc, t });
    }
    return {
      mix,
      spine,
      skin,
      sections,
      flags,
      badRows,
      bad,
      arc,
      width: (Math.max(...half) * width) / 50,
      height: (Math.max(...rise) * height) / 100,
      r: a.length * 0.009,
    };
  }
  function pack(d) {
    const { skin, spine, r, flags } = d;
    const surf = mesh(skin),
      nv = new Uint32Array(surf, 0, 2)[0];
    const ix = new Uint32Array(surf, 8 + nv * 24);
    const pts = skin.flat(),
      groups = [[], []];
    let area = 0;
    for (let i = 0; i < ix.length; i += 3) {
      let a = ix[i],
        b = ix[i + 1],
        c = ix[i + 2];
      groups[+(flags[a] || flags[b] || flags[c])].push(a, b, c);
      area +=
        Math.hypot(...cross(minus(pts[b], pts[a]), minus(pts[c], pts[a]))) / 2;
    }
    d.area = area;
    function subset(indices) {
      let out = new ArrayBuffer(8 + nv * 24 + indices.length * 4);
      new Uint8Array(out).set(new Uint8Array(surf, 0, 8 + nv * 24));
      new Uint32Array(out, 0, 2)[1] = indices.length;
      new Uint32Array(out, 8 + nv * 24).set(indices);
      return out;
    }
    const seam = (k) =>
      tube(
        skin.map((row) => row[k]),
        r,
      );
    const ring = (k) => mesh(tube([...skin[k], skin[k][0]], r * 1.5));
    d.parts = [
      subset(groups[0]),
      mesh(seam(0), seam(30)),
      ring(0),
      ring(60),
      mesh(tube(spine, r * 1.2)),
      subset(groups[1]),
    ];
  }
  function render(d, station, other, openings) {
    const row = d.skin[station];
    const parts = [...d.parts, mesh(tube([...row, row[0]], d.r * 1.25))];
    if (other) {
      const rows = other.skin,
        r = d.r * 0.66;
      const ribs = rows
        .filter((_, i) => i % 6 === 0)
        .map((row) => tube(row, r));
      const rails = [0, 15, 30].map((j) =>
        tube(
          rows.map((row) => row[j]),
          r * 1.3,
        ),
      );
      parts.push(mesh(...rails, ...ribs));
    }
    if (openings)
      for (const ring of openings) parts.push(mesh(tube(ring, d.r * 0.98)));
    const buf = new Uint8Array(parts.reduce((s, x) => s + x.byteLength, 0));
    let offset = 0;
    for (const part of parts) {
      buf.set(new Uint8Array(part), offset);
      offset += part.byteLength;
    }
    return buf.buffer;
  }
  return { design, pack, render, mesh, tube };
})();

("use strict");
class Sheet {
  constructor(canvas, paper) {
    this.canvas = canvas;
    this.paper = paper;
    this.mode = "Joined";
    this.alpha = 0.84;
    const gl = (this.gl = canvas.getContext("webgl2", {
      alpha: true,
      antialias: true,
    }));
    if (gl) {
      const p = (this.program = gl.createProgram());
      const make = (type, src) => {
        const s = gl.createShader(type);
        gl.shaderSource(s, src);
        gl.compileShader(s);
        if (!gl.getShaderParameter(s, gl.COMPILE_STATUS))
          throw Error(gl.getShaderInfoLog(s));
        gl.attachShader(p, s);
      };
      make(
        gl.VERTEX_SHADER,
        `#version 300 es
   layout(location=0) in vec3 pos;layout(location=1) in vec3 normal;
   uniform mat3 camera;uniform vec2 aspect,center;out vec3 n;out vec3 pt;
   void main(){vec3 v=camera*(pos-vec3(7.,7.,1.));gl_Position=vec4(aspect*(v.xy-center),-.035*v.z,1.);n=camera*normal;pt=pos;}`,
      );
      make(
        gl.FRAGMENT_SHADER,
        `#version 300 es
   precision highp float;in vec3 n;in vec3 pt;out vec4 outputColor;uniform vec4 tone;uniform float flatColor;
   void main(){vec3 N=normalize(n);if(!gl_FrontFacing)N=-N;
   float mainLight=max(0.,dot(N,normalize(vec3(-.48,.69,.67))));
   float spec=pow(max(0.,dot(N,normalize(vec3(-.28,.38,.91)))),27.);
   float rim=pow(1.-abs(N.z),2.);
   vec3 col=tone.rgb*(.43+.63*mainLight)+vec3(.22*spec+.14*rim);
   outputColor=vec4(mix(col,tone.rgb,flatColor),tone.a);}`,
      );
      gl.linkProgram(p);
      if (!gl.getProgramParameter(p, gl.LINK_STATUS))
        throw Error("Shader link failed");
      gl.useProgram(p);
      gl.enable(gl.DEPTH_TEST);
      gl.enable(gl.BLEND);
      gl.blendFuncSeparate(
        gl.SRC_ALPHA,
        gl.ONE_MINUS_SRC_ALPHA,
        gl.ONE,
        gl.ONE_MINUS_SRC_ALPHA,
      );
      this.uniform = (name) => gl.getUniformLocation(p, name);
    }
    this.reset();
    let drag;
    canvas.onpointerdown = (e) => {
      canvas.setPointerCapture(e.pointerId);
      drag = [e.clientX, e.clientY];
    };
    canvas.onlostpointercapture = () => (drag = null);
    canvas.onpointermove = (e) => {
      if (!drag) return;
      this.az += (e.clientX - drag[0]) * 0.009;
      this.el = Math.min(
        1.57,
        Math.max(-1.57, this.el + (e.clientY - drag[1]) * 0.009),
      );
      drag = [e.clientX, e.clientY];
      this.draw();
    };
    canvas.onwheel = (e) => {
      e.preventDefault();
      this.zoom = Math.max(
        0.5,
        Math.min(5, this.zoom * Math.exp(-e.deltaY * 0.001)),
      );
      this.draw();
    };
    new ResizeObserver(() => this.draw()).observe(canvas.parentElement);
  }
  reset() {
    this.az = -0.32;
    this.el = 0.59;
    this.zoom = 1;
    this.draw();
  }
  clear() {
    const gl = this.gl;
    for (let o of this.items || []) {
      gl.deleteVertexArray(o.vao);
      gl.deleteBuffer(o.v);
      gl.deleteBuffer(o.i);
    }
    this.items = [];
    this.data = null;
    if (gl) gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    this.paper
      .getContext("2d")
      .clearRect(0, 0, this.paper.width, this.paper.height);
  }
  geometry(points, faces) {
    const gl = this.gl,
      arr = new Float32Array(points.length * 6);
    points.forEach((p, i) => arr.set(p, i * 6));
    for (const face of faces) {
      const [a, b, c] = face.map((i) => points[i]),
        x = b[0] - a[0],
        y = b[1] - a[1],
        z = b[2] - a[2],
        X = c[0] - a[0],
        Y = c[1] - a[1],
        Z = c[2] - a[2];
      for (const i of face) {
        arr[i * 6 + 3] += y * Z - z * Y;
        arr[i * 6 + 4] += z * X - x * Z;
        arr[i * 6 + 5] += x * Y - y * X;
      }
    }
    const vao = gl.createVertexArray(),
      v = gl.createBuffer(),
      i = gl.createBuffer();
    gl.bindVertexArray(vao);
    gl.bindBuffer(gl.ARRAY_BUFFER, v);
    gl.bufferData(gl.ARRAY_BUFFER, arr, gl.STATIC_DRAW);
    for (let k = 0; k < 2; k++) {
      gl.enableVertexAttribArray(k);
      gl.vertexAttribPointer(k, 3, gl.FLOAT, false, 24, k * 12);
    }
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, i);
    gl.bufferData(
      gl.ELEMENT_ARRAY_BUFFER,
      new Uint32Array(faces.flat()),
      gl.STATIC_DRAW,
    );
    this.items.push({ vao, v, i, count: faces.length * 3 });
  }
  outline(q, r) {
    const pts = [],
      faces = [];
    for (let i = 0; i < q.length; i++) {
      let [x, y, z] = q[i],
        next = q[(i + 1) % q.length],
        prev = q[(i + q.length - 1) % q.length],
        a = Math.atan2(next[1] - prev[1], next[0] - prev[0]);
      for (let k = 0; k < 8; k++) {
        let d = r * Math.cos((k * Math.PI) / 4),
          h = r * Math.sin((k * Math.PI) / 4);
        pts.push([x - d * Math.sin(a), y + d * Math.cos(a), z + h + 0.045]);
        let u = i * 8 + k,
          v = i * 8 + ((k + 1) % 8),
          w = (u + 8) % (q.length * 8),
          t = (v + 8) % (q.length * 8);
        faces.push([u, v, t], [u, t, w]);
      }
    }
    this.geometry(pts, faces);
  }
  load(w, s) {
    this.clear();
    this.data = s;
    this.wall = w;
    this.cross = null;
    if (this.gl) {
      this.geometry(w.points, w.faces);
      this.geometry(s.points, s.faces);
      this.outline(
        s.seam.map((i) => s.points[i]),
        0.049,
      );
      w.ports.forEach((q) => this.outline(q, 0.092));
    }
    this.draw();
  }
  draw() {
    if (!this.data) return;
    const section = this.mode === "Section",
      flat = this.mode === "Pattern" || section || !this.gl;
    this.paper.hidden = !flat;
    this.canvas.hidden = flat;
    const c = flat ? this.paper : this.canvas,
      d = Math.min(window.devicePixelRatio || 1, 2),
      w = Math.round(c.clientWidth * d),
      h = Math.round(c.clientHeight * d);
    if (!w || !h) return;
    if (c.width !== w || c.height !== h) {
      c.width = w;
      c.height = h;
    }
    if (section) {
      const ctx = c.getContext("2d");
      ctx.clearRect(0, 0, w, h);
      const step = +document.getElementById("slice").value;
      if (!this.cross) {
        const top = new Map();
        for (const p of this.data.points)
          top.set(Math.round(p[0] * 16) * 256 + Math.round(p[1] * 16), p[2]);
        this.cross = top;
      }
      const bottom = [],
        roof = [];
      for (let j = 0; j <= 112; j++) {
        const z = this.wall.points[step * 113 + j][2];
        bottom.push(z);
        roof.push(this.cross.get(2 * step * 256 + 2 * j) ?? z);
      }
      const mid = (Math.max(...bottom) + Math.min(...bottom) + 6) / 2;
      const sc = Math.min(w / 16, (h - 62 * d) / 11);
      const X = (i) => w / 2 + sc * (i / 8 - 7),
        Y = (v) => h / 2 - sc * (v - mid);
      function region(lo, hi, color) {
        ctx.fillStyle = color;
        ctx.beginPath();
        lo.forEach((z, i) => ctx.lineTo(X(i), Y(z)));
        for (let i = 112; i >= 0; i--) ctx.lineTo(X(i), Y(hi[i]));
        ctx.closePath();
        ctx.fill();
      }
      const upper = bottom.map((z) => z + 6);
      region(bottom, roof, "#ac7935");
      region(roof, upper, "#245377");
      function stroke(path, color, width) {
        ctx.beginPath();
        path.forEach((z, i) => ctx.lineTo(X(i), Y(z)));
        ctx.lineWidth = width * d;
        ctx.strokeStyle = color;
        ctx.stroke();
      }
      stroke(upper, "#8bbedc", 2);
      stroke(roof, "#ffd16a", 3);
      stroke(bottom, "#ef8b91", 3);
      ctx.font = "bold " + Math.round(12 * d) + "px Plex";
      ctx.textAlign = "center";
      const peak = roof.reduce(
        (a, z, i) => (z - bottom[i] > roof[a] - bottom[a] ? i : a),
        0,
      );
      ctx.fillStyle = "#fff";
      if (sc * (roof[peak] - bottom[peak]) > 16 * d)
        ctx.fillText("A", X(peak), Y((roof[peak] + bottom[peak]) / 2) + 4 * d);
      ctx.fillText("B", X(18), Y((upper[18] + roof[18]) / 2) + 4 * d);
      ctx.font = Math.round(11 * d) + "px Plex";
      ctx.fillStyle = "#f3cc89";
      ctx.fillText("A  Aortic path", w * 0.3, h - 11 * d);
      ctx.fillStyle = "#86c9fd";
      ctx.fillText("B  Pulmonary space", w * 0.69, h - 11 * d);
      return;
    }
    if (flat) {
      const ctx = c.getContext("2d"),
        data = this.data.flat,
        x = data.map((p) => p[0]),
        y = data.map((p) => p[1]),
        lo = Math.min(...x),
        hi = Math.max(...x),
        b = Math.min(...y),
        t = Math.max(...y);
      const scale = 0.82 * Math.min(w / (hi - lo), h / (t - b));
      ctx.clearRect(0, 0, w, h);
      ctx.beginPath();
      data.forEach(([u, v]) =>
        ctx.lineTo(
          w / 2 + scale * (u - (lo + hi) / 2),
          h / 2 - scale * (v - (b + t) / 2),
        ),
      );
      ctx.closePath();
      ctx.fillStyle = "#cea14548";
      ctx.fill();
      ctx.strokeStyle = "#fbc45c";
      ctx.lineWidth = 2 * d;
      ctx.stroke();
      return;
    }
    const gl = this.gl,
      co = Math.cos(this.az),
      si = Math.sin(this.az),
      e = Math.cos(this.el),
      f = Math.sin(this.el);
    gl.viewport(0, 0, w, h);
    gl.depthMask(true);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.uniformMatrix3fv(this.uniform("camera"), false, [
      co,
      si * f,
      -si * e,
      -si,
      co * f,
      -co * e,
      0,
      e,
      f,
    ]);
    // Fit against the same fixed wall for every candidate so a change of sheet
    // cannot move the support. Reserve space for the seam legend and title.
    let lo = Infinity,
      hi = -Infinity;
    for (const p of this.wall.points) {
      const y = si * f * (p[0] - 7) + co * f * (p[1] - 7) + e * (p[2] - 1);
      lo = Math.min(lo, y);
      hi = Math.max(hi, y);
    }
    hi += 0.85;
    gl.uniform2f(this.uniform("center"), 0, (hi + lo) / 2);
    const scale =
      this.zoom * Math.min(w / 10.1, ((h - 54 * d) * 1.94) / (hi - lo + 1.8));
    gl.uniform2f(this.uniform("aspect"), scale / w, scale / h);
    const show = (i, color, opacity = 1) => {
      const item = this.items[i];
      gl.bindVertexArray(item.vao);
      gl.uniform4f(this.uniform("tone"), ...color, opacity);
      gl.uniform1f(this.uniform("flatColor"), i >= 2 ? 1 : 0);
      gl.drawElements(gl.TRIANGLES, item.count, gl.UNSIGNED_INT, 0);
    };
    if (this.mode !== "Patch") {
      show(0, [0.68, 0.245, 0.3]);
      show(3, [1, 0.32, 0.64]);
      show(4, [0.28, 0.82, 1]);
    }
    if (this.mode !== "Wall" && this.alpha > 0) {
      show(1, [1, 0.72, 0.16], this.alpha);
      show(2, [1, 0.87, 0.48]);
    }
  }
}

("use strict");
const $ = (s) => document.getElementById(s),
  on = (id, fn) => ($(id).onclick = fn),
  checked = (id) => $(id).checked;
const GRAD = [
  [49, 86, 184],
  [22, 188, 216],
  [132, 221, 160],
  [255, 202, 70],
  [248, 77, 37],
];
const shade = (t) => {
  let v = clamp(t, 0, 1) * 4,
    k = Math.min(3, Math.floor(v));
  return plus(GRAD[k], sub(GRAD[k + 1], GRAD[k]), v - k);
};
const fixed = (x, n = 1) => Number(x).toFixed(n),
  num = (x) => "#" + String(x).padStart(3, "0");
const colors = [
  [0, 0, 0],
  [210, 97, 95],
  [78, 142, 217],
  [208, 116, 145],
  [77, 174, 170],
  [228, 130, 82],
  [153, 128, 213],
  [139, 199, 241],
  [122, 199, 163],
];
const pink = [255, 93, 162],
  coral = [255, 114, 75],
  gold = [255, 195, 97],
  mint = [70, 217, 192],
  slate = [133, 160, 191],
  white = [239, 247, 255];
const css = (c) => "rgb(" + c.map(Math.round).join(",") + ")";
const heart = new Heart($("heart")),
  second = new Heart($("heartB")),
  painters = [heart, second],
  sheet = new Sheet($("surface"), $("paper"));
let study,
  cam,
  loading = true,
  move = false,
  idle,
  step = 1,
  frame = 0,
  selectedIds = new Set(),
  showMasks = true;
function attach(view) {
  const parts = [],
    mapping = [],
    join = (buf, c) => {
      parts.push(buf);
      mapping.push(c);
    };
  const ring = (points, thickness, c) => {
    const L = points.length,
      center = avg(points);
    const n = unit(cross(sub(points[0], center), sub(points[L / 4], center)));
    const loop = points.map((p, i) => {
      const t = unit(sub(points[(i + 1) % L], points[(i + L - 1) % L])),
        u = unit(cross(t, n));
      return Array.from({ length: 13 }, (_, k) =>
        plus(
          plus(p, u, thickness * Math.cos((k * Math.PI) / 6)),
          n,
          thickness * Math.sin((k * Math.PI) / 6),
        ),
      );
    });
    join(Shape4.mesh([...loop, loop[0]]), c);
  };
  const rim = study.rim,
    L = rim.length,
    buf = new ArrayBuffer(8 + (L + 1) * 24 + 12 * L);
  new Uint32Array(buf, 0, 2).set([L + 1, 3 * L]);
  const vertices = new Float32Array(buf, 8),
    idx = new Uint32Array(buf, 8 + 24 * (L + 1));
  [...rim, study.start].forEach((p, k) =>
    vertices.set([...p, ...study.basis[2]], 6 * k),
  );
  for (let k = 0; k < L; k++) idx.set([L, k, (k + 1) % L], 3 * k);
  view.fillLayer = parts.length;
  join(buf, pink);

  ring(study.rim, Math.max(0.2, study.span * 0.022), pink);
  view.load(merge(parts), { layers: parts.map((_, id) => ({ id })) }, true);
  view.mapping = mapping;
}
function basis() {
  const { front, right, up, yaw, pitch } = cam;
  let h = plus(mul(front, Math.cos(yaw)), right, Math.sin(yaw));
  let f = plus(mul(h, Math.cos(pitch)), up, Math.sin(pitch));
  let r = unit(cross(up, f));
  return { front: f, right: r, down: cross(r, f) };
}
function gesture() {
  move = true;
  clearTimeout(idle);
  idle = setTimeout(() => {
    move = false;
    redraw();
  }, 115);
  redraw();
}
painters.forEach((view) => {
  let drag = null,
    c = view.canvas;
  c.oncontextmenu = (e) => e.preventDefault();
  c.onpointerdown = (e) => {
    if (!cam || loading) return;
    c.setPointerCapture(e.pointerId);
    drag = [e.clientX, e.clientY, e.shiftKey || e.button === 2];
  };
  c.onpointermove = (e) => {
    if (!drag) return;
    let x = e.clientX - drag[0],
      y = e.clientY - drag[1];
    drag[0] = e.clientX;
    drag[1] = e.clientY;
    if (drag[2]) {
      cam.dx += x;
      cam.dy += y;
    } else {
      cam.yaw -= x * 0.009;
      cam.pitch = clamp(cam.pitch + y * 0.009, -1.53, 1.53);
    }
    gesture();
  };
  c.onlostpointercapture =
    c.onpointercancel =
    c.onpointerup =
      () => (drag = null);
  c.onwheel = (e) => {
    e.preventDefault();
    if (cam) {
      cam.mag = clamp(cam.mag * Math.exp(-e.deltaY * 0.0015), 0.35, 8);
      gesture();
    }
  };
  c.ondblclick = () => (inHeart() ? routeFit(1) : fit());
  c.addEventListener("webglcontextlost", (e) => {
    e.preventDefault();
    $("foot").textContent = "Graphics context lost. Waiting to recover…";
  });
  c.addEventListener("webglcontextrestored", () => location.reload());
});

("use strict");
// All views use the same millimetre coordinates relative to the MRI origin.
let viewMode = "rim",
  cursor,
  zoom = 1.35,
  mprFrame = 0;
const slices = Array.from({ length: 3 }, (_, i) => {
  const box = document.createElement("div");
  box.className = "slice";
  box.innerHTML =
    '<canvas></canvas><div class="split"><b></b><button>Enlarge</button></div><span class="sliceHint" hidden></span><div class="rail"><button class="zero">0 mm</button><input type="range" step=".1"><output></output></div>';
  $("images").append(box);
  const c = box.querySelector("canvas"),
    btn = box.querySelector("button"),
    slider = box.querySelector("input");
  const v = {
    box,
    c,
    hint: box.querySelector(".sliceHint"),
    txt: box.querySelector("b"),
    slider,
    out: box.querySelector("output"),
    btn,
  };
  slider.setAttribute("aria-label", "MRI plane " + (i + 1));
  function offset(d) {
    if (loading || !study || !v.n) return;
    cursor = plus(
      cursor,
      v.n,
      clamp(d, +slider.min, +slider.max) - dot(sub(cursor, study.start), v.n),
    );
    drawMRI();
  }
  const zero = box.querySelector(".zero");
  zero.title = "Return this plane to the VSD center";
  zero.setAttribute("aria-label", "Zero MRI plane " + (i + 1));
  zero.onclick = () => offset(0);
  slider.oninput = () => offset(+slider.value);
  c.onwheel = (e) => {
    e.preventDefault();
    if (e.ctrlKey || e.shiftKey) {
      $("zoom").value = clamp(
        +$("zoom").value - Math.sign(e.deltaY) * 10,
        50,
        440,
      );
      drawMRI();
    } else offset(+slider.value + Math.sign(e.deltaY) * 0.5);
  };
  c.onpointerdown = (e) => {
    if (!v.scale) return;
    const rect = c.getBoundingClientRect();
    const dx = (e.clientX - rect.left - rect.width / 2) / v.scale,
      dy = (e.clientY - rect.top - rect.height / 2) / v.scale;
    cursor = plus(plus(v.p, v.u, dx), v.v, dy);
    if (viewMode === "rim") {
      const normal = study.basis[2],
        z = dot(sub(cursor, study.start), normal);
      if (Math.abs(z) < 0.05) cursor = plus(cursor, normal, -z);
    }
    drawMRI();
  };
  btn.onclick = () => {
    const opening = !box.classList.contains("large");
    restoreSlices();
    if (opening) {
      box.classList.add("large");
      $("images").classList.add("large");
      btn.textContent = "Restore";
    }
    drawMRI();
  };
  return v;
});
function restoreSlices() {
  $("images").classList.remove("large");
  $("model").classList.remove("large");
  $("open3d").textContent = "Enlarge";
  for (let s of slices) {
    s.box.classList.remove("large");
    s.btn.textContent = "Enlarge";
  }
}
function drawMRI() {
  if (!mprFrame)
    mprFrame = requestAnimationFrame(() => {
      mprFrame = 0;
      if (!loading && study) drawPlanes();
    });
}
function drawPlanes() {
  const s = study;
  if (step !== 1) return;
  const [u, v, n] = viewMode === "rim" ? s.basis : axes;
  const frames =
    viewMode === "rim"
      ? [
          [u, mul(v, -1), n, "VSD plane"],
          [u, n, v, "Across VSD"],
          [v, n, u, "Along VSD"],
        ]
      : [
          [mul(u, -1), mul(v, -1), n, "Axial"],
          [mul(u, -1), mul(n, -1), v, "Coronal"],
          [v, mul(n, -1), u, "Sagittal"],
        ];
  $("zoomVal").textContent = fixed((zoom = +$("zoom").value / 100), 2) + "×";
  $("winVal").textContent = $("win").value;
  $("levVal").textContent = $("lev").value;
  for (let i = 0; i < 3; i++) {
    const a = slices[i];
    if (!a.c.clientWidth) continue;
    [a.u, a.v, a.n] = frames[i];
    const d = dot(sub(cursor, s.start), a.n);
    const shift = a.pan || [0, 0];
    a.p = plus(plus(plus(s.start, a.n, d), a.u, shift[0]), a.v, shift[1]);
    a.txt.textContent = frames[i][3];
    const lo = a.n.map(
      (x, k) =>
        x * ((x < 0 ? (s.shape[k] - 1) * s.spacing[k] : 0) - s.start[k]),
    );
    const hi = a.n.map(
      (x, k) =>
        x * ((x > 0 ? (s.shape[k] - 1) * s.spacing[k] : 0) - s.start[k]),
    );
    a.slider.min = lo.reduce((x, y) => x + y).toFixed(1);
    a.slider.max = hi.reduce((x, y) => x + y).toFixed(1);
    const d1 = Math.abs(d) < 0.00001 ? 0 : d;
    a.slider.value = d1;
    a.out.textContent =
      (d1 > 0 ? "+" : "") +
      (d1 && Math.abs(d1) < 0.05 ? (d1 < 0 ? "−" : "") + "<0.05" : fixed(d1)) +
      " mm";
    a.hint.hidden = true;
    if (
      i === 0 &&
      viewMode === "rim" &&
      Math.abs(d1) > 0.00001 &&
      showMasks &&
      selectedIds.has(9)
    ) {
      a.hint.hidden = false;
      a.hint.textContent = "Off plane · press 0 mm";
    }
    reslice(
      a,
      (viewMode === "rim"
        ? Math.max(s.span * 3.15, 30)
        : Math.max(...s.shape.map((x, k) => x * s.spacing[k])) * 0.92) / zoom,
    );
  }
}
function reslice(o, width, section = null) {
  const { c, p, u, v, n } = o,
    s = study;
  const w = c.clientWidth,
    h = c.clientHeight;
  if (!w || !h) return;
  const ratio = Math.min(devicePixelRatio, 2, 1300 / Math.max(w, h));
  const W = (c.width = Math.floor(w * ratio)),
    H = (c.height = Math.floor(h * ratio));
  const ctx = c.getContext("2d"),
    img = ctx.createImageData(W, H),
    out = img.data;
  o.scale = Math.min(w, h) / width;
  const scale = ratio * o.scale,
    vol = s.vol,
    [nx, ny, nz] = s.shape,
    zoff = nx * ny;
  const du = u.map((x, k) => x / s.spacing[k] / scale),
    dv = v.map((x, k) => x / s.spacing[k] / scale);
  const start = p.map(
    (x, k) => x / s.spacing[k] - (du[k] * (W - 1)) / 2 - (dv[k] * (H - 1)) / 2,
  );
  const range = +$("win").value,
    low = +$("lev").value - range / 2;
  const contours = !section && showMasks && +$("mask").value > 0,
    ids = contours ? new Uint8Array(W * H) : null;
  for (let j = 0, d = 0; j < H; j++) {
    let x = start[0] + j * dv[0],
      y = start[1] + j * dv[1],
      z = start[2] + j * dv[2];
    for (let i = 0; i < W; i++, d += 4, x += du[0], y += du[1], z += du[2]) {
      out[d + 3] = 255;
      if (x < 0 || y < 0 || z < 0 || x >= nx - 1 || y >= ny - 1 || z >= nz - 1)
        continue;
      const X = x | 0,
        Y = y | 0,
        Z = z | 0,
        a = x - X,
        b = y - Y,
        t = z - Z,
        k = X + nx * Y + zoff * Z,
        r = k + zoff;
      const front =
        (1 - b) * ((1 - a) * vol[k] + a * vol[k + 1]) +
        b * ((1 - a) * vol[k + nx] + a * vol[k + nx + 1]);
      const back =
        (1 - b) * ((1 - a) * vol[r] + a * vol[r + 1]) +
        b * ((1 - a) * vol[r + nx] + a * vol[r + nx + 1]);
      const val = (((1 - t) * front + t * back - low) * 255) / range;
      out[d] = out[d + 1] = out[d + 2] = val;
      if (contours)
        ids[d / 4] =
          s.mask[Math.round(x) + nx * Math.round(y) + zoff * Math.round(z)];
    }
  }
  const mix = +$("mask").value / 100;
  if (contours)
    for (let i = W; i < ids.length - W; i++) {
      const label = ids[i];
      if (!selectedIds.has(label) || i % W === 0 || i % W === W - 1) continue;
      for (let ch = 0; ch < 3; ch++)
        out[4 * i + ch] = out[4 * i + ch] * (1 - mix) + colors[label][ch] * mix;
      if (
        label !== ids[i - 1] ||
        label !== ids[i + 1] ||
        label !== ids[i - W] ||
        label !== ids[i + W]
      ) {
        out.set(colors[label], i * 4);
        if (ratio > 1.3 && i % W < W - 2) out.set(colors[label], (i + 1) * 4);
      }
    }
  ctx.putImageData(img, 0, 0);
  const project = (q) => [
    W / 2 + dot(sub(q, p), u) * scale,
    H / 2 + dot(sub(q, p), v) * scale,
  ];
  const polygon = (points, color, fill, closed = true, thickness = 1.7) => {
    if (!points.length) return;
    ctx.beginPath();
    for (let q of points) ctx.lineTo(...project(q));
    if (closed) ctx.closePath();
    if (fill) {
      ctx.fillStyle = fill;
      ctx.fill();
    }
    ctx.strokeStyle = color;
    ctx.lineWidth = ratio * thickness;
    ctx.stroke();
  };
  const dist = (q) => dot(sub(q, p), n);
  function hits(loop) {
    const arr = [];
    for (let k = 0; k < loop.length; k++) {
      const a = loop[k],
        b = loop[(k + 1) % loop.length],
        x = dist(a),
        y = dist(b);
      if (x >= 0 !== y >= 0) arr.push(plus(a, sub(b, a), x / (x - y)));
    }
    return arr;
  }
  if (section) {
    polygon(section.slice(0, 33), "#ffcc68", null, false, 2.2);
    polygon([...section.slice(32), section[0]], "#96c9fc", null, false, 2.2);
  } else if (checked("intersect") && routes) {
    const { grid } = routeGeometry(routeId());
    for (let half = 0; half < 2; half++) {
      ctx.lineWidth = ratio * 1.8;
      ctx.strokeStyle = half ? "#96c9fc" : "#ffcc68";
      ctx.beginPath();
      for (let j = 0; j < 48; j++)
        for (let k = 32 * half; k < 32 * (half + 1); k++) {
          const l = (k + 1) % 64,
            A = grid[j],
            B = grid[j + 1];
          for (const tri of [
            [A[k], A[l], B[l]],
            [A[k], B[l], B[k]],
          ]) {
            const h = hits(tri);
            if (h.length === 2) {
              ctx.moveTo(...project(h[0]));
              ctx.lineTo(...project(h[1]));
            }
          }
        }
      ctx.stroke();
    }
  }
  if (!section && showMasks && selectedIds.has(9)) {
    const color = "#ff5da2",
      face = Math.abs(dot(n, s.basis[2])) > 0.9999999;
    const onPlane = Math.abs(dist(s.start)) < 0.00001;
    function drawCut(loop, normal, tint, size, dots = false) {
      const h = hits(loop),
        along = cross(normal, n);
      h.sort((a, b) => dot(sub(a, b), along));
      for (let i = 1; i < h.length; i += 2)
        polygon([h[i - 1], h[i]], tint, null, false, size);
      if (dots)
        for (let q of h) {
          ctx.fillStyle = tint;
          ctx.beginPath();
          ctx.arc(...project(q), 3 * ratio, 0, Math.PI * 2);
          ctx.fill();
        }
    }
    if (face && onPlane)
      polygon(
        s.rim,
        color,
        "rgba(255,67,153," + +$("mask").value / 100 + ")",
        true,
        2.1,
      );
    else if (!face) drawCut(s.rim, s.basis[2], color, 2.5, true);
  }
  if (!section && checked("crosshair")) {
    const [x, y] = project(cursor);
    ctx.beginPath();
    ctx.strokeStyle = "#98e2ffb0";
    ctx.lineWidth = ratio;
    for (let sign of [-1, 1]) {
      ctx.moveTo(x + sign * 7 * ratio, y);
      ctx.lineTo(x + sign * W, y);
      ctx.moveTo(x, y + sign * 7 * ratio);
      ctx.lineTo(x, y + sign * H);
    }
    ctx.stroke();
  }
  if (!section) drawRuler(ctx, o, project, ratio, W, H);
  const tick =
    [1, 2, 5, 10, 20, 50].filter((d) => d * scale < 0.24 * W).pop() || 1;
  const y = H - (section ? 14 : 36) * ratio;
  ctx.lineWidth = ratio * 1.4;
  ctx.strokeStyle = "#fff";
  ctx.fillStyle = "#fff";
  ctx.font = 11 * ratio + "px Plex";
  ctx.beginPath();
  ctx.moveTo(10 * ratio, y);
  ctx.lineTo(10 * ratio + tick * scale, y);
  ctx.stroke();
  ctx.fillText(tick + " mm", 10 * ratio, y - 5 * ratio);
}

("use strict");
const offline = typeof embedded !== "undefined",
  tabs = [...document.querySelectorAll("nav button")];
const key = () => $("study").value,
  startKey = new URLSearchParams(location.search).get("study");
if (["025", "000", "034", "035"].includes(startKey))
  $("study").value = startKey;
let serial = 0,
  choice = 0,
  runInfo,
  result,
  rows = [],
  wall,
  patch,
  req = 0,
  renderMode = 0,
  cache,
  prior = null;
const dl = (items) =>
  "<dl>" +
  items.map(([a, b]) => "<dt>" + a + "</dt><dd>" + b + "</dd>").join("") +
  "</dl>";
function group(id, n) {
  [...$(id).children].forEach((b, i) => {
    b.classList.toggle("on", i === n);
    b.setAttribute("aria-pressed", i === n);
  });
}
function bind(id, fn) {
  [...$(id).children].forEach((b, i) => (b.onclick = () => fn(i)));
}
async function compressed(id) {
  if (!offline) {
    const r = await fetch("/cases/" + id + ".gz");
    if (!r.ok) throw Error("Study file missing");
    return new Uint8Array(await r.arrayBuffer());
  }
  const bin = atob(embedded[id]),
    buf = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) buf[i] = bin.charCodeAt(i);
  return buf;
}
async function unpack(id) {
  const buf = await compressed(id);
  return new Uint8Array(
    await new Response(
      new Blob([buf]).stream().pipeThrough(new DecompressionStream("gzip")),
    ).arrayBuffer(),
  );
}
async function read(url, body) {
  if (offline || url.endsWith("meta"))
    return JSON.parse(new TextDecoder().decode(await unpack(url)));
  const r = await fetch(
    url,
    body
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-Planner": "2" },
          body: JSON.stringify(body),
        }
      : {},
  );
  if (!r.ok) throw Error("Could not open analysis");
  return r.json();
}
function save(name, body, type = "application/octet-stream", prefix = key()) {
  const a = document.createElement("a"),
    url = URL.createObjectURL(new Blob([body], { type }));
  a.href = url;
  a.download = "Study-" + prefix + "-" + name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
}
for (const [btn, file] of [
  ["dlMask", "labels"],
  ["dlVsd", "vsd"],
])
  on(btn, async () => {
    const k = key();
    save(file + ".nii.gz", await compressed(k + file), "application/gzip", k);
  });
function refreshLayers() {
  for (let el of $("layers").children) {
    const yes = selectedIds.has(+el.dataset.id);
    el.querySelector("input").checked = yes;
    el.classList.toggle("solo", yes && selectedIds.size === 1);
    el.querySelector("button").textContent =
      yes && selectedIds.size === 1 ? "All" : "Solo";
  }
  $("toggle").textContent =
    selectedIds.size === study.layers.length + (study.imported ? 0 : 1)
      ? "Hide all"
      : "Show all";
  if (renderMode === 2 && heart.gl && study.layers.length) {
    const scan = scanPixels(
      study.vol,
      study.mask.map((x) => (selectedIds.has(x) ? 255 : 0)),
      study.shape,
    );
    heart.volume.load(study, scan);
  }
  drawMRI();
  redraw();
}
function layers() {
  $("layers").replaceChildren();
  const all = () =>
    new Set([...study.layers.map((x) => x.id), ...(study.imported ? [] : [9])]);
  selectedIds = all();
  for (const { id, name } of [
    ...study.layers,
    ...(study.imported ? [] : [{ id: 9, name: "VSD" }]),
  ]) {
    const el = document.createElement("div");
    el.className = "layer";
    el.dataset.id = id;
    el.innerHTML =
      '<label><input type="checkbox" checked><i style="--c:' +
      css(id === 9 ? pink : colors[id]) +
      '"></i>' +
      name +
      (id === 9 ? " <small>Predicted</small>" : "") +
      '</label><button aria-label="Isolate ' +
      name +
      '">Solo</button>';
    el.querySelector("input").onchange = (e) => {
      e.target.checked ? selectedIds.add(id) : selectedIds.delete(id);
      refreshLayers();
    };
    el.querySelector("button").onclick = () => {
      selectedIds =
        selectedIds.size === 1 && selectedIds.has(id) ? all() : new Set([id]);
      refreshLayers();
      if (id === 9 && selectedIds.size === 1) centerVsd();
    };
    $("layers").append(el);
  }
  on("toggle", () => {
    selectedIds =
      selectedIds.size === study.layers.length + (study.imported ? 0 : 1)
        ? new Set()
        : all();
    refreshLayers();
  });
  $("area").innerHTML = dl([
    ["Opening area", fixed(study.area) + " mm²"],
    ["Maximum span", fixed(study.span) + " mm"],
  ]);
  refreshLayers();
}
function fit(index = 0) {
  if (!study) return;
  let front = unit(
    [[0.3, 1, 0.16], [1, 0.1, 0.12], [0.01, 0, 1], mul(study.basis[2], -1)][
      index
    ],
  );
  let up = index === 3 ? study.basis[1] : index === 2 ? [0, 1, 0] : [0, 0, 1];
  const right = unit(cross(up, front));
  cam = {
    yaw: 0,
    pitch: 0,
    mag: 1,
    dx: 0,
    dy: 0,
    front,
    right,
    up: cross(front, right),
    target: index === 3 ? study.start : heart.center,
    span: index === 3 ? study.span * 2.6 : heart.extent,
  };
  redraw();
}
function redraw() {
  if (frame) return;
  frame = requestAnimationFrame(() => {
    frame = 0;
    if (!study || loading || !cam) return;
    if (inHeart()) {
      paintRoute();
      return;
    }
    if (step > 2) return;
    const mode = step === 1 && study.layers.length ? 0 : renderMode,
      cut = checked("cut"),
      alpha = +$("opacity").value / 100;
    const pane = {
      camera: cam,
      visible: [...selectedIds].filter((i) => i !== 9),
      cut: -1,
      display: ["labels", "tissue", "volume"][mode],
      reveal: false,
      threshold: 44,
      absorption: 83,
      light: 94,
      mono: false,
      isolate: true,
    };
    const plan = {
      plane: cut ? (+$("depth").value * heart.extent) / 100 : null,
      target: cam.target,
      span: cam.span,
      mid: study.start,
      alpha,
      through: checked("overlay") || mode === 2,
      colors: selectedIds.has(9)
        ? [checked("fillVsd") ? pink : null, pink]
        : [],
      basis: basis(),
    };
    heart.draw(pane, study, (id) => colors[id], move, plan);
  });
}
function orient(i) {
  resetPlanes();
  group("orientation", i);
  viewMode = i ? "rim" : "native";
  cursor = [...study.start];
  $("zoom").value = 100;
  drawMRI();
}
function centerVsd() {
  selectedIds.add(9);
  showMasks = true;
  $("labels").classList.add("on");
  refreshLayers();
  if (step === 1) {
    restoreSlices();
    orient(1);
  }
  $("cut").checked = true;
  $("depth").hidden = false;
  $("depth").value = 0;
  $("overlay").checked = true;
  $("fillVsd").checked = true;
  $("opacity").value = 38;
  $("opacity").oninput();
  fit(3);
  if (step === 2 && renderMode === 2) render(0);
}
on("whole", () => {
  $("cut").checked = false;
  $("depth").hidden = true;
  $("opacity").value = 100;
  $("opacity").oninput();
  fit(0);
  if (step === 1) {
    restoreSlices();
    orient(0);
  }
});
$("fillVsd").onchange = redraw;
on("center", centerVsd);
bind("orientation", orient);
bind("angles", fit);
on("open3d", () => {
  const big = $("model").classList.contains("large");
  restoreSlices();
  if (!big) {
    $("images").classList.add("large");
    $("model").classList.add("large");
    $("open3d").textContent = "Restore";
  }
  redraw();
  drawMRI();
});
function render(i) {
  renderMode = i;
  group("render", i);
  $("heartTitle").textContent = ["3D heart", "Tissue view", "MRI volume"][i];
  $("overlay").disabled = i === 2;
  refreshLayers();
}
bind("render", render);
$("render").lastElementChild.disabled = !heart.gl;
on("labels", () => {
  showMasks = !showMasks;
  $("labels").classList.toggle("on", showMasks);
  drawMRI();
});
$("mask").oninput = () => {
  $("maskval").textContent = $("mask").value + "%";
  drawMRI();
};
for (const id of ["win", "lev", "zoom", "crosshair"]) $(id).oninput = drawMRI;
on("resetImage", () => {
  $("win").value = 255;
  $("lev").value = 128;
  drawMRI();
});
$("opacity").oninput = () => {
  $("opacityVal").textContent = $("opacity").value + "%";
  redraw();
};
$("cut").onchange = () => {
  $("depth").hidden = !checked("cut");
  redraw();
};
$("overlay").onchange = $("depth").oninput = redraw;
function rank(r) {
  return r.rows
    .filter((x) => x.prediction)
    .map((x) => {
      const t = r.tested.find((t) => t.source === x.source);
      const a = t ? t.A.value : x.prediction[0],
        b = t ? t.B.value : x.prediction[1];
      const group = (b <= r.cap ? 0 : 2) + (t ? 0 : 1);
      return { ...x, a, b, group, test: t, meets: b <= r.cap };
    })
    .sort(
      (x, y) =>
        x.group - y.group ||
        x.a - y.a ||
        x.b - y.b ||
        x.source.localeCompare(y.source),
    );
}
function notice(title, why = "", back = false) {
  $("notice").hidden = !title;
  $("reason").textContent = title;
  $("explain").textContent = why;
  $("back").hidden = !back;
}
function list() {
  $("count").textContent = rows.length;
  $("ordering").textContent =
    step === 3
      ? "Separate chamber simulations. IDs are local to this model."
      : "Separate chamber ranking";
  $("run").hidden = offline || step !== 3;
  $("list").innerHTML = rows
    .map(
      (x, i) =>
        '<button data-n="' +
        i +
        '" aria-label="Candidate ' +
        (i + 1) +
        '"><span>' +
        candidate(i) +
        "</span>" +
        (step === 4
          ? '<small class="' +
            (x.meets ? "within" : "above") +
            '">' +
            (!x.meets ? "Over limit" : x.test ? "Simulated" : "Estimated") +
            "</small>"
          : "") +
        "</button>",
    )
    .join("");
  for (let el of $("list").children) el.onclick = () => pick(+el.dataset.n);
}
function mode(i) {
  if (!sheet.gl && i < 3) i = 4;
  sheet.mode = $("modes").children[i].textContent;
  group("modes", i);
  $("section").hidden = i !== 3;
  $("legend").hidden = i >= 3;
  $("alphaLine").hidden = i >= 2;
  $("foot").textContent =
    i >= 3
      ? "Local chamber · Normalized dimensions"
      : "Drag to rotate · Scroll to zoom · Local chamber model";
  sheet.draw();
}
bind("modes", mode);
if (!sheet.gl)
  for (let i = 0; i < 3; i++) $("modes").children[i].disabled = true;
$("slice").oninput = () => {
  $("pos").textContent = Math.round((100 * $("slice").value) / 112) + "%";
  sheet.draw();
};
$("alpha").oninput = () => {
  sheet.alpha = +$("alpha").value / 100;
  sheet.draw();
};
function detail() {
  const x = rows[choice];
  if (!x) return;
  for (let b of $("list").children)
    b.classList.toggle("on", +b.dataset.n === choice);
  $("patchName").textContent = candidate(choice);
  const top = rows.findIndex((v) => v.source === result.choice);
  if (step === 3) {
    $("summary").innerHTML =
      "<h2>" +
      candidate(choice) +
      "</h2><p>The gold patch separates the two pathways in a model of the local chamber.</p>";
    $("metrics").innerHTML =
      "<h3>Geometry</h3>" +
      dl([
        ["Pattern", x.pattern ? "Flat" : "—"],
        ["Distortion ratio", fixed(x.K, 3)],
        ["Seam error", fixed(x.seam, 3)],
      ]) +
      "<p>Use Section to see both pathways, or Pattern to see the flat outline.</p>";
  } else {
    $("summary").innerHTML =
      "<h3>Simulation result</h3>" +
      (top < 0
        ? "<b>No selection</b>"
        : result.review
          ? '<b class="warn">Review needed</b><p>' +
            candidate(top) +
            " exceeded the pulmonary limit on repeat. No final selection.</p>"
          : "<b>" +
            candidate(top) +
            "</b><p>Lowest tested aortic loss within the limit. Passed the repeat check.</p>") +
      dl([
        ["Simulated", result.tested.length + " of " + rows.length],
        ["Pulmonary limit", fixed(result.cap, 5)],
        ...(result.repeat
          ? [["Repeat loss", fixed(result.repeat.B.value, 5)]]
          : []),
      ]);
    $("metrics").innerHTML =
      "<h3>" +
      candidate(choice) +
      "</h3><p>" +
      (x.test ? "Simulation" : "Model estimate") +
      " · " +
      (x.meets ? "Within limit" : "Over limit") +
      "</p>" +
      dl([
        ["Aortic loss", fixed(x.a, 5)],
        ["Pulmonary loss", fixed(x.b, 5)],
      ]) +
      "<p>Pressure losses in model units.</p>";
  }
}
async function pick(i) {
  if (i < 0 || i >= rows.length) return;
  const token = ++req,
    x = rows[i];
  choice = i;
  detail();
  notice("");
  $("obj").disabled = $("svg").disabled = true;
  sheet.clear();
  patch = null;
  try {
    const data =
      cache.get(i) ||
      (await read(
        "/api/pipeline/" + key() + "/" + runInfo.run + "/" + x.source,
      ));
    if (token !== req || inHeart()) return;
    if (data.source !== x.source) throw Error("Patch mismatch");
    cache.set(i, data);
    patch = data;
    sheet.load(wall, data);
    $("obj").disabled = $("svg").disabled = false;
  } catch (e) {
    if (token === req && !inHeart())
      notice("Patch unavailable", e.message, true);
  }
}
async function analysis(recalc = false) {
  const id = ++serial;
  req++;
  const k = key(),
    url = "/api/pipeline/" + k;
  $("run").disabled = true;
  rows = [];
  choice = 0;
  patch = wall = null;
  cache = new Map();
  sheet.clear();
  $("scores").hidden = true;
  list();
  if (step >= 3 && !inHeart())
    notice(recalc ? "Generating candidates…" : "Loading candidates…");
  try {
    let info = await read(url, recalc ? {} : undefined);
    while (["queued", "running"].includes(info.state)) {
      if (id !== serial) return;
      if (step >= 3 && !inHeart())
        notice(
          [
            "Processing…",
            "Reading MRI…",
            "Generating candidates…",
            "Ranking candidates…",
          ][info.stage] || "Processing…",
        );
      await new Promise((r) => setTimeout(r, 900));
      if (id !== serial) return;
      info = await read(url);
    }
    if (id !== serial) return;
    if (info.state !== "ready")
      throw Error(
        "The local calculation could not finish. Check the configured Python environment.",
      );
    const base = url + "/" + info.run + "/",
      r = await read(base + "result");
    const w = r.rows.some((x) => x.prediction)
      ? await read(base + "wall")
      : null;
    if (id !== serial) return;
    prior = { k, info, r, w };
    applyResult(prior);
  } catch (e) {
    if (id !== serial) return;
    if (prior?.k === k) {
      applyResult(prior);
      $("ordering").textContent = "Run failed. Showing the previous result.";
    } else if (step >= 3 && !inHeart())
      notice("No completed run", e.message, true);
  } finally {
    if (id === serial) $("run").disabled = false;
  }
}
function applyResult(obj) {
  runInfo = obj.info;
  result = obj.r;
  wall = obj.w;
  rows = rank(result);
  choice = 0;
  if (step >= 3 && !inHeart()) showPlan();
}
function showPlan() {
  if (inHeart()) {
    showRoutes();
    return;
  }
  list();
  $("scores").hidden = !rows.length;
  if (!rows.length) {
    $("foot").textContent = "Study " + key();
    notice(
      $("run").disabled && !result
        ? "Loading candidates…"
        : "No qualifying candidates",
      result?.flags?.length
        ? "The opening extends beyond the modeled chamber. No patch was ranked."
        : "",
      true,
    );
    return;
  }
  notice("");
  mode([...$("modes").children].findIndex((b) => b.textContent === sheet.mode));
  if (patch) {
    detail();
    sheet.draw();
  } else pick(choice);
}
on("run", () => {
  result = null;
  analysis(true);
});
on("obj", () => {
  if (patch)
    save(
      "Local-Candidate-" + String(choice + 1).padStart(3, "0") + ".obj",
      "# Normalized model coordinates, no anatomical registration.\n# Adapted from Pace et al. HVSMR-2.0 CC BY 4.0\n" +
        patch.points.map((p) => "v " + p.join(" ")).join("\n") +
        "\n" +
        patch.faces.map((t) => "f " + t.map((i) => i + 1).join(" ")).join("\n"),
      "text/plain",
    );
});
on("svg", () => {
  if (!patch) return;
  const p = patch.flat,
    x = p.map((t) => t[0]),
    y = p.map((t) => t[1]),
    l = Math.min(...x),
    b = Math.min(...y);
  save(
    "Local-Candidate-" + String(choice + 1).padStart(3, "0") + ".svg",
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="' +
      [l - 0.5, b - 0.5, Math.max(...x) - l + 1, Math.max(...y) - b + 1].join(
        " ",
      ) +
      '"><title>Normalized outline · Adapted from Pace et al. HVSMR-2.0 CC BY 4.0</title><polygon fill="none" stroke="black" stroke-width=".03" points="' +
      p.map((t) => t.join(",")).join(" ") +
      '"/></svg>',
    "image/svg+xml",
  );
});
on("csv", () =>
  save(
    "Local-Ranking.csv",
    [
      "Candidate,Source,Aortic loss (model),Pulmonary loss (model),Pulmonary limit,Within limit,Repeat pulmonary loss,Status",
      ...rows.map((x, i) =>
        [
          candidate(i),
          x.test ? "Simulation" : "Estimate",
          x.a,
          x.b,
          result.cap,
          x.meets,
          x.source === result.choice ? result.repeat?.B.value : "",
          x.source === result.choice
            ? result.review
              ? "Repeat failed"
              : "Selected"
            : "",
        ].join(","),
      ),
    ].join("\n"),
    "text/csv",
  ),
);
function goto(n) {
  if (loading || (study?.imported && n >= 3)) return;
  $("next").hidden = study.imported && n === 2;
  const old = step;
  stopScan();
  document.body.classList.remove("expanded");
  $("expandPlan").textContent = "Expand";
  step = n;
  document.body.classList.toggle("routes", inHeart());
  $("second").hidden = !inHeart() || !dual;
  if (old > 2 && n < 3 && !study.imported) {
    attach(heart);
    fit(0);
  }
  if (old < 3 && inHeart()) routeFit(0);
  document.body.dataset.step = n;
  document.body.classList.toggle("plan", n >= 3);
  tabs.forEach((b, i) => {
    b.classList.toggle("on", i === step - 1);
    if (i === step - 1) b.setAttribute("aria-current", "step");
    else b.removeAttribute("aria-current");
  });
  $("next").textContent =
    n < 4 ? tabs[n].lastChild.textContent + "  →" : "Back to MRI";
  $("rail").scrollTop = 0;
  restoreSlices();
  notice("");
  if (innerWidth <= 790) window.scrollTo(0, 0);
  if (n < 3) {
    $("foot").textContent =
      n === 1
        ? "Scroll to move through slices · Shift + scroll to zoom"
        : "Drag to rotate · Scroll to zoom · Shift + drag to pan";
    $("heartTitle").textContent =
      n === 1
        ? study.imported && !study.layers.length
          ? "MRI volume"
          : "3D heart"
        : ["3D heart", "Tissue view", "MRI volume"][renderMode];
    if (old > 2) fit();
    if (n === 1) setTool(tool);
    drawMRI();
    redraw();
  } else {
    showPlan();
    if (!inHeart() && rows.length && innerWidth > 790)
      $("list").children[choice]?.scrollIntoView({ block: "nearest" });
  }
}
tabs.forEach((b, i) => (b.onclick = () => goto(i + 1)));
on("next", () => goto((step % 4) + 1));
on("back", () => {
  goto(1);
  centerVsd();
});
on("fit", () => {
  if (inHeart()) {
    routeFit(0);
    $("routeOpacity").value = 21;
    $("routeOpacity").oninput();
    $("reveal").checked = false;
    $("through").checked = true;
    redraw();
    return;
  }
  if (step >= 3) {
    sheet.alpha = 0.84;
    $("alpha").value = 84;
    $("slice").value = 56;
    $("pos").textContent = "50%";
    sheet.reset();
  } else {
    fit();
    restoreSlices();
    $("whole").click();
    if (step === 1) {
      orient(0);
      $("resetImage").click();
    } else {
      $("cut").checked = false;
      $("depth").hidden = true;
      $("opacity").value = 100;
      $("opacity").oninput();
    }
  }
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") {
    clearMeasure();
    if (document.body.classList.contains("expanded")) $("expandPlan").click();
    restoreSlices();
    drawMRI();
    redraw();
  }
  if (inHeart()) {
    routeKeys(e);
    return;
  }
  if (loading || step < 3 || !rows.length || e.target.matches("input,select"))
    return;
  if (["ArrowDown", "ArrowUp"].includes(e.key)) {
    e.preventDefault();
    pick(choice + (e.key === "ArrowUp" ? -1 : 1));
    $("list").children[choice]?.scrollIntoView({ block: "nearest" });
  }
});
let opening = 0;
async function load() {
  if (key() === "imported") {
    displayImport();
    return;
  }
  importMode(false);
  const k = key(),
    seq = ++opening;
  serial++;
  req++;
  loading = true;
  prior = null;
  result = null;
  $("busy").hidden = false;
  $("busy").textContent = "Opening study " + k + "…";
  try {
    const [m, v, labels, mesh, routeData] = await Promise.all([
      read(k + "meta"),
      unpack(k + "volume"),
      unpack(k + "labels"),
      unpack(k + "mesh"),
      unpack(k + "routes"),
    ]);
    if (seq !== opening) return;
    const offset = new DataView(labels.buffer).getFloat32(108, true);
    if (
      v.length !== m.shape.reduce((a, b) => a * b) ||
      labels.length - offset !== v.length
    )
      throw Error("Mismatched MRI grid");
    study = { ...m, vol: v, mask: labels.subarray(offset), cardiac: true };
    heart.load(
      {
        geometry: mesh.buffer,
        signal: v,
        occupancy: study.mask,
        scan: scanPixels(
          v,
          study.mask.map((i) => (i ? 255 : 0)),
          m.shape,
        ),
      },
      study,
    );
    resetRoutes(routeData, mesh);
    attach(heart);
    renderMode = 0;
    layers();
    fit();
    orient(0);
    group("render", 0);
    showMasks = true;
    $("labels").classList.add("on");
    $("cut").checked = false;
    $("depth").hidden = true;
    $("opacity").value = 100;
    $("opacity").oninput();
    $("overlay").disabled = false;
    $("mask").oninput();
    $("resetImage").click();
    sheet.clear();
    sheet.reset();
    sheet.mode = "Joined";
    sheet.alpha = 0.84;
    $("alpha").value = 84;
    $("slice").value = 56;
    $("pos").textContent = "50%";
    loading = false;
    $("busy").hidden = true;
    analysis();
    if (inHeart()) routeFit(0);
    goto(step);
  } catch (e) {
    $("busy").textContent = e.message;
    const b = document.createElement("button");
    b.textContent = "Retry";
    b.onclick = load;
    $("busy").append(b);
    console.error(e);
  }
}
$("study").onchange = load;
const candidate = (i) => "Candidate #" + String(i + 1).padStart(3, "0");
let routes,
  dual = false,
  slot = 0,
  ids = [0, 1],
  useRoutes = true,
  stars = new Set(),
  onlyStars = false,
  part = 0,
  station = 18,
  playTimer,
  routeMesh,
  tool = 0,
  routeCache = new Map(),
  secondReady = false;
const inHeart = () => step >= 3 && useRoutes,
  routeId = () => ids[slot];
function resetRoutes(bytes, mesh) {
  const n = new DataView(bytes.buffer).getUint32(0, true);
  routes = JSON.parse(new TextDecoder().decode(bytes.subarray(4, 4 + n)));
  const metrics = (r) => [r.outside, r.loss, r.volume];
  const fields = [0, 1, 2].map((i) => routes.rows.map((r) => metrics(r)[i]));
  const mins = fields.map((a) => Math.min(...a)),
    span = fields.map((a, i) => Math.max(...a) - mins[i] || 1);
  for (let r of routes.rows)
    r.score = metrics(r).reduce(
      (s, x, i) => s + ((x - mins[i]) / span[i]) * (i === 0 ? 50 : 25),
      0,
    );
  routes.points = new Float32Array(bytes.buffer, n + 4);
  routeMesh = mesh;
  secondReady = false;
  second.clear();
  stopScan();
  routeCache.clear();
  ids = [0, 1];
  slot = 0;
  part = 0;
  station = 18;
  dual = false;
  $("find").value = "";
  $("intersect").checked = false;
  $("slots").hidden = true;
  $("compare").textContent = "Compare two designs";
  $("second").hidden = true;
  $("favorites").classList.remove("on");
  onlyStars = false;
  stars = new Set();
  try {
    stars = new Set(
      JSON.parse(localStorage.getItem("heart-favorites-v1-" + key()) || "[]"),
    );
  } catch {}
  group("parts", 0);
  group("pool", useRoutes ? 0 : 1);
  group("slots", 0);
  resetPlanes();
}
function routeGeometry(i) {
  if (routeCache.has(i)) return routeCache.get(i);
  const x = routes.rows[i],
    a = routes.points,
    N = 49 * 64 * 3,
    k = x.i * 4 * N,
    off = 24 * N + x.i * 49 * 3;
  const grid = Array.from({ length: 49 }, (_, j) =>
    Array.from({ length: 64 }, (_, l) => {
      const addr = k + (j * 64 + l) * 3;
      return [addr, addr + 1, addr + 2].map(
        (t) =>
          a[t] +
          x.w[0] * (a[t + N] - a[t]) +
          x.w[1] * (a[t + 2 * N] - a[t]) +
          x.w[2] * (a[t + 3 * N] - a[t]),
      );
    }),
  );
  const centers = Array.from({ length: 49 }, (_, j) =>
    Array.from(a.subarray(off + j * 3, off + j * 3 + 3)),
  );
  const r = { ...x, grid, centers };
  if (routeCache.size >= 8) routeCache.delete(routeCache.keys().next().value);
  routeCache.set(i, r);
  return r;
}
function routeFit(i) {
  if (!routes) return;
  const a = study.start,
    b = routes.end,
    axis = unit(sub(b, a)),
    mid = mul(plus(a, b), 0.5),
    r = routeGeometry(0);
  const e = r.grid[48],
    direction = unit(cross(sub(e[0], b), sub(e[16], b)));
  const edge = unit(sub(r.grid[0][0], a)),
    surf = unit(sub(r.grid[24][16], r.centers[24]));
  const lateral = unit(plus(plus(surf, edge, 0.58), axis, -0.3));
  const front = [
    unit([0.3, 1, 0.16]),
    lateral,
    mul(study.basis[2], -1),
    direction,
  ][i];
  let up = i === 1 ? axis : i === 2 ? study.basis[1] : [0, 0, 1];
  if (Math.abs(dot(front, up)) > 0.94) up = [0, 1, 0];
  if (Math.abs(dot(front, up)) > 0.94) up = [1, 0, 0];
  const right = unit(cross(up, front));
  const diameter = 2 * Math.max(...e.map((v) => Math.hypot(...sub(v, b))));
  const span = [
    heart.extent,
    Math.max(routes.length * 1.56, diameter * 1.5, study.span * 1.5),
    study.span * 2.05,
    diameter * 1.9,
  ][i];
  cam = {
    yaw: 0,
    pitch: 0,
    mag: 1,
    dx: 0,
    dy: 0,
    front,
    right,
    up: cross(front, right),
    target: [heart.center, mid, a, b][i],
    span,
  };
  group("camera", i);
  redraw();
}
function routeParts(view, index) {
  const data = routeGeometry(ids[index]),
    G = data.grid,
    surface = G.map((q) => [...q, q[0]]);
  const radius = Math.max(0.13, routes.length * 0.0085),
    buffers = [],
    tints = [];
  const add = (mesh, col) => {
    buffers.push(mesh);
    tints.push(col);
  };
  const tube = (arr, r, c) => add(Shape4.mesh(Shape4.tube(arr, r, 10)), c);
  const ring = (q, r, c) => tube([...q, q[0]], r, c);
  if (part === 3) add(Shape4.mesh(surface), [110, 206, 255]);
  else {
    if (part !== 2)
      add(Shape4.mesh(surface.map((q) => q.slice(0, 33))), index ? mint : gold);
    if (part !== 1)
      add(Shape4.mesh(surface.map((q) => q.slice(32))), [114, 149, 186]);
  }
  if (checked("seams") && part !== 3)
    for (const k of [0, 32])
      tube(
        G.map((q) => q[k]),
        radius * 0.8,
        [255, 241, 204],
      );
  if (checked("line")) tube(data.centers, radius, white);
  if (checked("rimOn")) ring(G[0], radius * 1.65, pink);
  ring(G[48], radius * 1.45, coral);
  if (checked("marker") && station !== 0 && station !== 48)
    ring(G[station], radius, white);
  view.fillLayer = -1;
  view.load(merge(buffers), { layers: tints.map((_, id) => ({ id })) }, true);
  view.mapping = tints;
}
function paintRoute() {
  if (!routes || !inHeart()) return;
  for (let j = 0; j < 1 + Number(dual); j++) {
    const view = painters[j];
    const pane = {
      camera: cam,
      visible: [1, 2, 3, 4, 5, 6, 7, 8],
      cut: -1,
      display: "labels",
      reveal: checked("reveal"),
    };
    view.draw(pane, study, (id) => colors[id], move, {
      plane: null,
      mid: mul(plus(study.start, routes.end), 0.5),
      target: cam.target,
      span: cam.span,
      radius: Math.max(routes.length * 0.62, study.span * 0.74),
      alpha: +$("routeOpacity").value / 100,
      through: checked("through"),
      colors: view.mapping,
      basis: basis(),
    });
  }
}
function updateRoute() {
  if (!inHeart() || !routes) return;
  if (dual && !secondReady) {
    second.load(
      { geometry: routeMesh.buffer, signal: study.vol, occupancy: study.mask },
      study,
    );
    secondReady = true;
  }
  $("second").hidden = !dual;
  $("images").classList.toggle("duo", dual);
  $("heartTitle").textContent = (dual ? "A  ·  " : "") + candidate(ids[0]);
  $("tagB").textContent = "B  ·  " + candidate(ids[1]);
  $("routeName").textContent = candidate(routeId());
  $("star").textContent = stars.has(routeId()) ? "★" : "☆";
  const row = routes.rows[routeId()];
  $("routeStats").innerHTML = dl([
    ["Path length", fixed(row.path) + " mm"],
    ["Patch area", fixed(row.patch) + " mm²"],
    ["Tunnel volume", fixed(row.volume, 2) + " mL"],
    ["Minimum area", fixed(Math.min(...row.area)) + " mm²"],
    ...(step === 4
      ? [
          ["Score", fixed(row.score, 2)],
          ["Outside RV mask", fixed(row.outside, 1) + "%"],
          ["Loss per mL/s", fixed(row.loss, 5)],
        ]
      : []),
  ]);
  for (let j = 0; j < 1 + Number(dual); j++) routeParts(painters[j], j);
  $("routeLegend").innerHTML =
    (part === 3
      ? '<span style="--c:#6eceff">Tunnel</span>'
      : (part === 2
          ? ""
          : '<span style="--c:#ffc361">Patch' +
            (dual ? " A" : "") +
            "</span>" +
            (dual ? '<span style="--c:#46d9c0">Patch B</span>' : "")) +
        (part === 1 ? "" : '<span style="--c:#7295ba">Support</span>')) +
    (checked("rimOn") ? '<span style="--c:#ff5da2">VSD</span>' : "") +
    '<span style="--c:#ff724b">Aortic end</span>';
  drawStation();
  redraw();
}
function drawStation() {
  if (!routes || !inHeart()) return;
  const r = routeGeometry(routeId()),
    q = r.grid[station],
    p = r.centers[station],
    u = unit(sub(q[0], p)),
    n = unit(cross(u, sub(q[16], p))),
    v = unit(cross(n, u));
  reslice(
    { c: $("crossMRI"), p, u, v, n },
    Math.max(...q.map((x) => Math.hypot(...sub(x, p)))) * 2.75,
    q,
  );
  $("dimensions").innerHTML = dl([
    ["Section area", fixed(r.area[station]) + " mm²"],
  ]);
  $("where").textContent = station + 1 + " / 49";
  $("station").value = station;
}
function routeList(scroll = false) {
  const needle = $("find")
    .value.trim()
    .toLowerCase()
    .replace("candidate", "")
    .replace("#", "")
    .trim();
  const el = $("browse");
  el.innerHTML =
    routes.rows
      .map((r, i) => {
        if (
          (onlyStars && !stars.has(i)) ||
          !candidate(i).slice(-3).includes(needle)
        )
          return "";
        return (
          '<button data-route="' +
          i +
          '" class="' +
          (i === routeId() ? "on" : "") +
          '"><span>' +
          candidate(i) +
          "</span><small>" +
          (stars.has(i) ? "★ " : "") +
          (dual && ids.includes(i)
            ? ids[0] === i
              ? "A"
              : "B"
            : step === 4
              ? fixed(r.score, 2)
              : "") +
          "</small></button>"
        );
      })
      .join("") || "<p>No matching candidates.</p>";
  if (step === 4 && el.firstElementChild.tagName === "BUTTON")
    el.insertAdjacentHTML(
      "afterbegin",
      '<div class="rankHead">Ranked designs <span>Score</span></div>',
    );
  if (scroll && innerWidth > 790)
    el.querySelector(".on")?.scrollIntoView({ block: "nearest" });
}
function selectRoute(i) {
  if (dual && ids[1 - slot] === i) ids[1 - slot] = ids[slot];
  ids[slot] = i;
  routeList();
  updateRoute();
}
on("browse", (e) => {
  const b = e.target.closest("[data-route]");
  if (b) selectRoute(+b.dataset.route);
});
function routeKeys(e) {
  if (
    e.target.matches("input,select") ||
    !["ArrowUp", "ArrowDown"].includes(e.key)
  )
    return;
  const a = [...$("browse").querySelectorAll("button")],
    cur = a.findIndex((b) => b.classList.contains("on"));
  if (!a.length) return;
  e.preventDefault();
  const next =
    +a[clamp(cur + (e.key === "ArrowUp" ? -1 : 1), 0, a.length - 1)].dataset
      .route;
  selectRoute(next);
  routeList(true);
}
function showRoutes() {
  if (!routes) return;
  notice("");
  routeList(true);
  updateRoute();
  $("foot").textContent =
    "Drag to rotate · Scroll to zoom · Shift + drag to pan";
}
bind("pool", (i) => {
  if (useRoutes === (i === 0)) return;
  useRoutes = !i;
  group("pool", i);
  stopScan();
  if (useRoutes) routeFit(0);
  goto(step);
});
bind("camera", routeFit);
bind("parts", (i) => {
  part = i;
  group("parts", i);
  updateRoute();
});
on("focusPatch", () => routeFit(1));
on("expandPlan", () => {
  $("expandPlan").textContent = document.body.classList.toggle("expanded")
    ? "Restore"
    : "Expand";
  redraw();
});
$("routeOpacity").oninput = () => {
  $("routeValue").textContent = $("routeOpacity").value + "%";
  redraw();
};
for (const k of ["reveal", "through"]) $(k).oninput = redraw;
for (const k of ["seams", "rimOn", "marker", "line"])
  $(k).oninput = updateRoute;
on("compare", () => {
  dual = !dual;
  slot = dual ? 1 : 0;
  if (dual && ids[0] === ids[1]) ids[1] = (ids[0] + 1) % 288;
  $("slots").hidden = !dual;
  group("slots", slot);
  $("compare").textContent = dual ? "Close comparison" : "Compare two designs";
  routeList(true);
  updateRoute();
});
bind("slots", (i) => {
  slot = i;
  group("slots", i);
  routeList(true);
  updateRoute();
});
$("find").oninput = () => routeList();
on("favorites", () => {
  onlyStars = !onlyStars;
  $("favorites").classList.toggle("on", onlyStars);
  routeList();
});
on("star", () => {
  let i = routeId();
  stars.has(i) ? stars.delete(i) : stars.add(i);
  try {
    localStorage.setItem(
      "heart-favorites-v1-" + key(),
      JSON.stringify([...stars]),
    );
  } catch {}
  routeList();
  updateRoute();
});
function stopScan() {
  clearInterval(playTimer);
  playTimer = null;
  $("scan").textContent = "Scan";
}
function seek(i) {
  station = i;
  $("marker").checked = true;
  updateRoute();
}
on("scan", () => {
  if (playTimer) {
    stopScan();
    return;
  }
  $("scan").textContent = "Pause";
  playTimer = setInterval(() => seek((station + 1) % 49), 180);
});
on("narrow", () => {
  stopScan();
  seek(routes.rows[routeId()].narrow);
});
$("station").oninput = () => {
  stopScan();
  seek(+$("station").value);
};
on("inspect", () => {
  goto(1);
  centerVsd();
  $("intersect").checked = true;
  drawMRI();
});
$("intersect").oninput = drawMRI;
on("exportRoutes", () =>
  save(
    "In-heart-ranking.csv",
    [
      "Candidate,Score,Path mm,Patch mm2,Minimum section mm2,Tunnel mL,Outside RV percent,Estimated viscous loss mmHg per mL per s",
      ...routes.rows.map((r, i) =>
        [
          candidate(i),
          r.score,
          r.path,
          r.patch,
          Math.min(...r.area),
          r.volume,
          r.outside,
          r.loss,
        ].join(","),
      ),
    ].join("\n"),
    "text/csv",
  ),
);
function clearMeasure() {
  for (const o of slices) o.measure = null;
  $("clearRuler").hidden = true;
  drawMRI();
}
function resetPlanes() {
  clearMeasure();
  for (const o of slices) o.pan = [0, 0];
}
function setTool(i) {
  tool = i;
  group("imageTools", i);
  for (const o of slices)
    o.c.style.cursor = [
      "crosshair",
      "grab",
      "zoom-in",
      "ew-resize",
      "crosshair",
    ][i];
  $("foot").textContent = [
    "Scroll for slices · Shift + scroll to zoom",
    "Drag to pan the MRI",
    "Drag vertically to zoom",
    "Drag horizontally for window and vertically for level",
    "Drag across a slice to measure · Esc to clear",
  ][i];
}
bind("imageTools", setTool);
on("clearRuler", clearMeasure);
for (const o of slices) {
  const c = o.c,
    locate = c.onpointerdown;
  let drag;
  function point(e) {
    const rect = c.getBoundingClientRect();
    return plus(
      plus(o.p, o.u, (e.clientX - rect.left - rect.width / 2) / o.scale),
      o.v,
      (e.clientY - rect.top - rect.height / 2) / o.scale,
    );
  }
  c.onpointerdown = (e) => {
    if (!o.scale || loading) return;
    if (tool === 0) {
      locate(e);
      return;
    }
    c.setPointerCapture(e.pointerId);
    drag = {
      x: e.clientX,
      y: e.clientY,
      pan: o.pan || [0, 0],
      zoom: +$("zoom").value,
      win: +$("win").value,
      lev: +$("lev").value,
    };
    if (tool === 4) {
      o.measure = [point(e), point(e)];
      $("clearRuler").hidden = false;
      drawMRI();
    }
  };
  c.onpointermove = (e) => {
    if (!drag) return;
    const x = e.clientX - drag.x,
      y = e.clientY - drag.y;
    if (tool === 1)
      o.pan = [drag.pan[0] - x / o.scale, drag.pan[1] - y / o.scale];
    if (tool === 2) $("zoom").value = drag.zoom * Math.exp(-0.009 * y);
    if (tool === 3) {
      $("win").value = drag.win + x;
      $("lev").value = drag.lev - y;
    }
    if (tool === 4 && o.measure) o.measure[1] = point(e);
    drawMRI();
  };
  c.onpointerup = (e) => {
    if (drag) c.onpointermove(e);
    drag = null;
  };
  c.onpointercancel = c.onlostpointercapture = () => (drag = null);
}
function drawRuler(ctx, o, project, ratio, W, H) {
  if (!o.measure || Math.abs(dot(sub(o.measure[0], o.p), o.n)) > 0.0001) return;
  const [a, b] = o.measure.map(project),
    label = fixed(Math.hypot(...sub(...o.measure)), 2) + " mm";
  ctx.save();
  ctx.strokeStyle = ctx.fillStyle = "#ffe285";
  ctx.lineWidth = 2 * ratio;
  ctx.beginPath();
  ctx.moveTo(...a);
  ctx.lineTo(...b);
  ctx.stroke();
  for (const x of [a, b]) {
    ctx.beginPath();
    ctx.arc(...x, 3.8 * ratio, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.font = "bold " + 13 * ratio + "px Plex";
  const tw = ctx.measureText(label).width + 14 * ratio;
  const x = clamp((a[0] + b[0] - tw) / 2, 0, W - tw),
    y = clamp((a[1] + b[1]) / 2 - 34 * ratio, 0, H - 24 * ratio);
  ctx.fillRect(x, y, tw, 23 * ratio);
  ctx.fillStyle = "#171c26";
  ctx.fillText(label, x + 7 * ratio, y + 16 * ratio);
  ctx.restore();
}

function surfaceData(bytes) {
  const [n, m] = new Uint32Array(bytes, 0, 2);
  return {
    points: new Float32Array(bytes, 8, n * 6),
    tris: new Uint32Array(bytes, 8 + n * 24, m),
  };
}
function meshOf(q) {
  return surfaceData(Shape4.mesh(q));
}
function makeExports(i) {
  const r = routeGeometry(i),
    q = r.grid.map((v) => [...v, v[0]]);
  return {
    patch: meshOf(q.map((v) => v.slice(0, 33))),
    support: meshOf(q.map((v) => v.slice(32))),
    tunnel: meshOf(q),
    path: meshOf(
      Shape4.tube(r.centers, Math.max(0.18, routes.length * 0.009), 12),
    ),
    vsd: meshOf(Shape4.tube(q[0], 0.25, 12)),
    aorta: meshOf(Shape4.tube(q[48], 0.25, 12)),
  };
}
function toOBJ(mesh, name) {
  const v = mesh.points,
    t = mesh.tris,
    lines = [
      "# MRI RAS coordinates in mm. Derived from Pace et al., HVSMR-2.0 CC BY 4.0",
      "o " + name,
    ];
  for (let j = 0; j < v.length; j += 6)
    lines.push(
      "v " + study.origin.map((o, k) => (o + v[j + k]).toFixed(6)).join(" "),
    );
  const id = (n) =>
    mesh.tris.length === 48 * 64 * 6
      ? Math.floor(n / 65) * 65 + ((n % 65) % 64) + 1
      : n + 1;
  for (let j = 0; j < t.length; j += 3)
    lines.push("f " + [id(t[j]), id(t[j + 1]), id(t[j + 2])].join(" "));
  return lines.join("\n") + "\n";
}
function glbModel(i, parts) {
  const doc = {
    asset: {
      version: "2.0",
      generator: "Surgical Baffle Planner",
      copyright:
        "Adapted from Pace et al. HVSMR-2.0, CC BY 4.0 https://doi.org/10.6084/m9.figshare.c.7074755.v2",
    },
    scene: 0,
    scenes: [{ name: "Study " + key() + " / " + candidate(i), nodes: [] }],
    nodes: [],
    meshes: [],
    accessors: [],
    bufferViews: [],
    materials: [],
    buffers: [],
  };
  const data = [];
  let at = 0;
  function add(a, type, lo, hi) {
    const view =
      doc.bufferViews.push({
        buffer: 0,
        byteOffset: at,
        byteLength: a.byteLength,
        target: type === "VEC3" ? 34962 : 34963,
      }) - 1;
    data.push(a);
    at += a.byteLength;
    return (
      doc.accessors.push({
        bufferView: view,
        componentType: type === "VEC3" ? 5126 : 5125,
        count: a.length / (type === "VEC3" ? 3 : 1),
        type,
        min: lo,
        max: hi,
      }) - 1
    );
  }
  function put(name, mesh, c, opacity = 1) {
    const n = mesh.points.length / 6,
      pos = new Float32Array(n * 3),
      norm = new Float32Array(n * 3),
      lo = [Infinity, Infinity, Infinity],
      hi = lo.map((x) => -x);
    for (let j = 0; j < n; j++) {
      const v = mesh.points,
        k = 6 * j;
      const co = [
        v[k] - heart.center[0],
        v[k + 2] - heart.center[2],
        heart.center[1] - v[k + 1],
      ];
      const normal = unit([v[k + 3], v[k + 5], -v[k + 4]]);
      norm.set(Math.hypot(...normal) > 0.01 ? normal : [0, 1, 0], j * 3);
      for (let l = 0; l < 3; l++) {
        let a = (pos[j * 3 + l] = Math.fround(0.001 * co[l]));
        lo[l] = Math.min(lo[l], a);
        hi[l] = Math.max(hi[l], a);
      }
    }
    const material =
      doc.materials.push({
        name,
        doubleSided: true,
        alphaMode: opacity < 1 ? "BLEND" : "OPAQUE",
        pbrMetallicRoughness: {
          baseColorFactor: [...c.map((x) => (x / 255) ** 2.2), opacity],
          metallicFactor: 0,
          roughnessFactor: 0.62,
        },
      }) - 1;
    const idx =
      doc.meshes.push({
        name,
        primitives: [
          {
            attributes: {
              POSITION: add(pos, "VEC3", lo, hi),
              NORMAL: add(norm, "VEC3"),
            },
            indices: add(mesh.tris, "SCALAR"),
            material,
          },
        ],
      }) - 1;
    doc.scenes[0].nodes.push(doc.nodes.push({ name, mesh: idx }) - 1);
  }
  put("Patch · " + candidate(i), parts.patch, gold);
  put("Tunnel support", parts.support, slate, 0.66);
  put("Tunnel centerline", parts.path, white);
  put("VSD inlet", parts.vsd, pink);
  put("Aortic end", parts.aorta, coral);
  for (const p of heart.pieces)
    put(study.layers.find((x) => x.id === p.id).name, p, colors[p.id], 0.16);
  doc.buffers.push({ byteLength: at });
  const json = new TextEncoder().encode(JSON.stringify(doc)),
    n = (json.length + 3) & ~3;
  const file = new Uint8Array(28 + n + at);
  new Uint32Array(file.buffer, 0, 5).set([
    0x46546c67,
    2,
    file.length,
    n,
    0x4e4f534a,
  ]);
  file.fill(32, 20, 20 + n);
  file.set(json, 20);
  new Uint32Array(file.buffer, 20 + n, 2).set([at, 0x004e4942]);
  let cursor = 28 + n;
  for (const arr of data) {
    file.set(
      new Uint8Array(arr.buffer, arr.byteOffset, arr.byteLength),
      cursor,
    );
    cursor += arr.byteLength;
  }
  return file;
}
function patchSolid(m) {
  // Offset along the local surface normals, then close the four boundary strips.
  const pts = [],
    faces = [],
    boundary = new Map(),
    a = m.points,
    n = a.length / 6;
  for (let s of [0.5, -0.5])
    for (let j = 0; j < a.length; j += 6)
      pts.push(
        plus(
          Array.from(a.slice(j, j + 3)),
          Array.from(a.slice(j + 3, j + 6)),
          s,
        ),
      );
  for (let j = 0; j < m.tris.length; j += 3) {
    const tri = Array.from(m.tris.slice(j, j + 3));
    faces.push(tri, tri.map((k) => k + n).reverse());
    for (let l = 0; l < 3; l++) {
      const b = tri[l],
        c = tri[(l + 1) % 3],
        k = Math.min(b, c) * n + Math.max(b, c);
      if (boundary.has(k)) boundary.delete(k);
      else boundary.set(k, [b, c]);
    }
  }
  for (const [b, c] of boundary.values())
    faces.push([c, b, b + n], [c, b + n, c + n]);
  const buf = new ArrayBuffer(84 + 50 * faces.length),
    d = new DataView(buf);
  d.setUint32(80, faces.length, true);
  let o = 84;
  for (const t of faces) {
    const [x, y, z] = t.map((j) => pts[j]);
    for (let v of [...unit(cross(sub(y, x), sub(z, x))), ...x, ...y, ...z]) {
      d.setFloat32(o, v, true);
      o += 4;
    }
    o += 2;
  }
  return buf;
}
let exporting;
on("exportSelected", () => {
  const i = routeId();
  exporting = {
    i,
    parts: makeExports(i),
    name: "Candidate-" + String(i + 1).padStart(3, "0"),
  };
  $("exportTitle").textContent = candidate(i);
  $("exportStudy").textContent =
    "Study " + key() + (dual ? " · View " + (slot ? "B" : "A") : "");
  $("exportDialog").showModal();
});
for (const [btn, file] of [
  ["patchObj", "patch"],
  ["tunnelObj", "tunnel"],
])
  on(btn, () =>
    save(
      exporting.name + "-" + file + ".obj",
      toOBJ(exporting.parts[file], exporting.name + "-" + file),
      "text/plain",
    ),
  );
on("patchStl", () =>
  save(
    exporting.name + "-patch-1mm.stl",
    patchSolid(exporting.parts.patch),
    "model/stl",
  ),
);
on("glb", () =>
  save(
    exporting.name + "-heart.glb",
    glbModel(exporting.i, exporting.parts),
    "model/gltf-binary",
  ),
);

let imported = null;
function importMode(enabled) {
  document.body.classList.toggle("imported", enabled);
  const noMask = enabled && !study.layers.length;
  document.body.classList.toggle("noMask", noMask);
  for (const t of tabs.slice(2)) {
    t.disabled = enabled;
    t.title = enabled ? "Requires the original study assets" : "";
  }
  $("render").children[0].disabled = $("render").children[1].disabled = noMask;
  $("next").hidden = enabled && step === 2;
  $("anatomy").querySelector("h2").textContent = noMask
    ? "MRI volume"
    : "Structures";
}
function displayImport() {
  if (step > 2) goto(1);
  ++serial;
  req++;
  loading = true;
  stopScan();
  routes = null;
  routeCache.clear();
  second.clear();
  sheet.clear();
  result = null;
  rows = [];
  prior = null;
  study = imported;
  importMode(true);
  const noMask = !study.layers.length;
  heart.load(
    {
      geometry: study.mesh,
      signal: study.vol,
      occupancy: study.mask,
      scan: scanPixels(
        study.vol,
        noMask ? null : study.mask.map((i) => (i ? 255 : 0)),
        study.shape,
      ),
    },
    study,
  );
  heart.mapping = [];
  renderMode = noMask ? 2 : 0;
  layers();
  fit();
  orient(0);
  group("render", renderMode);
  showMasks = true;
  $("labels").classList.add("on");
  $("cut").checked = false;
  $("depth").hidden = true;
  $("opacity").value = 100;
  $("opacity").oninput();
  $("resetImage").click();
  loading = false;
  $("busy").hidden = true;
  goto(1);
}
on("import", () => {
  $("importStatus").textContent = "";
  $("importDialog").showModal();
});
on("readScan", async () => {
  const files = Array.from($("scanInput").files),
    label = $("maskInput").files[0];
  $("readScan").disabled = true;
  $("importStatus").textContent = "Reading MRI…";
  try {
    check(files.length, "Choose an MRI file or DICOM series.");
    check(
      files.reduce((a, b) => a + b.size, 0) + (label?.size || 0) <= limitBytes,
      "Choose up to 256 MiB of data.",
    );
    const a = files.length === 1 ? await nifti(files[0]) : await dicom(files);
    const m = canonical(a, label ? await nifti(label) : null);
    m.mesh = segmentMeshes(m);
    check(
      m.layers.length || heart.gl,
      "WebGL 2 is needed for an unsegmented volume.",
    );
    if (!$("importDialog").open) return;
    imported = m;
    if (![...$("study").options].some((o) => o.value === "imported"))
      $("study").add(new Option("Imported MRI", "imported"));
    $("study").value = "imported";
    displayImport();
    $("importDialog").close();
  } catch (e) {
    $("importStatus").textContent = e.message || "Unable to read MRI.";
  } finally {
    $("readScan").disabled = false;
  }
});

const resizer = new ResizeObserver(() => {
  redraw();
  drawMRI();
  sheet.draw();
});
resizer.observe($("desktop"));
resizer.observe($("model"));
resizer.observe($("second"));
new ResizeObserver(() => {
  if (inHeart() && routes && !loading) drawStation();
}).observe($("crossMRI"));
$("importDialog").showModal();

on("reopen", () => $("importDialog").showModal());
