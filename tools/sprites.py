#!/usr/bin/env python
"""Turn a folder of Blender-rendered animation frames into game-ready sprites.

Blender renders already have a clean alpha channel (Film > Transparent), so unlike
cutout.py there's NO background removal here — just the things that make a sequence
play nicely in the canvas engine:

  * ONE shared crop box for the whole clip (union of every frame's alpha bounds) so the
    character doesn't jitter or rescale frame-to-frame — feet stay planted.
  * uniform resize so the longest side == --max.
  * output named <clip>_00.png, _01.png, …  — exactly what seq('<clip>', N) loads in
    knights/index.html.

Usage:
  python tools/sprites.py <input_dir> <clip_name> [options]

Options:
  --out DIR     where to write frames        (default: knights/assets)
  --max N       longest side in px           (default: 512)
  --pad N       zero-pad width of the index  (default: 2  -> _00, _01)
  --alpha N     wipe pixels with alpha < N   (default: 8  -> kills faint matte fringe)
  --margin N    transparent px around the union box, post-resize (default: 0)

Example:
  # rendered walk frames sit in C:/renders/walk/ as 0001.png .. 0008.png
  python tools/sprites.py C:/renders/walk walk
  # -> knights/assets/walk_00.png .. walk_07.png   then in the game: walk: seq('walk',8)
"""
import sys, os, glob, argparse
from PIL import Image

EXT = ('.png', '.tga', '.webp')

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('input_dir')
    ap.add_argument('clip')
    ap.add_argument('--out', default=os.path.join('knights', 'assets'))
    ap.add_argument('--max', type=int, default=512)
    ap.add_argument('--pad', type=int, default=2)
    ap.add_argument('--alpha', type=int, default=8)
    ap.add_argument('--margin', type=int, default=0)
    a = ap.parse_args()

    files = sorted(f for f in glob.glob(os.path.join(a.input_dir, '*'))
                   if f.lower().endswith(EXT))
    if not files:
        sys.exit(f"no {'/'.join(EXT)} frames found in {a.input_dir}")

    # load all frames as RGBA, scrubbing the faint matte fringe so the union box is tight
    frames = []
    for f in files:
        im = Image.open(f).convert('RGBA')
        if a.alpha > 0:
            r, g, b, al = im.split()
            al = al.point(lambda v: 0 if v < a.alpha else v)
            im = Image.merge('RGBA', (r, g, b, al))
        frames.append(im)

    sizes = {im.size for im in frames}
    if len(sizes) > 1:
        sys.exit(f"frames have differing canvas sizes {sizes} — render the whole clip "
                 f"at one resolution so they share a crop box")

    # UNION of every frame's alpha bbox == the shared, jitter-free crop
    box = None
    for im in frames:
        bb = im.getchannel('A').getbbox()
        if bb is None:
            continue
        box = bb if box is None else (min(box[0], bb[0]), min(box[1], bb[1]),
                                      max(box[2], bb[2]), max(box[3], bb[3]))
    if box is None:
        sys.exit("every frame is fully transparent — nothing to crop")

    bw, bh = box[2] - box[0], box[3] - box[1]
    scale = a.max / max(bw, bh)
    ow, oh = max(1, round(bw * scale)), max(1, round(bh * scale))

    os.makedirs(a.out, exist_ok=True)
    for i, im in enumerate(frames):
        s = im.crop(box).resize((ow, oh), Image.LANCZOS)
        if a.margin > 0:
            canvas = Image.new('RGBA', (ow + 2 * a.margin, oh + 2 * a.margin), (0, 0, 0, 0))
            canvas.paste(s, (a.margin, a.margin))
            s = canvas
        name = f"{a.clip}_{str(i).zfill(a.pad)}.png"
        s.save(os.path.join(a.out, name))

    final = (ow + 2 * a.margin, oh + 2 * a.margin)
    print(f"{len(frames)} frames  union-box {bw}x{bh}px  ->  {final[0]}x{final[1]}px")
    print(f"wrote {a.clip}_{'0'*a.pad}..{str(len(frames)-1).zfill(a.pad)}.png to {a.out}")
    print(f"in knights/index.html:   {a.clip}: seq('{a.clip}', {len(frames)})")

if __name__ == '__main__':
    main()
