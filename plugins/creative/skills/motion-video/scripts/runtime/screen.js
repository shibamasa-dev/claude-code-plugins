// screen.js — building blocks for screen-recording demos: fast-forward / cut time map, camera (zoom and pan),
// framed recording, redrawn cursor, click ripples, highlights, key overlay and transitions.
// Every function is a pure function of its arguments (time t included). The drawing functions take ctx or g and keep no state.
// Coordinates of the recording are in points of the recorded region (events.json), with (0, 0) at its top-left.
//
// Use it as ctx.S inside render(ctx, t), or import it in video.js to build meta at module scope:
//   import * as S from '/runtime/screen.js';
// The catalog of techniques and how to combine them: references/screen-techniques.md
import { clamp, lerp, progress, ease, spring, fit } from './motion.js';

const EPS = 1e-9;
const snap = (x, fps) => Math.round(x * fps) / fps;

// ── Time map (fast-forward and cuts) ───────────────────────────
// Maps output time (the video) to source time (the recording) and back.
// idle: [{start, end}] stretches played at `speed` (keeping `pad` seconds at 1x at both ends).
// cuts: [{start, end}] stretches removed. ranges: [{start, end, speed}] for anything else (speed: Infinity = cut).
// The output duration is rounded up to whole frames, so duration × fps is an integer.
export function timeMap({ duration, idle = [], cuts = [], ranges = [], speed = 4, pad = 0, fps = 60 }) {
  if (!(duration > 0)) throw new Error('timeMap: duration (seconds of the recording) must be a positive number');
  const rs = [
    ...idle.map((r) => ({ start: r.start + pad, end: r.end - pad, speed })),
    ...cuts.map((r) => ({ start: r.start, end: r.end, speed: Infinity })),
    ...ranges.map((r) => ({ start: r.start, end: r.end, speed: r.speed })),
  ]
    .map((r) => ({ ...r, start: clamp(r.start, 0, duration), end: clamp(r.end, 0, duration) }))
    .filter((r) => r.end - r.start > EPS)
    .sort((a, b) => a.start - b.start);
  for (const r of rs) if (!(r.speed > 0)) throw new Error(`timeMap: speed must be positive (got ${r.speed} for ${r.start}–${r.end}s)`);
  for (let i = 1; i < rs.length; i++) {
    if (rs[i].start < rs[i - 1].end - EPS) throw new Error(`timeMap: ranges overlap (${rs[i - 1].start}–${rs[i - 1].end}s and ${rs[i].start}–${rs[i].end}s)`);
  }
  const pieces = [];
  let s = 0;
  let o = 0;
  const push = (s0, s1, sp) => {
    if (s1 - s0 <= EPS) return;
    const len = sp === Infinity ? 0 : (s1 - s0) / sp;
    pieces.push({ s0, s1, speed: sp, o0: o, o1: o + len });
    o += len;
  };
  for (const r of rs) {
    push(s, r.start, 1);
    push(r.start, r.end, r.speed);
    s = r.end;
  }
  push(s, duration, 1);
  const total = o;
  const out = Math.ceil(total * fps - 1e-6) / fps;
  const played = pieces.filter((p) => p.speed !== Infinity);
  return {
    sourceDuration: duration,
    duration: out,
    fps,
    pieces,
    // Output times where a cut joins two source times (put a transition there)
    cuts: pieces.filter((p) => p.speed === Infinity).map((p) => p.o0),
    toSource(t) {
      if (t <= 0) return played.length ? played[0].s0 : 0;
      for (const p of played) if (t < p.o1 - EPS) return p.s0 + (t - p.o0) * p.speed;
      const last = played[played.length - 1];
      return last ? last.s1 : duration;
    },
    toOutput(src) {
      for (const p of pieces) {
        if (src < p.s1 - EPS) return p.speed === Infinity ? p.o0 : p.o0 + (Math.max(src, p.s0) - p.s0) / p.speed;
      }
      return total;
    },
    speedAt(t) {
      for (const p of played) if (t < p.o1 - EPS) return p.speed;
      return 1;
    },
    // One line for a cut sheet field: the source range and the speed changes inside it
    describe(srcStart, srcEnd) {
      const f = (x) => x.toFixed(1);
      const parts = [`source ${f(srcStart)}–${f(srcEnd)} s`];
      for (const p of pieces) {
        if (p.speed === 1 || p.s1 <= srcStart + EPS || p.s0 >= srcEnd - EPS) continue;
        parts.push(p.speed === Infinity ? `cut ${f(p.s0)}–${f(p.s1)} s` : `×${+p.speed.toFixed(2)} over ${f(p.s0)}–${f(p.s1)} s`);
      }
      return parts.join(', ');
    },
  };
}

