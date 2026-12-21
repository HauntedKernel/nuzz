#!/usr/bin/env python
"""Pack the rendered clip folders into game sprites sharing ONE crop box.

Unlike tools/sprites.py (one clip at a time), this computes a single union-alpha box
across EVERY frame of EVERY clip, so the character is the same size and his feet sit on
the same ground line in idle / walk / punch / jump / etc. Writes <clip>_NN.png to the
out dir and prints the seq() lines for the engine.
"""
import sys, os, glob
from PIL import Image

frames_root, out = sys.argv[1], sys.argv[2]
MAXDIM = 512
ALPHA = 8

clips = sorted(d for d in os.listdir(frames_root)
               if os.path.isdir(os.path.join(frames_root, d)))

# load every frame, scrub matte fringe
data = {}
for clip in clips:
    files = sorted(glob.glob(os.path.join(frames_root, clip, '*.png')))
    ims = []
    for f in files:
        im = Image.open(f).convert('RGBA')
        r, g, b, a = im.split()
        a = a.point(lambda v: 0 if v < ALPHA else v)
        ims.append(Image.merge('RGBA', (r, g, b, a)))
    data[clip] = ims

# global union box across ALL frames of ALL clips
box = None
for ims in data.values():
    for im in ims:
        bb = im.getchannel('A').getbbox()
        if bb is None: continue
        box = bb if box is None else (min(box[0], bb[0]), min(box[1], bb[1]),
                                      max(box[2], bb[2]), max(box[3], bb[3]))
bw, bh = box[2] - box[0], box[3] - box[1]
scale = min(1.0, MAXDIM / max(bw, bh))
ow, oh = max(1, round(bw * scale)), max(1, round(bh * scale))

os.makedirs(out, exist_ok=True)
print(f"shared box {bw}x{bh} -> {ow}x{oh}px")
lines = []
for clip, ims in data.items():
    for i, im in enumerate(ims):
        s = im.crop(box).resize((ow, oh), Image.LANCZOS)
        s.save(os.path.join(out, f"{clip}_{i:02d}.png"))
    lines.append(f"  {clip}: seq('{clip}', {len(ims)}),")
print(f"wrote {sum(len(v) for v in data.values())} sprites for {len(clips)} clips to {out}")
print("\nengine HFRAMES / ENEMY:")
print("\n".join(lines))
