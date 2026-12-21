# Art pipeline: Blender → 2D sprites

Turn a character into animated sprite frames the canvas games can use. The whole
chain reuses MidJourney art you already make — you don't model from scratch.

```
MJ "model sheet" image → image-to-3D (.glb) → DECIMATE → Mixamo (rig+anim)
   → Blender render (orthographic, transparent) → tools/sprites.py → knights/assets → game
```

## 1. Source image (MidJourney)
Make a clean input for image-to-3D — full body, **T-pose**, arms out, **front view**,
flat even lighting, plain white background, no shadow, clearly **bipedal**, no tail.
Image-to-3D and Mixamo both want "a person in a costume," not an action pose.

## 2. Image-to-3D
Tripo / Meshy / Rodin. Download the model. (Tripo defaults to `.glb`/`.fbx`.)

## 3. Decimate ⚠️ the step everyone misses
Image-to-3D meshes are ~1–2 **million** triangles. **Mixamo silently fails to rig
anything that dense.** Knock it down to ~50k tris (invisible once it's a 2D sprite):

```bash
# extract the model first if it's a zip, then:
"/c/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background \
  --python tools/decimate.py -- <in.fbx> <out.fbx> 50000
```
(`tools/decimate.py` welds doubles, collapses to the target tri count keeping UVs, and
re-exports a small FBX. A 110 MB / 2 M-tri Tripo file → ~1.7 MB / 50 k tris.)

Mixamo only accepts **FBX / OBJ / ZIP** — never `.glb`. Convert in Blender if needed.

## 4. Rig + animate (Mixamo, free)
mixamo.com → Upload Character → the decimated FBX → place markers → auto-rig.
Grab animations (Walk, Run, Sword Slash, Jump, Hit) → download each as **FBX (with skin)**.
Re-apply the full-res textures back in Blender afterward if you want them for rendering.

## 5. Render to frames (Blender)
One command per clip — auto ortho camera, flat light, transparent film:

```bash
"/c/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background \
  --python tools/render_sprites.py -- \
  --in walk.fbx --out C:/renders/walk --axis -y --res 768
```
Try a couple of `--axis` values (`-y`, `+x`, …) and keep the clean **side profile** —
the games are side-scrollers. Output is one PNG per frame.

## 6. Pack into sprites (tools/sprites.py)
Crops every frame to **one shared box** (so the character doesn't jitter), resizes, and
names them for the engine:

```bash
python tools/sprites.py C:/renders/walk walk      # -> knights/assets/walk_00.png ...
```
It prints the exact line to paste into the game (see next).

## 7. Wire into the game
In `knights/index.html`, the animation table is the only thing to edit:

```js
const HFRAMES={
  idle:   seq('idle', 4),
  walk:   seq('walk', 8),       // <- was [P('run1'),P('run2')]
  attack: seq('slash', 6),
  jump:   seq('jump', 5),
};
// ANIM fps controls playback speed; walk is distance-driven so it always matches movement.
const ENEMY_WALK = seq('enemy_walk', 8);   // enemies too
```
`seq('name', N)` loads `assets/name_00.png … name_0(N-1).png`. Frame count is free —
the walk cycle is distance-driven (`HWALKCYC`), so more frames = smoother, not slower.

Then bump the service-worker cache version (`sw.js`) and deploy per the Nuzz deploy steps
(mirror `knights/` → `public/knights/`).
```
