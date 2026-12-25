# Screen-recording demos (techniques catalog)

Turns a screen recording into a demo video (product introduction, how-to, social post) with zoom and pan, a framed window, a redrawn cursor, transitions and highlights. The helpers live in `scripts/runtime/screen.js`: `ctx.S` inside `render(ctx, t)`, or `import * as S from '/runtime/screen.js'` in `video.js` (needed at module scope, because `meta.duration` and `meta.scenes` come from the time map).

Pick techniques per scene from the catalog below. Nothing here is fixed: a preset is a starting point, and the cut sheet (SKILL.md steps 3 and 4) is where the human corrects the choice per cut.

Contents: 1. Input / 2. Skeleton / 3. Catalog / 4. Presets / 5. Cut sheet / 6. Limits / 7. Adding a technique

## 1. Input

Put the recording and its event log in the project:

```
<project>/screen/recording.mp4   (or .mov; usually with the system cursor in it)
<project>/screen/events.json
<project>/screen/shots.json      (optional: a draft of where to look)
```

They are inside the project, so they are part of the approval hash. `final` also copies them into `out/deliver/source/` as they are, with the typed key combos and app names, cut parts included: share the mp4 alone when the recipient must not see them. Register the recording in `meta.clips` and import the JSON with `import events from './screen/events.json' with { type: 'json' }`.

`events.json` (what happened, from the recorder):

```json
{"version": 1, "region": {"x": 0, "y": 0, "w": 1440, "h": 900}, "pixels_per_point": 2.0, "started_at": "ISO 8601", "duration": 42.0,
 "cursor": [{"t": 0.016, "x": 120.5, "y": 300.0}],
 "clicks": [{"t": 3.2, "x": 410, "y": 220, "button": "left", "phase": "down"}],
 "drags": [{"t0": 3.2, "t1": 4.0, "x0": 410, "y0": 220, "x1": 600, "y1": 260}],
 "keys": [{"t": 2.0, "combo": "⌘K"}],
 "focus": [{"t": 1.0, "app": "Example App", "bundle_id": "com.example.app", "window": {"x": 0, "y": 0, "w": 1440, "h": 900}}],
 "marks": [{"t": 20.0, "label": "result_shown"}]}
```

- Coordinates are points relative to the recorded region (top-left = 0, 0). Pixels in the file = points × `pixels_per_point`, but you never need that: draw the frame with `g.drawImage(img, 0, 0, st.sw, st.sh)` inside `windowFrame` and everything (cursor, rects) is in points. This also holds when `meta.clips.*.maxWidth` shrinks the frames.
- `t` is seconds from the start of the recording (source time). `region.x/y` is where the region was on the desktop; ignore it.

`shots.json` (where to look; techniques are not decided there):

```json
{"version": 1, "duration": 42.0,
 "shots": [{"start": 0, "end": 3.1, "kind": "overview"},
           {"start": 3.1, "end": 7.5, "kind": "focus", "rect": {"x": 380, "y": 180, "w": 420, "h": 260}, "reason": "drag 3.2-4.0s"}],
 "idle": [{"start": 12.0, "end": 30.0}]}
```

Without `shots.json`, write the shots by hand in the same form (from `clicks`, `drags`, `focus` and `marks`).

## 2. Skeleton

```js
import * as S from '/runtime/screen.js';
import events from './screen/events.json' with { type: 'json' };
import shots from './screen/shots.json' with { type: 'json' };

const FPS = 60;
const tm = S.timeMap({ duration: events.duration, idle: shots.idle, speed: 4, fps: FPS }); // output time ↔ source time
const ev = S.mapEvents(events, tm);              // every event time in output time
const sh = S.mapShots(shots.shots, tm);          // shots in output time, on the frame grid, no gaps
const cam = S.camera(S.keysFromShots(sh, { dur: 0.8, lead: 0.15 }));
const cur = S.cursorTrack(ev.cursor, { smooth: 0.06 }); // only for a recording without the cursor (3.5)
const REDRAW_CURSOR = false;                               // off by default: the recording already shows the real cursor
const SHOW_KEYS = false;                                   // off by default (3.10)
const CUT = [/* per shot: message, screen, motion, sound, transition (the scene contract) */];

export const meta = {
  duration: tm.duration, fps: FPS, aspects: ['16:9', '9:16'],
  clips: { rec: { src: 'screen/recording.mp4', fps: 30, maxWidth: 1920 } },
  scenes: sh.map((s) => {                        // number by the source shot: a dropped shot must not renumber the rest (FB is tied to ids)
    const n = shots.shots.findIndex((x) => x.start === s.srcStart);
    return { id: `s${n + 1}`, start: s.start, end: s.end, ...CUT[n], screen: `${CUT[n].screen} (${s.note})` };
  }),
};

function frame(c, t) {                           // one whole frame; c is ctx (or an offscreen copy during a transition)
  const st = S.stage(c, { w: ev.region.w, h: ev.region.h });
  S.background(c, { colors: [c.brand.colors.primary, c.brand.colors.accent] });
  S.windowFrame(c, st, cam.at(t, st), (g) => {
    g.drawImage(c.clip('rec', tm.toSource(t)), 0, 0, st.sw, st.sh);
    S.clickRipples(g, ev.clicks, t);
    if (REDRAW_CURSOR) S.drawCursor(g, cur.at(t), { scale: S.pressScale(ev.clicks, t) });
  });
}

export function render(ctx, t) {
  frame(ctx, t);
  if (SHOW_KEYS) S.keyOverlay(ctx, ev.keys, t);  // overlays last, on top of any transition
}
```

