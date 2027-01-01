"use strict";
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
