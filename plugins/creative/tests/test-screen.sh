#!/bin/bash
# motion-video's screen-recording helpers (scripts/runtime/screen.js): time map, shots, events, camera, cursor.
# Pure maths only, run in node without Chrome. Expected values are worked out by hand from the helpers' contract
# (for example: 3 s of idle at ×4 plays in 0.75 s), not copied from the implementation's output.
set -u
. "$(dirname "$0")/lib.sh"
RT="$TESTS/../skills/motion-video/scripts/runtime"

command -v node >/dev/null || { row 'node is installed' no yes; exit 0; }
# A copy with package.json type=module, so any node 18+ loads the .js files as ES modules
dir=$(mktemp -d "${TMPDIR:-/tmp}/creative-screen.XXXXXX")
trap 'rm -rf "$dir"' EXIT
cp "$RT/motion.js" "$RT/draw.js" "$RT/screen.js" "$dir/"
echo '{"type":"module"}' >"$dir/package.json"
cat >"$dir/t.js" <<'JS'
import * as S from './screen.js';
const row = (name, got, want) => console.log(`  ${name} -> ${got} (expect ${want})`);
const n = (x) => (Math.round(x * 1e4) / 1e4).toString();
const throws = (f) => { try { f(); return 'no'; } catch { return 'yes'; } };

// Time map
const tm = S.timeMap({ duration: 12, idle: [{ start: 4.5, end: 7.5 }], speed: 4, fps: 60 });
row('3 s of idle at ×4 shortens 12 s to 9.75 s', n(tm.duration), '9.75');
row('output 5.0 s is source 6.5 s (0.5 s into the ×4 stretch)', n(tm.toSource(5)), '6.5');
row('output 6.0 s is source 8.25 s (back at 1x after 5.25 s)', n(tm.toSource(6)), '8.25');
row('source 10 s is output 7.75 s', n(tm.toOutput(10)), '7.75');
row('toSource(toOutput(x)) gives x back at 1x', n(tm.toSource(tm.toOutput(9.3))), '9.3');
const tc = S.timeMap({ duration: 12, idle: [{ start: 4.5, end: 7.5 }], cuts: [{ start: 7.5, end: 8 }], speed: 4, fps: 60 });
row('a 0.5 s cut shortens 9.75 s to 9.25 s', n(tc.duration), '9.25');
row('the cut sits at output 5.25 s', tc.cuts.join(','), '5.25');
row('at the cut, output time shows the source after it (8.0 s)', n(tc.toSource(5.25)), '8');
row('pad keeps 0.5 s at 1x at both ends of the idle (12 - 2 + 0.5)', n(S.timeMap({ duration: 12, idle: [{ start: 4.5, end: 7.5 }], pad: 0.5, speed: 4 }).duration), '10.5');
const odd = S.timeMap({ duration: 10, idle: [{ start: 1, end: 2 }], speed: 7, fps: 60 });
row('the duration is rounded up to whole frames (9.142857 s -> 549 frames)', n(odd.duration * 60), '549');
row('overlapping idle and cut ranges are refused', throws(() => S.timeMap({ duration: 10, idle: [{ start: 1, end: 3 }], cuts: [{ start: 2, end: 4 }] })), 'yes');
row('a zero speed is refused', throws(() => S.timeMap({ duration: 10, ranges: [{ start: 1, end: 2, speed: 0 }] })), 'yes');
row('the identity map changes nothing', n(S.identityMap(8).toSource(3.3)), '3.3');