All times inside `render` are output time; the only conversion to source time is `tm.toSource(t)` for the clip. `S.stage` and `cam.at` depend on `ctx.W` / `ctx.H`, so the same timeline re-lays out per aspect.

## 3. Catalog

Each entry: when to use it, the values you can tune, and an excerpt.

### 3.1 Fast-forward and cuts — `timeMap`

- When: waiting (loading, typing a long text, an answer streaming in) that the viewer only needs to see happen. Cut instead of fast-forward when the wait has no visible progress at all.
- Values: `speed` (×2–×8; ×4 is a safe default), `pad` (seconds kept at 1x at both ends of each idle range, so the viewer sees it stop and start), `cuts: [{start, end}]` (removed), `ranges: [{start, end, speed}]` (any other speed, e.g. 0.5 for slow motion).
- The output duration is rounded up to whole frames. `tm.cuts` lists the output times where a cut joins two source times: put a transition there (3.7).
- Show that time is running: a small `×4` badge from `tm.speedAt(t)`, or the camera pulled back to the overview during the idle shot.

```js
const tm = S.timeMap({ duration: events.duration, idle: shots.idle, cuts: [{ start: 31, end: 33.5 }], speed: 4, pad: 0.3, fps: 60 });
if (tm.speedAt(t) > 1) ctx.text(`×${tm.speedAt(t)}`, ctx.L.safe.x, ctx.L.safe.y, { font: ctx.font('heading', 4 * ctx.L.u) });
```

### 3.2 Camera: zoom to the action — `camera` / `keysFromShots`

- When: the action happens in a small part of the window (a button, a field, a menu). Almost every product demo.
- Values: `dur` (seconds per move; 0.6–1.0), `lead` (start the move this many seconds before the shot; 0.1–0.3. It lands `dur − lead` after the shot starts, so `lead` = `dur` lands as the action starts), `ease` (`inOut` calm / `out` snappy start / `linear` / `spring` with `preset`), `fill` (share of the frame the rect fills; 0.7–0.9), `S.stage(…, { maxZoom })` (default 3; above that the recording's pixels show).
- Keys: `{ t, view: 'overview' }`, `{ t, rect }`, `{ t, cx, cy, zoom }`, `{ t, follow: track, zoom }`. Moves add up, so a new key during a move blends in. Zoom moves on a log scale (zooming 1→2 feels as fast as 2→4). The centre is clamped so a zoomed window leaves no background inside `area` (by default the canvas minus `pad`).

```js
const cam = S.camera(S.keysFromShots(sh, { dur: 0.8, lead: 0.15, fill: 0.8 }), { ease: 'inOut' });
const cam2 = S.camera([{ t: 0, view: 'overview' }, { t: 2.9, rect: { x: 380, y: 180, w: 420, h: 260 }, ease: 'spring', preset: 'default' }]);
```

### 3.3 Camera: follow the cursor (vertical video) — `follow` key

- When: 9:16 (or 1:1) output of a landscape recording. The overview is small in a vertical frame, so keep a zoom and let the camera follow the point of attention.
- Values: `zoom` (2–3 in 9:16), the follow track's `smooth` (0.3–0.6 s; much larger than the drawn cursor's, so the camera glides instead of shaking), the `dur` of the move into follow mode.
- Branch on `ctx.L.orient` so 16:9 keeps the shot-based camera and 9:16 follows.

```js
const slow = S.cursorTrack(ev.cursor, { smooth: 0.45 });
const keys169 = S.keysFromShots(sh, { dur: 0.8 });
const keys916 = [{ t: 0, view: 'overview' }, { t: 1.0, follow: slow, zoom: 2.4, dur: 0.9 }];
const cams = { 169: S.camera(keys169), 916: S.camera(keys916) };
// in render: const cam = ctx.L.orient === 'portrait' ? cams[916] : cams[169];
```

