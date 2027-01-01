"use strict";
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
          gl.uniform1f(u.opacity, 0.31);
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