// The identity map (no fast-forward), for code that always goes through a map
export const identityMap = (duration, fps = 60) => timeMap({ duration, fps });

const inCut = (tm, src) => tm.pieces.some((p) => p.speed === Infinity && src > p.s0 - EPS && src < p.s1 - EPS);

// events.json with every time moved to output time. Samples inside a cut are dropped. Each item keeps its source time as srcT
export function mapEvents(ev, tm) {
  const one = (x) => ({ ...x, srcT: x.t, t: tm.toOutput(x.t) });
  const keep = (x) => !inCut(tm, x.t);
  return {
    ...ev,
    duration: tm.duration,
    cursor: (ev.cursor || []).filter(keep).map(one),
    clicks: (ev.clicks || []).filter(keep).map(one),
    keys: (ev.keys || []).filter(keep).map(one),
    focus: (ev.focus || []).map(one),
    marks: (ev.marks || []).map(one),
    drags: (ev.drags || []).filter((d) => !inCut(tm, d.t0)).map((d) => ({ ...d, srcT0: d.t0, srcT1: d.t1, t0: tm.toOutput(d.t0), t1: tm.toOutput(d.t1) })),
  };
}

// shots.json shots in output time, snapped to the frame grid, with no gaps: the first starts at 0 and the last ends at tm.duration.
// Shots that a cut or fast-forward squeezes below one frame are dropped. Each keeps srcStart / srcEnd and a `note` for the cut sheet.
export function mapShots(shots, tm) {
  const out = [];
  for (const s of [...shots].sort((a, b) => a.start - b.start)) {
    const start = out.length ? out[out.length - 1].end : 0;
    const end = snap(tm.toOutput(s.end), tm.fps);
    if (end - start < 1 / tm.fps - EPS) continue;
    out.push({ ...s, srcStart: s.start, srcEnd: s.end, start, end, note: tm.describe(s.start, s.end) });
  }
  if (out.length) out[out.length - 1].end = tm.duration;
  return out;
}

// ── Stage: where the recording sits on the canvas at zoom 1 ─────
// w, h: size of the recording in points (events.region.w / h). pad: margin around it in L.u.
// area: the box to fit into (default: the canvas minus pad), e.g. the upper part of a 9:16 frame to leave room for captions.
export function stage(ctx, { w, h, pad = 8, area, maxZoom = 3 }) {
  const padPx = pad * ctx.L.u;
  const a = area || { x: padPx, y: padPx, w: ctx.W - 2 * padPx, h: ctx.H - 2 * padPx };
  const box = fit(w, h, a, 'contain');
  return { sw: w, sh: h, box, area: a, base: box.w / w, W: ctx.W, H: ctx.H, maxZoom, cx: box.x + box.w / 2, cy: box.y + box.h / 2 };
}