### 3.4 Framed window — `background` + `windowFrame`

- When: always, unless the brief asks for a full-bleed recording. The frame makes a raw recording look intentional and gives the camera room to pull back.
- Values: `S.stage(…, { pad })` (margin in `L.u`; 6–10), `area` (the box the window sits in at zoom 1; e.g. the upper 70% of a 9:16 frame to leave space for captions), background (`'#hex'`, `{ colors, angle }`, `{ image, blur, dim }`), `windowFrame` style `{ radius, shadow: { blur, y, color }, border: { color, width } }` (in `L.u` at zoom 1).
- Use brand colours for the background. Do not use a centred title on a gradient as a scene by itself (authoring.md 11).

```js
const st = S.stage(c, { w: ev.region.w, h: ev.region.h, pad: 8 });
S.background(c, { image: c.img('wall'), blur: 24, dim: 0.2 });
S.windowFrame(c, st, view, draw, { radius: 1.6, shadow: { blur: 6, y: 2 }, border: { color: 'rgba(255,255,255,0.2)', width: 0.1 } });
```

### 3.5 Redrawn cursor — `cursorTrack` / `drawCursor` / `pressScale`

- Off by default. **When the recording shows the cursor, do not redraw it: overlay only the click ripples (3.6).** A redrawn cursor sits on top of the real one, and once the camera zooms in the two show as a double cursor. Common screen recorders (macOS `screencapture -v`, for one) always record the cursor, with no option to leave it out.
- When: the recording has no cursor (a recorder that can leave it out, such as ScreenCaptureKit with `showsCursor = false`). Then the redrawn cursor can be larger and smoother than the system one.
- Values: `smooth` (Gaussian smoothing in seconds; 0.04–0.1 for the drawn cursor, 0 to follow samples exactly), `size` (height in points; 26–40 reads on a phone), `fill` / `stroke`, `pressScale({ dur, amount })` (squeeze on mouse-down).
- Smoothing moves the cursor slightly off a click point; keep `smooth` small when clicks land on small targets.

```js
const cur = S.cursorTrack(ev.cursor, { smooth: 0.06 });
S.drawCursor(g, cur.at(t), { size: 34, scale: S.pressScale(ev.clicks, t) });
```

### 3.6 Click ripples — `clickRipples`

- When: every click the viewer should notice. Mouse-ups (`phase: 'up'`) are skipped.
- Values: `dur` (0.4–0.6), `radius` (points), `width`, `color` (white on dark UIs, brand accent on light ones).

```js
S.clickRipples(g, ev.clicks, t, { radius: 40, color: c.brand.colors.accent });
```

### 3.7 Transitions — `transitionAt` (and the camera pull-back)

Three kinds. `transitionAt(ctx, t, at, dur, kind, drawA, drawB, opts)` draws both sides into offscreen canvases; side A sees times just before `at` and side B times from `at`, so at a cut each side keeps its own source time. Draw overlays (keys, captions) after it, not inside each side, or they appear twice.

| Kind | When | Values |
|---|---|---|
| `pullback` (scale out → in) | Jumping to a different place or time; makes the jump readable | `dur` 0.5–0.8, `opts.scale` (smallest scale, 0.8), `opts.bg` |
| `slide` | Steps in a sequence (step 1 → step 2), switching apps or pages | `dur` 0.35–0.5, `opts.dir` (1 from the right, -1 from the left) |
| `crossfade` | Same place, later time (after a cut over a wait) | `dur` 0.3–0.5 |

```js
const KIND = ['crossfade', 'slide', 'pullback'];             // one per entry of tm.cuts
const i = tm.cuts.findIndex((c) => Math.abs(t - c) < 0.25);
if (i >= 0) S.transitionAt(ctx, t, tm.cuts[i], 0.5, KIND[i], frame, frame, { bg: ctx.brand.colors.ink });
else frame(ctx, t);
```

For the same recording without a cut, the camera does the scale-out → in by itself: `keysFromShots(sh, { via: 'overview' })` pulls back to the overview between two focus shots.

### 3.8 Spotlight — `spotlight`

- When: one control matters and the rest of the window is busy. Use inside `windowFrame` (points).
- Values: `dim` (0.4–0.65), `pad` (points around the rect), `radius`, `alpha` (fade with `S.envelope(t, start, end, fade)`).

