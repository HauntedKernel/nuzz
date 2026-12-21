#!/usr/bin/env python
"""Render a rigged+animated model to flat 2D sprite frames, headless, from Blender.

Sets up the boring-but-critical bits automatically: an ORTHOGRAPHIC camera that
auto-frames the character, a transparent film (so frames come out with alpha),
and even flat lighting. Renders the timeline to a PNG sequence you then feed to
tools/sprites.py.

Run it through your Blender (NOT plain python):

  "C:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background \
      --python tools/render_sprites.py -- \
      --in path/to/animated.fbx --out C:/renders/walk --axis -y --res 768 --start 1 --end 8

Args after the `--`:
  --in FILE     .fbx / .glb / .blend with the animation on the active object
  --out DIR     folder for the rendered frames (created if missing)
  --axis A      which way the camera looks at the character: +x -x +y -y +z -z
                (default -y).  Try a couple — pick the clean side profile.
  --res N       square render resolution in px            (default 768)
  --start/--end frame range to render        (default: the scene's own range)
  --margin F    extra framing room, 1.0 = tight           (default 1.15)

Then:  python tools/sprites.py C:/renders/walk walk
"""
import bpy, sys, os, argparse, mathutils

def parse():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument('--in', dest='inp', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--axis', default='-y')
    ap.add_argument('--res', type=int, default=768)
    ap.add_argument('--start', type=int, default=None)
    ap.add_argument('--end', type=int, default=None)
    ap.add_argument('--margin', type=float, default=1.15)
    return ap.parse_args(argv)

AXES = {'+x': (1,0,0), '-x': (-1,0,0), '+y': (0,1,0),
        '-y': (0,-1,0), '+z': (0,0,1), '-z': (0,0,-1)}

def load(path):
    ext = os.path.splitext(path)[1].lower()
    if ext == '.blend':
        bpy.ops.wm.open_mainfile(filepath=path); return
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if ext == '.fbx':   bpy.ops.import_scene.fbx(filepath=path)
    elif ext in ('.glb', '.gltf'): bpy.ops.import_scene.gltf(filepath=path)
    else: sys.exit(f"unsupported input: {ext}")

def world_bounds():
    mn = mathutils.Vector(( 1e18,)*3); mx = mathutils.Vector((-1e18,)*3)
    for o in bpy.data.objects:
        if o.type != 'MESH': continue
        for c in o.bound_box:
            w = o.matrix_world @ mathutils.Vector(c)
            for i in range(3):
                mn[i] = min(mn[i], w[i]); mx[i] = max(mx[i], w[i])
    return mn, mx

def main():
    a = parse()
    load(a.inp)

    mn, mx = world_bounds()
    center = (mn + mx) / 2
    size = mx - mn
    look = mathutils.Vector(AXES[a.axis])

    # ortho scale must cover the two axes perpendicular to the view direction
    perp = [size[i] for i in range(3) if abs(look[i]) < 0.5]
    ortho = (max(perp) if perp else max(size)) * a.margin

    cam_data = bpy.data.cameras.new('SpriteCam')
    cam_data.type = 'ORTHO'
    cam_data.ortho_scale = ortho
    cam = bpy.data.objects.new('SpriteCam', cam_data)
    bpy.context.scene.collection.objects.link(cam)
    dist = max(size) * 3 + 1
    cam.location = center - look * dist
    # aim the camera at the character: its local -Z must point along the view direction
    cam.rotation_euler = look.to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.camera = cam

    # even, flat lighting: a sun from the camera side + bright world ambient
    sun_data = bpy.data.lights.new('Sun', 'SUN'); sun_data.energy = 4.0
    sun = bpy.data.objects.new('Sun', sun_data)
    bpy.context.scene.collection.objects.link(sun)
    sun.rotation_euler = cam.rotation_euler
    world = bpy.context.scene.world or bpy.data.worlds.new('W')
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get('Background')
    if bg: bg.inputs[1].default_value = 0.6   # ambient strength

    sc = bpy.context.scene
    sc.render.film_transparent = True
    sc.render.resolution_x = sc.render.resolution_y = a.res
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGBA'
    if a.start is not None: sc.frame_start = a.start
    if a.end   is not None: sc.frame_end   = a.end

    os.makedirs(a.out, exist_ok=True)
    sc.render.filepath = os.path.join(a.out, 'f_')
    print(f"rendering frames {sc.frame_start}..{sc.frame_end} "
          f"axis {a.axis} ortho {ortho:.3f} -> {a.out}")
    bpy.ops.render.render(animation=True)
    print("done. next:  python tools/sprites.py", a.out, "<clip_name>")

main()