// ── Camera ────────────────────────────────────────────────────
// keys: [{ t, view: 'overview' } | { t, rect: {x,y,w,h} } | { t, cx, cy, zoom } | { t, follow: cursorTrack, zoom }]
// Each key starts a move at t towards its target. Moves add up (superposition), so a move that starts before the
// previous one has landed blends in with continuous position. Zoom moves on a log scale.
// Per key (or opts for all): dur (seconds, for eases), ease ('inOut' | 'out' | 'linear' | 'spring'), preset (spring preset),
// fill (share of the frame a rect fills, 0..1).
export function camera(keys, opts = {}) {
  const o = { dur: 0.8, ease: 'inOut', preset: 'default', fill: 0.85, clamp: true, ...opts };
  const ks = [...keys].sort((a, b) => a.t - b.t);
  if (!ks.length) throw new Error('camera: needs at least one key');
  const curve = (k) => {
    const e = k.ease ?? o.ease;
    if (e === 'spring') return (dt) => spring(dt, k.preset ?? o.preset);
    const fn = { inOut: ease.inOutCubic, out: ease.outCubic, linear: ease.linear }[e];
    if (!fn) throw new Error(`camera: unknown ease ${e} (inOut / out / linear / spring)`);
    const d = k.dur ?? o.dur;
    return (dt) => fn(progress(dt, 0, d));
  };
  const curves = ks.map(curve);
  const target = (k, t, st) => {
    if (k.view === 'overview') return { cx: st.sw / 2, cy: st.sh / 2, lz: 0 };
    if (k.rect) return rectTarget(k.rect, st, k.fill ?? o.fill);
    if (k.follow) {
      const p = k.follow.at(t) || { x: st.sw / 2, y: st.sh / 2 };
      return { cx: p.x, cy: p.y, lz: Math.log(clamp(k.zoom ?? 2, 1, st.maxZoom)) };
    }
    if (k.zoom != null) return { cx: k.cx ?? st.sw / 2, cy: k.cy ?? st.sh / 2, lz: Math.log(clamp(k.zoom, 1, st.maxZoom)) };
    throw new Error('camera: a key needs view, rect, follow or zoom');
  };
  return {
    keys: ks,
    // { cx, cy, zoom } at t for the stage
    at(t, st) {
      let v = target(ks[0], t, st);
      v = { ...v };
      for (let i = 1; i < ks.length; i++) {
        const w = curves[i](t - ks[i].t);
        if (w === 0) continue;
        const a = target(ks[i - 1], t, st);
        const b = target(ks[i], t, st);
        v.cx += (b.cx - a.cx) * w;
        v.cy += (b.cy - a.cy) * w;
        v.lz += (b.lz - a.lz) * w;
      }
      const zoom = o.clamp ? clamp(Math.exp(v.lz), 1, st.maxZoom) : Math.exp(v.lz); // overlapping moves can add up past the limits
      return o.clamp ? clampView({ cx: v.cx, cy: v.cy, zoom }, st) : { cx: v.cx, cy: v.cy, zoom };
    },
  };
}

function rectTarget(r, st, fill) {
  const z = fill * Math.min(st.W / (r.w * st.base), st.H / (r.h * st.base));
  return { cx: r.x + r.w / 2, cy: r.y + r.h / 2, lz: Math.log(clamp(z, 1, st.maxZoom)) };
}

// Keep the window edge from coming inside the stage area when zoomed in; centred in the area while the window is smaller than it
export function clampView(v, st) {
  const k = st.base * v.zoom;
  const one = (c, C, size, from, len) => {
    const lo = (C - from) / k;
    const hi = size - (from + len - C) / k;
    return lo <= hi ? clamp(c, lo, hi) : (lo + hi) / 2;
  };
  const a = st.area;
  return { cx: one(v.cx, st.cx, st.sw, a.x, a.w), cy: one(v.cy, st.cy, st.sh, a.y, a.h), zoom: v.zoom };
}

// Camera keys from shots (in output time; see mapShots). focus → move to its rect, overview → pull back to the whole window.
// lead: seconds the move starts before the shot. via: 'overview' pulls back between two focus shots (scale-out → in).
export function keysFromShots(shots, { dur = 0.8, lead = 0, via = null, ease: e, fill } = {}) {
  const keys = [];
  let prev = null;
  for (const [i, s] of shots.entries()) {
    const t = Math.max(0, s.start - lead);
    const extra = { ...(e ? { ease: e } : {}), ...(fill ? { fill } : {}) };
    if (s.kind === 'focus' && s.rect) {
      if (via === 'overview' && prev?.kind === 'focus') {
        // Both halves start before the next shot's key, or the later key would win over it
        const half = Math.min(dur, i + 1 < shots.length ? Math.max(0, shots[i + 1].start - lead) - t : dur) / 2;
        keys.push({ t, view: 'overview', dur: half, ...extra });
        keys.push({ t: t + half, rect: s.rect, dur: half, ...extra });
      } else keys.push({ t, rect: s.rect, dur, ...extra });
    } else keys.push({ t, view: 'overview', dur, ...extra });
    prev = s;
  }
  if (keys.length && keys[0].t > 0) keys.unshift({ t: 0, view: 'overview' });
  if (keys.length) keys[0] = { ...keys[0], t: 0 };
  return keys;
}

