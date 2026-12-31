"use client";

import { useEffect, useRef, type RefObject } from "react";
import { BORDER, G, PLACES, STEEP } from "@/lib/range";

export interface Ground { height: Uint16Array; relief: ImageBitmap }
export interface Camera { yaw: number; pitch: number; zoom: number; x: number; y: number }
export const HOME: Camera = { yaw: -0.1, pitch: 0.95, zoom: 1.3, x: -0.13, y: -0.04 };
const HALF = G.nx / 2, FOV = 0.5;

const VERT = `#version 300 es
in vec2 cell; in float h; uniform mat4 m; out vec2 uv; out float z;
void main(){ uv=(cell+.5)/vec2(${G.nx}.,${G.ny}.); z=h;
  gl_Position=m*vec4((cell.x+.5-${HALF}.)/${HALF}.,(${G.ny / 2}.-cell.y-.5)/${HALF}.,(h-1500.)*${STEEP}/${HALF * G.cell}.,1.); }`;
const FRAG = `#version 300 es
precision highp float;
in vec2 uv; in float z; uniform sampler2D relief, snow; uniform float seen; out vec4 o;
void main(){
  float s=texture(relief,uv).r;
  float t=clamp((z-900.)/2500.,0.,1.);
  vec3 land=mix(vec3(.035,.085,.155),vec3(.17,.255,.365),t)*(.28+1.25*s);
  vec3 v=texture(snow,uv).rgb;
  float white=mix(v.r,v.g,seen);
  vec3 c=mix(land,vec3(.95,.975,1.)*(.42+.66*s),white);
  c=mix(c,vec3(.30,.31,.36)*(.5+.6*s),v.b*seen*.85);
  vec2 e=min(uv,1.-uv)*vec2(${G.nx}.,${G.ny}.);
  o=vec4(mix(vec3(.012,.043,.09),c,smoothstep(0.,14.,min(e.x,e.y))),1.);
}`;
const LV = `#version 300 es
in vec3 p; uniform mat4 m; void main(){ gl_Position=m*vec4(p,1.); gl_Position.z-=.0016*gl_Position.w; }`;
const LF = `#version 300 es
precision mediump float; uniform vec4 c; out vec4 o; void main(){ o=c; }`;

type Mat = number[];
const mul = (a: Mat, b: Mat): Mat => Array.from({ length: 16 }, (_, i) => { const c = i >> 2, r = i & 3; let s = 0; for (let k = 0; k < 4; k++) s += a[k * 4 + r]! * b[c * 4 + k]!; return s; });

/** Clip matrix for a camera that looks at (x, y) on the ground, and the camera's own position. */
function view(c: Camera, aspect: number) {
  const tall = G.ny / G.nx, t = Math.tan(FOV / 2);
  // far enough back for the whole range to fit, whatever the shape of the frame
  const fit = Math.max((1.04 * (tall * Math.sin(c.pitch) + 0.12)) / t, (1.06 + 0.25 * Math.cos(c.pitch)) / (t * aspect)) + tall * Math.cos(c.pitch) * 0.45;
  const d = fit / c.zoom, sy = Math.sin(c.yaw), cy = Math.cos(c.yaw), sp = Math.sin(c.pitch), cp = Math.cos(c.pitch);
  const back = [sy * cp, -cy * cp, sp], right = [cy, sy, 0], up = [-sy * sp, cy * sp, cp];
  const eye = [c.x + back[0]! * d, c.y + back[1]! * d, back[2]! * d];
  const dot = (a: number[]) => -(a[0]! * eye[0]! + a[1]! * eye[1]! + a[2]! * eye[2]!);
  const look = [right[0]!, up[0]!, back[0]!, 0, right[1]!, up[1]!, back[1]!, 0, right[2]!, up[2]!, back[2]!, 0, dot(right), dot(up), dot(back), 1];
  const near = Math.max(0.05, d - 2.6), far = d + 3.2;
  const proj = [1 / (t * aspect), 0, 0, 0, 0, 1 / t, 0, 0, 0, 0, (far + near) / (near - far), -1, 0, 0, (2 * far * near) / (near - far), 0];
  return { m: mul(proj, look), eye, back, right, up, t, aspect };
}
const lift = (h: number) => ((h - 1500) * STEEP) / (HALF * G.cell);