// Shots and events in output time
const shots = [
  { start: 0, end: 2, kind: 'overview' }, { start: 2, end: 4.5, kind: 'focus', rect: { x: 0, y: 0, w: 10, h: 10 } },
  { start: 4.5, end: 7.5, kind: 'overview' }, { start: 7.5, end: 12, kind: 'focus', rect: { x: 0, y: 0, w: 10, h: 10 } },
];
const ms = S.mapShots(shots, tm);
row('mapped shots tile 0..9.75 with the idle shot squeezed to 4.5–5.25', ms.map((s) => `${n(s.start)}-${n(s.end)}`).join(','), '0-2,2-4.5,4.5-5.25,5.25-9.75');
row('the squeezed shot keeps its source range', `${ms[2].srcStart}-${ms[2].srcEnd}`, '4.5-7.5');
row('its note names the fast-forward', /×4 over 4\.5–7\.5 s/.test(ms[2].note) ? 'yes' : 'no', 'yes');
const cut = S.timeMap({ duration: 10, cuts: [{ start: 5, end: 6 }] });
const ms2 = S.mapShots([{ start: 0, end: 5, kind: 'overview' }, { start: 5, end: 6, kind: 'focus' }, { start: 6, end: 10, kind: 'overview' }], cut);
row('a shot that falls inside a cut is dropped and the rest close up', ms2.map((s) => `${n(s.start)}-${n(s.end)}`).join(','), '0-5,5-9');
const me = S.mapEvents({ duration: 10, cursor: [], clicks: [{ t: 5.5, x: 1, y: 1 }, { t: 7, x: 2, y: 2 }], keys: [{ t: 8, combo: 'K' }] }, cut);
row('clicks inside a cut are dropped', me.clicks.length, '1');
row('a click at source 7 s lands at output 6 s and keeps srcT', `${n(me.clicks[0].t)}/${me.clicks[0].srcT}`, '6/7');
row('mapped events carry the output duration', n(me.duration), '9');

// Camera: a 1280x720 recording on a 1920x1080 canvas with no padding (1.5 px per point)
const ctx = { W: 1920, H: 1080, L: { u: 10.8 } };
const st = S.stage(ctx, { w: 1280, h: 720, pad: 0 });
row('the stage scale is 1.5 px per point', n(st.base), '1.5');
const v = (c) => `${n(c.cx)},${n(c.cy)},${n(c.zoom)}`;
const quarter = { x: 0, y: 0, w: 640, h: 360 };
const cam = S.camera([{ t: 0, view: 'overview' }, { t: 1, rect: quarter, dur: 1, ease: 'linear', fill: 1 }]);
row('overview: centre of the recording at zoom 1', v(cam.at(0.5, st)), '640,360,1');
row('a quarter rect with fill 1 lands at zoom 2 on its centre', v(cam.at(2, st)), '320,180,2');
row('halfway: centre halfway, zoom halfway on a log scale (√2)', v(cam.at(1.5, st)), '480,270,1.4142');
const back = S.camera([{ t: 0, view: 'overview' }, { t: 1, rect: quarter, dur: 1, ease: 'linear', fill: 1 }, { t: 1.5, view: 'overview', dur: 1, ease: 'linear' }]);
row('a move interrupted half way still ends on the last key', v(back.at(2.5, st)), '640,360,1');
row('the centre is clamped so a zoomed window still covers the canvas', v(S.camera([{ t: 0, cx: 0, cy: 0, zoom: 2 }]).at(0, st)), '320,180,2');
row('zoom stops at the stage maxZoom (3)', n(S.camera([{ t: 0, rect: { x: 600, y: 300, w: 10, h: 10 } }]).at(0, st).zoom), '3');
row('a spring move settles on its target', v(S.camera([{ t: 0, view: 'overview' }, { t: 1, rect: quarter, ease: 'spring', fill: 1 }]).at(9, st)), '320,180,2');
// A 9:16 frame that keeps the bottom 30% for captions: the window belongs to the upper area, not to the canvas
const top = S.stage({ W: 1080, H: 1920, L: { u: 10.8 } }, { w: 1280, h: 720, area: { x: 0, y: 0, w: 1080, h: 1344 } });
const drawn = (key, x, y) => { const p = S.viewTransform(top, S.camera([key]).at(0, top)).toCanvas(x, y); return `${n(p.x)},${n(p.y)}`; };
row('overview keeps the recording centred in an off-centre area', drawn({ t: 0, view: 'overview' }, 640, 360), '540,672');
row('zoomed to the far corner, the window edge stops at the area edge', drawn({ t: 0, cx: 1280, cy: 720, zoom: 3 }, 1280, 720), '1080,1344');
const path = S.cursorTrack([{ t: 0, x: 100, y: 100 }, { t: 10, x: 1100, y: 600 }], { smooth: 0 });
row('a follow key centres on the track (zoom 2; inside the clamp at 5 s)', v(S.camera([{ t: 0, follow: path, zoom: 2 }]).at(5, st)), '600,350,2');
row('follow is clamped at the window edge like any zoom (0 s -> 320,180)', v(S.camera([{ t: 0, follow: path, zoom: 2 }]).at(0, st)), '320,180,2');
row('an unknown ease is refused', throws(() => S.camera([{ t: 0, view: 'overview' }], { ease: 'bounce' })), 'yes');
const ks = S.keysFromShots([
  { start: 0, end: 2, kind: 'overview' }, { start: 2, end: 4, kind: 'focus', rect: quarter }, { start: 4, end: 6, kind: 'focus', rect: quarter },
], { dur: 0.8, lead: 0.2, via: 'overview' });
row('keys from shots: overview, focus, then pull back and in between two focus shots', ks.map((k) => `${n(k.t)}${k.view ? 'o' : 'r'}`).join(','), '0o,1.8r,3.8o,4.2r');

