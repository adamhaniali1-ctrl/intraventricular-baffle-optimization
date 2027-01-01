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
