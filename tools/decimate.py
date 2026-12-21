#!/usr/bin/env python
"""Decimate a dense image-to-3D mesh so Mixamo can auto-rig it.

Tripo/Meshy/etc. export ~1-2 MILLION triangles; Mixamo silently fails to rig anything
that heavy. This welds coincident verts, collapses to a target tri count (preserving
UVs), and re-exports a small FBX. Detail loss is invisible once it's a 2D sprite.

Run through Blender, NOT plain python:

  "C:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background \
      --python tools/decimate.py -- <in.fbx|.glb> <out.fbx> [target_tris]

  target_tris defaults to 50000.
"""
import bpy, sys, os

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
if len(argv) < 2:
    sys.exit("usage: ... --python tools/decimate.py -- <in> <out.fbx> [target_tris]")
inp, outp = argv[0], argv[1]
target = int(argv[2]) if len(argv) > 2 else 50000

bpy.ops.wm.read_factory_settings(use_empty=True)
ext = os.path.splitext(inp)[1].lower()
if ext == '.fbx':              bpy.ops.import_scene.fbx(filepath=inp)
elif ext in ('.glb', '.gltf'): bpy.ops.import_scene.gltf(filepath=inp)
elif ext == '.obj':            bpy.ops.wm.obj_import(filepath=inp)
else:                          sys.exit(f"unsupported input: {ext}")

meshes = [o for o in bpy.data.objects if o.type == 'MESH']
if not meshes:
    sys.exit("no mesh found in input")
obj = max(meshes, key=lambda o: len(o.data.vertices))
bpy.context.view_layer.objects.active = obj
obj.select_set(True)

tris_before = sum(len(p.vertices) - 2 for p in obj.data.polygons)

bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.mesh.remove_doubles(threshold=0.0001)     # Tripo meshes often have doubles
bpy.ops.object.mode_set(mode='OBJECT')

m = obj.modifiers.new('dec', 'DECIMATE')
m.decimate_type = 'COLLAPSE'                       # COLLAPSE preserves UVs (PLANAR doesn't)
m.ratio = min(1.0, target / max(1, tris_before))
bpy.ops.object.modifier_apply(modifier=m.name)

tris_after = sum(len(p.vertices) - 2 for p in obj.data.polygons)
print(f"TRIS_BEFORE: {tris_before}  TRIS_AFTER: {tris_after}")

bpy.ops.object.select_all(action='DESELECT')
obj.select_set(True)
# embed textures so the decimated FBX stays self-contained for Mixamo (COLLAPSE kept the UVs).
# harmless when the mesh has no texture (e.g. a bare-geometry model).
bpy.ops.export_scene.fbx(filepath=outp, use_selection=True,
                         path_mode='COPY', embed_textures=True,
                         bake_anim=False, mesh_smooth_type='FACE')
print("EXPORTED:", outp)