```js
S.spotlight(g, shot.rect, { dim: 0.55, alpha: S.envelope(t, shot.start, shot.end, 0.3) });
```

### 3.9 Outline — `outline`

- When: point at something without darkening the rest (tutorials where the context matters).
- Values: `color` (brand accent), `width` (points), `pad`, `radius`, `alpha`.

```js
S.outline(g, shot.rect, { color: c.brand.colors.accent, width: 4, alpha: S.envelope(t, shot.start, shot.end, 0.25) });
```

### 3.10 Key overlay — `keyOverlay` (optional)

- When: keyboard shortcuts are part of what the viewer should learn. Off by default; turn it on for how-to videos.
- Values: `hold` (seconds each combo stays; 0.9–1.4), `fade`, `y` (fraction of the height), `size` (`L.u`), `font`, `bg`, `color`. Canvas coordinates: it does not zoom with the window.

```js
S.keyOverlay(ctx, ev.keys, t, { hold: 1.2, font: ctx.font('heading', 4.2 * ctx.L.u, 600) });
```

## 4. Presets

Named starting points. Write the chosen preset per cut in the scene's `verify` field (`◆ preset: how-to`) so the cut sheet shows it.

| Technique | Screen Studio style | How-to (tutorial) | Fast short (9:16) |
|---|---|---|---|
| Fast-forward | idle ×4, `pad` 0.3 | idle ×2–×3 (keep steps followable) | idle ×6–×8, cut waits over 4 s |
| Camera | `keysFromShots`, `dur` 0.9, `ease` `inOut`, `fill` 0.8 | `keysFromShots`, `dur` 0.7, `lead` 0.2, `fill` 0.75 | `follow` track, `zoom` 2.4, `smooth` 0.45 |
| Frame | gradient or blurred wallpaper, `pad` 8, radius 1.6, soft shadow | brand colour, `pad` 6 | `area` = upper 70%, `pad` 4 |
| Cursor | the recording's own; if it has none: redrawn, `size` 34, `smooth` 0.08, press squeeze | the recording's own; if none: redrawn, `size` 30, `smooth` 0.04 | the recording's own; if none: redrawn, `size` 40 |
| Clicks | ripples | ripples in the accent colour | ripples, `radius` 48 |
| Transitions | camera pull-back (`via: 'overview'`), crossfade at cuts | slide between steps | slide / pullback, `dur` 0.35 |
| Highlights | none, or a light spotlight | outline per step | spotlight on the key moment |
| Key overlay | off | on | on if shortcuts are the point |

## 5. Cut sheet

The cut sheet is the usual one (authoring.md 12). Build `meta.scenes` from `mapShots`: one shot = one cut, `start` / `end` in output time, so the cut sheet's lengths are what the viewer sees after fast-forward and cuts. Put `s.note` (source range, speeds and cuts inside it, e.g. `source 12.0–30.0 s, ×4 over 12.0–30.0 s`) into `screen` or `verify` so the human can find the moment in the recording. Shots squeezed below one frame by a cut are dropped; check the cut count against `shots.json`.

FB such as "zoom in later here" or "too fast" changes `lead`, `dur`, `speed` or `pad`, not the recording.

## 6. Limits

- Every extracted clip frame stays in memory (authoring.md 8). A long, high-resolution recording does not fit: trim the recording file itself to the parts you use (`cuts` only shorten the video: every frame of the file is still loaded; keep the event times in step), lower `meta.clips.*.fps` (24–30 is enough for UI) and set `maxWidth`. Zooming past `maxWidth / output width` shows soft pixels; keep `maxZoom` near that ratio.
- At ×N each output frame advances N / fps seconds of the recording, so clip frames are skipped (×4 at 60 fps on a 30 fps clip shows every second clip frame). Above about ×8 UI motion looks choppy; prefer a cut.
- The cursor can only be redrawn cleanly on a recording without one (3.5). When redrawing, it comes from samples; if the recorder dropped samples (a jump of several hundred points between two samples), the redrawn cursor glides across that gap.

## 7. Adding a technique

The catalog grows. To add one:

1. Write it as a pure function in `scripts/runtime/screen.js` (time and positions in, drawing or a value out; no state between frames, no `Math.random`). Drawing functions take `ctx` (canvas coordinates) or `g` inside `windowFrame` (points). Add a unit test of the maths to `tests/test-screen.sh` with expected values worked out by hand.
2. Add an entry under section 3 in this form:

```markdown
### 3.N Name — `functionName`

- When: the situation, in one or two lines.
- Values: each tunable parameter, its unit and a sensible range.

(excerpt of video.js, a few lines)
```

3. If it belongs in a preset, add it to the table in section 4.