/** The range in 3D with one layer of snow on it. Several can share one camera. Drawn only when something changes. */
export function Range3D({ ground, snow, seen, camera, painters, onPick, pick, label }: {
  ground: Ground; snow: Uint8Array; seen: boolean; camera: RefObject<Camera>; painters: RefObject<Set<() => void>>;
  onPick: (cell: [number, number]) => void; pick: [number, number] | null; label: string;
}) {
  const canvas = useRef<HTMLCanvasElement>(null), names = useRef<HTMLDivElement>(null);
  const latest = useRef({ snow, pick, onPick });
  const upload = useRef<(() => void) | null>(null);
  latest.current = { snow, pick, onPick };

  useEffect(() => {
    const cv = canvas.current!, gl = cv.getContext("webgl2", { antialias: true, alpha: false, powerPreference: "high-performance" });
    if (!gl) return;
    const program = (v: string, f: string) => {
      const p = gl.createProgram()!;
      for (const [kind, src] of [[gl.VERTEX_SHADER, v], [gl.FRAGMENT_SHADER, f]] as const) {
        const s = gl.createShader(kind)!; gl.shaderSource(s, src); gl.compileShader(s); gl.attachShader(p, s);
      }
      gl.linkProgram(p);
      return p;
    };
    const at = (x: number, y: number) => {
      const i = Math.max(0, Math.min(G.nx - 2, Math.floor(x - 0.5))), j = Math.max(0, Math.min(G.ny - 2, Math.floor(y - 0.5))), fx = Math.max(0, Math.min(1, x - 0.5 - i)), fy = Math.max(0, Math.min(1, y - 0.5 - j)), h = ground.height, k = j * G.nx + i;
      return (h[k]! * (1 - fx) + h[k + 1]! * fx) * (1 - fy) + (h[k + G.nx]! * (1 - fx) + h[k + G.nx + 1]! * fx) * fy;
    };
    const world = (x: number, y: number, extra = 0): [number, number, number] => [(x - HALF) / HALF, (G.ny / 2 - y) / HALF, lift(at(x, y) + extra)];
    const land = program(VERT, FRAG), line = program(LV, LF);
    const buffer = (data: BufferSource, kind: number = gl.ARRAY_BUFFER) => { const b = gl.createBuffer(); gl.bindBuffer(kind, b); gl.bufferData(kind, data, gl.STATIC_DRAW); return b; };
    const cells = new Uint16Array(G.nx * G.ny * 2), index = new Uint32Array((G.nx - 1) * (G.ny - 1) * 6);
    for (let j = 0, k = 0, q = 0; j < G.ny; j++) for (let i = 0; i < G.nx; i++, k++) {
      cells[2 * k] = i; cells[2 * k + 1] = j;
      if (i < G.nx - 1 && j < G.ny - 1) { index.set([k, k + G.nx, k + 1, k + 1, k + G.nx, k + G.nx + 1], q); q += 6; }
    }
    const vao = gl.createVertexArray(); gl.bindVertexArray(vao);
    buffer(cells);
    const aCell = gl.getAttribLocation(land, "cell"), aH = gl.getAttribLocation(land, "h");
    gl.enableVertexAttribArray(aCell); gl.vertexAttribPointer(aCell, 2, gl.UNSIGNED_SHORT, false, 0, 0);
    buffer(ground.height as Uint16Array<ArrayBuffer>);
    gl.enableVertexAttribArray(aH); gl.vertexAttribPointer(aH, 1, gl.UNSIGNED_SHORT, false, 0, 0);
    buffer(index, gl.ELEMENT_ARRAY_BUFFER);
    const segments: number[] = [];
    BORDER.forEach((p, i) => { const n = BORDER[(i + 1) % BORDER.length]; if (p && n) segments.push(...world(...p, 40), ...world(...n, 40)); });
    const lines = gl.createVertexArray(); gl.bindVertexArray(lines);
    buffer(new Float32Array(segments));
    const aP = gl.getAttribLocation(line, "p");
    gl.enableVertexAttribArray(aP); gl.vertexAttribPointer(aP, 3, gl.FLOAT, false, 0, 0);
    gl.bindVertexArray(null);

    const texture = (unit: number, mip: boolean) => {
      const t = gl.createTexture(); gl.activeTexture(gl.TEXTURE0 + unit); gl.bindTexture(gl.TEXTURE_2D, t);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, mip ? gl.LINEAR_MIPMAP_LINEAR : gl.LINEAR);
      return t;
    };
    texture(0, true);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, ground.relief); gl.generateMipmap(gl.TEXTURE_2D);
    const sharp = gl.getExtension("EXT_texture_filter_anisotropic");
    if (sharp) gl.texParameterf(gl.TEXTURE_2D, sharp.TEXTURE_MAX_ANISOTROPY_EXT, 8);
    texture(1, false);
    upload.current = () => {
      gl.activeTexture(gl.TEXTURE1); gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB8, G.nx, G.ny, 0, gl.RGB, gl.UNSIGNED_BYTE, latest.current.snow);
    };
    upload.current();
    gl.enable(gl.DEPTH_TEST); gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA); gl.clearColor(0.012, 0.043, 0.09, 1);

    let queued = 0;
    const draw = () => {
      queued = 0;
      const w = cv.clientWidth, h = cv.clientHeight, dpr = Math.min(devicePixelRatio || 1, 2);
      if (!w || !h) return;
      if (cv.width !== Math.round(w * dpr) || cv.height !== Math.round(h * dpr)) { cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr); }
      gl.viewport(0, 0, cv.width, cv.height); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      const { m } = view(camera.current, w / h);
      gl.useProgram(land); gl.bindVertexArray(vao);
      gl.uniformMatrix4fv(gl.getUniformLocation(land, "m"), false, m);
      gl.uniform1i(gl.getUniformLocation(land, "relief"), 0); gl.uniform1i(gl.getUniformLocation(land, "snow"), 1);
      gl.uniform1f(gl.getUniformLocation(land, "seen"), seen ? 1 : 0);
      gl.drawElements(gl.TRIANGLES, index.length, gl.UNSIGNED_INT, 0);
      gl.useProgram(line); gl.bindVertexArray(lines);
      gl.uniformMatrix4fv(gl.getUniformLocation(line, "m"), false, m);
      gl.uniform4f(gl.getUniformLocation(line, "c"), 1, 0.48, 0.36, 0.9);
      gl.drawArrays(gl.LINES, 0, segments.length / 3);
      const spots = [...PLACES.map((p) => p.at), latest.current.pick];
      [...names.current!.children].forEach((el, i) => {
        const s = spots[i], node = el as HTMLElement;
        if (!s) { node.style.opacity = "0"; return; }
        const [x, y, z] = world(s[0], s[1]), q = m[3]! * x + m[7]! * y + m[11]! * z + m[15]!;
        const px = (((m[0]! * x + m[4]! * y + m[8]! * z + m[12]!) / q) * 0.5 + 0.5) * w, py = (0.5 - ((m[1]! * x + m[5]! * y + m[9]! * z + m[13]!) / q) * 0.5) * h;
        node.style.opacity = px > 0 && px < w && py > 24 && py < h ? "1" : "0";
        node.style.transform = `translate(${px.toFixed(1)}px,${py.toFixed(1)}px)`;
        node.classList.toggle("left", PLACES[i]?.side === "left" || px + (node.firstElementChild as HTMLElement | null ?? node).offsetWidth > w - 4);
      });
    };
    const paint = () => { if (!queued) queued = requestAnimationFrame(draw); };
    const all = painters.current;
    all.add(paint);
    const every = () => all.forEach((p) => p());

    /** The cell under a point of the screen: walk along the line of sight until it goes under the ground. */
    const under = (px: number, py: number): [number, number] | null => {
      const w = cv.clientWidth, h = cv.clientHeight, v = view(camera.current, w / h);
      const sx = ((px / w) * 2 - 1) * v.t * v.aspect, sy = (1 - (py / h) * 2) * v.t;
      const d = [0, 1, 2].map((k) => -v.back[k]! + v.right[k]! * sx + v.up[k]! * sy);
      if (d[2]! >= 0) return null;
      const from = (lift(3500) - v.eye[2]!) / d[2]!, to = (lift(600) - v.eye[2]!) / d[2]!;
      for (let k = 0; k <= 900; k++) {
        const s = from + ((to - from) * k) / 900, x = (v.eye[0]! + d[0]! * s) * HALF + HALF, y = G.ny / 2 - (v.eye[1]! + d[1]! * s) * HALF;
        if (x < 3 || y < 3 || x > G.nx - 3 || y > G.ny - 3) continue;
        if (v.eye[2]! + d[2]! * s <= lift(at(x, y))) return [x, y];
      }
      return null;
    };

    const fingers = new Map<number, [number, number]>();
    let moved = 0, spread = 0;
    const clamp = () => {
      const c = camera.current;
      c.pitch = Math.max(0.35, Math.min(1.5, c.pitch)); c.zoom = Math.max(1, Math.min(7, c.zoom));
      const room = 1 - 1 / c.zoom;
      c.x = Math.max(-room, Math.min(room, c.x)); c.y = Math.max(-room * 1.3, Math.min(room * 1.3, c.y));
    };
    const down = (e: PointerEvent) => { fingers.set(e.pointerId, [e.clientX, e.clientY]); if (fingers.size === 1) moved = 0; spread = 0; cv.setPointerCapture(e.pointerId); };
    const move = (e: PointerEvent) => {
      const was = fingers.get(e.pointerId);
      if (!was) return;
      const dx = e.clientX - was[0], dy = e.clientY - was[1], c = camera.current;
      fingers.set(e.pointerId, [e.clientX, e.clientY]);
      moved += Math.abs(dx) + Math.abs(dy);
      if (fingers.size === 2) {
        const [a, b] = [...fingers.values()] as [[number, number], [number, number]], now = Math.hypot(a[0] - b[0], a[1] - b[1]);
        if (spread) c.zoom *= now / spread;
        spread = now;
      }
      if (fingers.size === 2 || e.shiftKey || e.buttons === 2) {
        const k = 2.2 / (c.zoom * cv.clientHeight * fingers.size), s = Math.sin(c.yaw), q = Math.cos(c.yaw);
        c.x -= (dx * q - dy * s) * k; c.y -= (dx * s + dy * -q) * k;
      } else { c.yaw -= dx * 0.006; if (e.pointerType === "mouse") c.pitch += dy * 0.004; }
      clamp(); every();
    };
    const up = (e: PointerEvent) => {
      if (!fingers.delete(e.pointerId)) return;
      spread = 0;
      if (e.type === "pointerup" && moved < 6 && !fingers.size) {
        const r = cv.getBoundingClientRect(), hit = under(e.clientX - r.left, e.clientY - r.top);
        if (hit) latest.current.onPick(hit);
      }
    };
    const stop = (e: Event) => e.preventDefault();
    cv.addEventListener("pointerdown", down); cv.addEventListener("pointermove", move); cv.addEventListener("pointerup", up); cv.addEventListener("pointercancel", up); cv.addEventListener("contextmenu", stop);
    const ro = new ResizeObserver(paint); ro.observe(cv);
    return () => {
      ro.disconnect(); all.delete(paint); cancelAnimationFrame(queued); upload.current = null;
      cv.removeEventListener("pointerdown", down); cv.removeEventListener("pointermove", move); cv.removeEventListener("pointerup", up); cv.removeEventListener("pointercancel", up); cv.removeEventListener("contextmenu", stop);
    };
  }, [ground, seen, camera, painters]);

  useEffect(() => { upload.current?.(); painters.current.forEach((p) => p()); }, [snow, pick, painters]);

  return (
    <div className="range">
      <canvas ref={canvas} role="img" aria-label={label} />
      <div ref={names} className="range-names" aria-hidden="true">
        {PLACES.map((p) => <span key={p.name} className={p.side}><b>{p.name}</b></span>)}
        <span className="range-pick" />
      </div>
    </div>
  );
}