// Edges found in review
const edge = S.mapEvents({ duration: 10, cursor: [], clicks: [{ t: 5, x: 1, y: 1 }, { t: 6, x: 2, y: 2 }], keys: [] }, cut);
row('a cut removes the event at its start and keeps the one at its end', edge.clicks.map((c) => c.srcT).join(','), '6');
const short = S.keysFromShots([
  { start: 0, end: 2, kind: 'overview' }, { start: 2, end: 4, kind: 'focus', rect: quarter },
  { start: 4, end: 4.2, kind: 'focus', rect: quarter }, { start: 4.2, end: 8, kind: 'overview' },
], { dur: 0.8, via: 'overview' });
row('a focus shot shorter than the pull-back still ends on the overview that follows', v(S.camera(short).at(7, st)), '640,360,1');
const fastIn = [{ t: 0, cx: 640, cy: 360, zoom: 3 }, { t: 1, view: 'overview', dur: 1, ease: 'linear' }, { t: 1.1, cx: 640, cy: 360, zoom: 3, dur: 0.1, ease: 'linear' }];
row('overlapping moves stay at or below maxZoom', n(S.camera(fastIn).at(1.2, st).zoom), '3');
const fastOut = [{ t: 0, view: 'overview' }, { t: 1, cx: 640, cy: 360, zoom: 3, dur: 1, ease: 'linear' }, { t: 1.1, view: 'overview', dur: 0.1, ease: 'linear' }];
row('overlapping moves stay at or above zoom 1', n(S.camera(fastOut).at(1.2, st).zoom), '1');
globalThis.OffscreenCanvas = class { constructor() { const g = new Proxy({}, { get: (o, k) => o[k] ?? (() => {}), set: (o, k, x) => { o[k] = x; return true; } }); this.getContext = () => g; } };
let outerSide;
let innerSide;
S.transitionAt({ W: 4, H: 4, g: new OffscreenCanvas().getContext() }, 1, 1, 0.5, 'crossfade', (c) => {
  outerSide = c.g;
  S.transitionAt(c, 1, 1, 0.5, 'crossfade', (d) => { innerSide = d.g; }, () => {});
}, () => {});
row('a transition inside a transition draws on its own canvases', innerSide === outerSide ? 'shared' : 'separate', 'separate');

// Cursor and timing helpers
const tr = S.cursorTrack([{ t: 0, x: 0, y: 0 }, { t: 1, x: 100, y: 0 }, { t: 2, x: 200, y: 0 }, { t: 3, x: 300, y: 0 }], { smooth: 0 });
row('the spline through evenly spaced points on a line stays on it (1.5 s -> x 150)', n(tr.at(1.5).x), '150');
row('before the first sample the cursor waits there', n(tr.at(-1).x), '0');
row('after the last sample it stays there', n(tr.at(9).x), '300');
row('smoothing keeps a constant-speed path where it is', n(S.cursorTrack([{ t: 0, x: 0, y: 0 }, { t: 1, x: 100, y: 0 }, { t: 2, x: 200, y: 0 }, { t: 3, x: 300, y: 0 }], { smooth: 0.1 }).at(1.5).x), '150');
const clicks = [{ t: 1, x: 0, y: 0, phase: 'down' }, { t: 3, x: 0, y: 0, phase: 'up' }];
row('the press squeeze is deepest at the mouse-down (1 - 0.18)', n(S.pressScale(clicks, 1)), '0.82');
row('no squeeze away from a click, nor at a mouse-up', `${n(S.pressScale(clicks, 2))}/${n(S.pressScale(clicks, 3))}`, '1/1');
row('envelope: half way through the fade-in, full in the middle, zero outside', `${n(S.envelope(1.25, 1, 3, 0.5))}/${n(S.envelope(2, 1, 3, 0.5))}/${n(S.envelope(0.5, 1, 3, 0.5))}`, '0.5/1/0');
JS
node "$dir/t.js" || row 'the node test script ran' no yes