// ── Background and framed window ──────────────────────────────
// spec: '#hex' | { colors: ['#a', '#b', …], angle: degrees } | { image, fit: 'cover', blur: px, dim: 0..1 }
export function background(ctx, spec) {
  const { g, W, H } = ctx;
  g.save();
  if (typeof spec === 'string') {
    g.fillStyle = spec;
    g.fillRect(0, 0, W, H);
  } else if (spec?.colors) {
    const a = ((spec.angle ?? 135) * Math.PI) / 180;
    const r = (Math.abs(W * Math.cos(a)) + Math.abs(H * Math.sin(a))) / 2;
    const gr = g.createLinearGradient(W / 2 - Math.cos(a) * r, H / 2 - Math.sin(a) * r, W / 2 + Math.cos(a) * r, H / 2 + Math.sin(a) * r);
    spec.colors.forEach((c, i) => gr.addColorStop(spec.colors.length === 1 ? 0 : i / (spec.colors.length - 1), c));
    g.fillStyle = gr;
    g.fillRect(0, 0, W, H);
  } else if (spec?.image) {
    if (spec.blur) g.filter = `blur(${spec.blur}px)`;
    const im = spec.image;
    const r = fit(im.naturalWidth || im.width, im.naturalHeight || im.height, { x: 0, y: 0, w: W, h: H }, spec.fit || 'cover');
    const grow = spec.blur ? spec.blur * 2 : 0; // hide the soft edge a blur leaves
    g.drawImage(im, r.x - grow, r.y - grow, r.w + 2 * grow, r.h + 2 * grow);
    g.filter = 'none';
    if (spec.dim) {
      g.fillStyle = `rgba(0,0,0,${clamp(spec.dim)})`;
      g.fillRect(0, 0, W, H);
    }
  } else throw new Error('background: pass a color, { colors, angle } or { image }');
  g.restore();
}

// Transform for a view: canvas = origin + point × k
export function viewTransform(st, v) {
  const k = st.base * v.zoom;
  return { k, ox: st.cx - v.cx * k, oy: st.cy - v.cy * k, toCanvas: (x, y) => ({ x: st.cx + (x - v.cx) * k, y: st.cy + (y - v.cy) * k }) };
}

// The recording in a window: shadow, rounded corners, optional border. draw(g, k) runs in recording points
// (draw the clip with g.drawImage(img, 0, 0, st.sw, st.sh), then cursor and highlights); k = canvas px per point.
// radius, shadow.blur, shadow.y and border.width are in L.u at zoom 1 and grow with the zoom like the window does.
export function windowFrame(ctx, st, v, draw, { radius = 1.6, shadow = { blur: 5, y: 1.5, color: 'rgba(0,0,0,0.45)' }, border = null } = {}) {
  const { g } = ctx;
  const tr = viewTransform(st, v);
  const u = ctx.L.u / st.base; // one L.u at zoom 1, in points
  const r = radius * u;
  g.save();
  g.translate(tr.ox, tr.oy);
  g.scale(tr.k, tr.k);
  if (shadow) {
    g.save();
    g.shadowColor = shadow.color ?? 'rgba(0,0,0,0.45)';
    g.shadowBlur = (shadow.blur ?? 5) * ctx.L.u * v.zoom;
    g.shadowOffsetY = (shadow.y ?? 1.5) * ctx.L.u * v.zoom;
    g.fillStyle = '#000';
    roundRectPath(g, 0, 0, st.sw, st.sh, r);
    g.fill();
    g.restore();
  }
  g.save();
  roundRectPath(g, 0, 0, st.sw, st.sh, r);
  g.clip();
  g.imageSmoothingEnabled = true;
  g.imageSmoothingQuality = 'high';
  draw(g, tr.k);
  g.restore();
  if (border) {
    g.strokeStyle = border.color ?? 'rgba(255,255,255,0.25)';
    g.lineWidth = (border.width ?? 0.15) * u;
    roundRectPath(g, 0, 0, st.sw, st.sh, r);
    g.stroke();
  }
  g.restore();
  return tr;
}

