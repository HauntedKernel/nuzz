import bpy, sys, os, glob, mathutils

# args after `--`:  REFS  OUT  [TEXTURED_FBX]
argv = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
REFS, OUT = argv[0], argv[1]
TEX = argv[2] if len(argv) > 2 else None   # textured mesh (same topology) to colour the rig

CLIPS = [
    ("Happy Idle.fbx",            "idle",   8),
    ("Walking While Texting.fbx", "walk",  12),
    ("Running.fbx",               "run",   12),
    ("Jumping Up.fbx",            "jump",  10),
    ("Falling Idle.fbx",          "fall",   6),
    ("Punching.fbx",              "attack",10),
    ("Kicking.fbx",               "kick",  10),
    ("Hit To Body.fbx",           "hit",    8),
]
LOOK = mathutils.Vector((1, 0, 0))   # +x : character faces right
RES = 640

# ---- pull UVs + basecolor from the textured mesh once (Python lists survive scene wipes) ----
uv_src = None; basecolor = None
if TEX:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=TEX)
    mt = [o for o in bpy.data.objects if o.type == 'MESH'][0].data
    if mt.uv_layers.active:
        uv_src = [tuple(l.uv) for l in mt.uv_layers.active.data]
    bc = glob.glob(os.path.join(os.path.dirname(TEX), '**', '*basecolor*.[Pp][Nn][Gg]'), recursive=True)
    basecolor = bc[0] if bc else None
    print("TEX uvs:", len(uv_src) if uv_src else 0, "basecolor:", os.path.basename(basecolor) if basecolor else None)

def posed_bounds():
    deps = bpy.context.evaluated_depsgraph_get()
    mn = mathutils.Vector((1e18,)*3); mx = mathutils.Vector((-1e18,)*3)
    for o in bpy.data.objects:
        if o.type != 'MESH': continue
        ev = o.evaluated_get(deps); me = ev.to_mesh()
        for v in me.vertices:
            w = ev.matrix_world @ v.co
            for i in range(3): mn[i]=min(mn[i],w[i]); mx[i]=max(mx[i],w[i])
        ev.to_mesh_clear()
    return mn, mx

def hips_y():
    for ob in bpy.data.objects:
        if ob.type == 'ARMATURE':
            pb = ob.pose.bones.get('mixamorig:Hips') or (ob.pose.bones[0] if ob.pose.bones else None)
            if pb: return (ob.matrix_world @ pb.head).y
    return 0.0

def load(name):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=os.path.join(REFS, name))

def apply_texture():
    # copy UVs by index onto the rig mesh + assign a flat (shadeless) basecolor material
    if not (uv_src and basecolor): return
    mesh = [o for o in bpy.data.objects if o.type == 'MESH'][0].data
    if len(mesh.loops) != len(uv_src):
        print("  ! loop mismatch, skipping texture for this clip"); return
    uvl = mesh.uv_layers.new(name='UVMap')
    for i, l in enumerate(uvl.data): l.uv = uv_src[i]
    img = bpy.data.images.load(basecolor)
    nm = bpy.data.materials.new('flat'); nm.use_nodes = True
    nt = nm.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    emi = nt.nodes.new('ShaderNodeEmission')
    tx = nt.nodes.new('ShaderNodeTexImage'); tx.image = img
    nt.links.new(tx.outputs['Color'], emi.inputs['Color'])
    nt.links.new(emi.outputs['Emission'], out.inputs['Surface'])
    mesh.materials.clear(); mesh.materials.append(nm)

def anim_range():
    rs = [a.frame_range for a in bpy.data.actions if a.frame_range[1] > a.frame_range[0]]
    if not rs: return bpy.context.scene.frame_start, bpy.context.scene.frame_end
    return int(min(r[0] for r in rs)), int(max(r[1] for r in rs))

# --- reference framing from the idle, frame 1 ---
load(CLIPS[0][0])
bpy.context.scene.frame_set(1)
mn, mx = posed_bounds()
center = (mn + mx) / 2
height = mx.z - mn.z
ortho = height * 1.85
dist = (mx - mn).length * 3 + 1
cam_loc = mathutils.Vector((center.x - dist, center.y, center.z))
cam_rot = LOOK.to_track_quat('-Z', 'Y').to_euler()
print("REF height %.3f ortho %.3f" % (height, ortho))

def setup_world_cam():
    sc = bpy.context.scene
    sc.view_settings.view_transform = 'Standard'   # true, un-crushed colours for the texture
    sc.render.film_transparent = True
    sc.render.resolution_x = sc.render.resolution_y = RES
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGBA'
    w = sc.world or bpy.data.worlds.new('W'); sc.world = w; w.use_nodes = True
    sun_d = bpy.data.lights.new('S','SUN'); sun_d.energy = 3.2
    sun = bpy.data.objects.new('S', sun_d); sc.collection.objects.link(sun)
    sun.rotation_euler = cam_rot
    cd = bpy.data.cameras.new('c'); cd.type = 'ORTHO'; cd.ortho_scale = ortho
    cam = bpy.data.objects.new('c', cd); sc.collection.objects.link(cam)
    cam.location = cam_loc.copy(); cam.rotation_euler = cam_rot
    sc.camera = cam
    return sc, cam

for fname, clip, n in CLIPS:
    load(fname)
    apply_texture()
    sc, cam = setup_world_cam()
    s, e = anim_range()
    n = min(n, e - s + 1)
    frames = [round(s + (e - s) * i / max(1, n - 1)) for i in range(n)] if n > 1 else [s]
    sc.frame_set(frames[0]); ref_y = hips_y()
    d = os.path.join(OUT, clip); os.makedirs(d, exist_ok=True)
    for j, f in enumerate(frames):
        sc.frame_set(int(f))
        cam.location.y = cam_loc.y + (hips_y() - ref_y)
        sc.render.filepath = os.path.join(d, "%s_%02d" % (clip, j))
        bpy.ops.render.render(write_still=True)
    print("RENDERED", clip, frames)
print("ALL DONE")