// append = true adds the shape to the current path (spotlight needs the outer rect and the hole in one path)
function roundRectPath(g, x, y, w, h, r, { append = false } = {}) {
  const rr = Math.max(0, Math.min(r, w / 2, h / 2));
  if (!append) g.beginPath();
  g.moveTo(x + rr, y);
  g.arcTo(x + w, y, x + w, y + h, rr);
  g.arcTo(x + w, y + h, x, y + h, rr);
  g.arcTo(x, y + h, x, y, rr);
  g.arcTo(x, y, x + w, y, rr);
  g.closePath();
}

// ── Cursor ────────────────────────────────────────────────────
// A smooth path through events.cursor: Catmull-Rom between samples, then a Gaussian average over ±2·smooth seconds
// (smooth = 0 follows the samples exactly). Use a larger smooth (0.3–0.5) for a track the camera follows.
export function cursorTrack(samples, { smooth = 0.06 } = {}) {
  const pts = [...samples].sort((a, b) => a.t - b.t);
  const raw = (t) => {
    const n = pts.length;
    if (!n) return null;
    if (t <= pts[0].t) return { x: pts[0].x, y: pts[0].y };
    if (t >= pts[n - 1].t) return { x: pts[n - 1].x, y: pts[n - 1].y };
    let lo = 0;
    let hi = n - 1;
    while (hi - lo > 1) {
      const m = (lo + hi) >> 1;
      if (pts[m].t <= t) lo = m;
      else hi = m;
    }
    const p0 = pts[Math.max(0, lo - 1)];
    const p1 = pts[lo];
    const p2 = pts[hi];
    const p3 = pts[Math.min(n - 1, hi + 1)];
    const u = p2.t - p1.t > EPS ? (t - p1.t) / (p2.t - p1.t) : 1;
    const cr = (a, b, c, d) => 0.5 * (2 * b + (-a + c) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (-a + 3 * b - 3 * c + d) * u * u * u);
    return { x: cr(p0.x, p1.x, p2.x, p3.x), y: cr(p0.y, p1.y, p2.y, p3.y) };
  };
  return {
    at(t) {
      if (!pts.length) return null;
      if (!(smooth > 0)) return raw(t);
      let sx = 0;
      let sy = 0;
      let sw = 0;
      for (let i = -8; i <= 8; i++) {
        const dt = (i / 4) * smooth;
        const w = Math.exp(-0.5 * (dt / smooth) ** 2);
        const p = raw(t + dt);
        sx += p.x * w;
        sy += p.y * w;
        sw += w;
      }
      return { x: sx / sw, y: sy / sw };
    },
  };
}

// 1 → 1 - amount → 1 around each mouse-down (a press squeeze for the cursor)
export function pressScale(clicks, t, { dur = 0.22, amount = 0.18 } = {}) {
  let s = 1;
  for (const c of clicks || []) {
    if (c.phase === 'up') continue;
    const p = progress(t, c.t - dur / 2, c.t + dur / 2);
    if (p > 0 && p < 1) s = Math.min(s, 1 - amount * Math.sin(Math.PI * p));
  }
  return s;
}

// An arrow pointer with its tip at p (points). size: height in points (it grows with the zoom, like the window)
export function drawCursor(g, p, { size = 30, scale = 1, fill = '#111', stroke = '#fff', alpha = 1 } = {}) {
  if (!p) return;
  const s = (size * scale) / 24;
  g.save();
  g.globalAlpha *= alpha;
  g.translate(p.x, p.y);
  g.scale(s, s);
  g.beginPath();
  g.moveTo(0, 0);
  g.lineTo(0, 19);
  g.lineTo(4.6, 14.6);
  g.lineTo(8.2, 22.4);
  g.lineTo(11.4, 21);
  g.lineTo(7.9, 13.4);
  g.lineTo(14, 13.4);
  g.closePath();
  g.shadowColor = 'rgba(0,0,0,0.35)';
  g.shadowBlur = 3 * s;
  g.shadowOffsetY = 1 * s;
  g.lineJoin = 'round';
  g.lineWidth = 2.2;
  g.strokeStyle = stroke;
  g.stroke();
  g.shadowColor = 'rgba(0,0,0,0)';
  g.fillStyle = fill;
  g.fill();
  g.restore();
}

// An expanding ring at each mouse-down for dur seconds after it (points)
export function clickRipples(g, clicks, t, { dur = 0.5, radius = 36, width = 3, color = 'rgba(255,255,255,0.9)' } = {}) {
  for (const c of clicks || []) {
    if (c.phase === 'up') continue;
    const p = progress(t, c.t, c.t + dur);
    if (p <= 0 || p >= 1) continue;
    g.save();
    g.globalAlpha *= 1 - p;
    g.strokeStyle = color;
    g.lineWidth = width;
    g.beginPath();
    g.arc(c.x, c.y, radius * ease.outCubic(p), 0, Math.PI * 2);
    g.stroke();
    g.restore();
  }
}

// ── Highlights (inside windowFrame(), in points) ───────────────────
// 0 → 1 → 0 over [start, end] with fade seconds at both ends. Use it as the alpha of a highlight or overlay
export function envelope(t, start, end, fade = 0.25) {
  return Math.min(progress(t, start, start + fade), 1 - progress(t, end - fade, end));
}

// Darken everything outside rect
export function spotlight(g, rect, { dim = 0.55, radius = 10, pad = 8, alpha = 1 } = {}) {
  if (alpha <= 0) return;
  g.save();
  g.fillStyle = `rgba(0,0,0,${clamp(dim * alpha)})`;
  g.beginPath();
  g.rect(-1e5, -1e5, 2e5, 2e5);
  roundRectPath(g, rect.x - pad, rect.y - pad, rect.w + 2 * pad, rect.h + 2 * pad, radius, { append: true });
  g.fill('evenodd');
  g.restore();
}

// A rounded frame around rect
export function outline(g, rect, { color = '#ffcc33', width = 4, radius = 10, pad = 8, alpha = 1 } = {}) {
  if (alpha <= 0) return;
  g.save();
  g.globalAlpha *= clamp(alpha);
  g.strokeStyle = color;
  g.lineWidth = width;
  roundRectPath(g, rect.x - pad, rect.y - pad, rect.w + 2 * pad, rect.h + 2 * pad, radius);
  g.stroke();
  g.restore();
}

// ── Key overlay (canvas coordinates, not zoomed) ──────────────
// Shows events.keys combos as a pill near the bottom for `hold` seconds each
export function keyOverlay(ctx, keys, t, { hold = 1.1, fade = 0.15, y = 0.86, size = 4.2, font, bg = 'rgba(20,20,24,0.82)', color = '#fff' } = {}) {
  let k = null;
  for (const x of keys || []) if (x.t <= t && t < x.t + hold) k = x;
  if (!k) return;
  const { g, W, H, L } = ctx;
  const a = envelope(t, k.t, k.t + hold, fade);
  const px = size * L.u;
  g.save();
  g.globalAlpha *= a;
  g.font = font || `600 ${px}px system-ui, sans-serif`;
  const tw = g.measureText(k.combo).width;
  const pw = tw + px * 1.4;
  const ph = px * 1.8;
  const cy = H * y + (1 - spring(t - k.t, 'snappy')) * px * 0.6;
  g.fillStyle = bg;
  roundRectPath(g, W / 2 - pw / 2, cy - ph / 2, pw, ph, ph / 2);
  g.fill();
  g.fillStyle = color;
  g.textAlign = 'center';
  g.textBaseline = 'middle';
  g.fillText(k.combo, W / 2, cy + px * 0.04);
  g.restore();
}

// ── Transitions ───────────────────────────────────────────────
// Around output time `at`, blend side A (before) into side B (after) over dur seconds.
// drawA(c, tA) / drawB(c, tB) draw a whole frame with c.g (c is ctx with g swapped for an offscreen canvas).
// tA stays just before `at` and tB at or after it, so at a cut each side keeps its own source time (tm.toSource(tA / tB)).
// kind: 'crossfade' | 'slide' (opts.dir 1 = new frame from the right, -1 from the left) | 'pullback' (scale out, swap, scale in;
// opts.scale is the smallest scale, opts.bg the colour behind).
export function transitionAt(ctx, t, at, dur, kind, drawA, drawB, opts = {}) {
  const a = at - dur / 2;
  const b = at + dur / 2;
  if (t < a) return drawA(ctx, Math.min(t, at - 1e-6));
  if (t >= b) return drawB(ctx, Math.max(t, at));
  const p = progress(t, a, b);
  const { g, W, H } = ctx;
  const A = offscreen(ctx, 2 * depth);
  const B = offscreen(ctx, 2 * depth + 1);
  depth++;
  // Each side gets the clean state the harness gives the main canvas, and nothing it leaves set leaks out
  A.c.g.save();
  drawA(A.c, Math.min(t, at - 1e-6));
  A.c.g.restore();
  B.c.g.save();
  drawB(B.c, Math.max(t, at));
  B.c.g.restore();
  depth--;
  g.save();
  if (kind === 'crossfade') {
    g.drawImage(A.canvas, 0, 0);
    g.globalAlpha = ease.inOutCubic(p);
    g.drawImage(B.canvas, 0, 0);
  } else if (kind === 'slide') {
    const dir = opts.dir ?? 1;
    const q = ease.inOutCubic(p);
    g.drawImage(A.canvas, -q * W * dir, 0);
    g.drawImage(B.canvas, (1 - q) * W * dir, 0);
  } else if (kind === 'pullback') {
    const s = opts.scale ?? 0.82;
    g.fillStyle = opts.bg ?? '#000';
    g.fillRect(0, 0, W, H);
    const card = (cv, sc, al) => {
      g.save();
      g.globalAlpha = al;
      g.translate(W / 2, H / 2);
      g.scale(sc, sc);
      g.drawImage(cv, -W / 2, -H / 2);
      g.restore();
    };
    const out = ease.inOutCubic(progress(p, 0, 0.5));
    const inn = ease.inOutCubic(progress(p, 0.5, 1));
    const mix = progress(p, 0.4, 0.6);
    const scale = p < 0.5 ? lerp(1, s, out) : lerp(s, 1, inn);
    if (mix < 1) card(A.canvas, scale, 1);
    if (mix > 0) card(B.canvas, scale, mix);
  } else throw new Error(`transitionAt: unknown kind ${kind} (crossfade / slide / pullback)`);
  g.restore();
}

// Offscreen canvases for transitions, one per slot and size. Cleared and reset before each use, so nothing carries over between frames
const buffers = new Map();
let depth = 0; // a side may run a transition of its own
function offscreen(ctx, slot) {
  const key = `${slot}:${ctx.W}x${ctx.H}`;
  let canvas = buffers.get(key);
  if (!canvas) {
    canvas = new OffscreenCanvas(ctx.W, ctx.H);
    buffers.set(key, canvas);
  }
  const g = canvas.getContext('2d');
  g.setTransform(1, 0, 0, 1, 0, 0);
  g.globalAlpha = 1;
  g.globalCompositeOperation = 'source-over';
  g.filter = 'none';
  g.shadowBlur = 0;
  g.shadowOffsetX = 0;
  g.shadowOffsetY = 0;
  g.shadowColor = 'rgba(0,0,0,0)';
  g.clearRect(0, 0, ctx.W, ctx.H);
  const c = { ...ctx, g, text: (s, x, y, o) => ctx.D.text(g, s, x, y, o), image: (im, box, o) => ctx.D.image(g, im, box, o) };
  return { canvas, c };
}
