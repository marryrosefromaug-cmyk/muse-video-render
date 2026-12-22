"""Asal Soft Body capsule S-tube scene (v2 attempt).
Capsule = single remeshed mesh + SOFT_BODY modifier, gravity, tube/pedestal
= COLLISION modifiers. Simulation baked to point cache before render so
chunk rendering is deterministic.
Usage: blender -b --python softbody_scene.py -- CONFIG_JSON
Config keys: mode(metrics|bake|render), level(0..4), out_dir, frame_start,
frame_end, res_x, res_y, samples, engine, params{...soft body overrides},
cache_dir, metrics_path
"""
import bpy, math, sys, os, json, time
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
if argv and argv[0] in ("CYCLES","BLENDER_EEVEE_NEXT"):
    # GitHub workflow contract: ENGINE OUT_DIR START END RES_X RES_Y SAMPLES FORMAT
    # global frames 1..600, level = (start-1)//120, local frames within level
    _gs=int(argv[2]); _ge=int(argv[3]); _lv=(_gs-1)//120
    CFG = dict(mode="render", engine=argv[0], out_dir=argv[1], level=_lv,
               frame_start=_gs-_lv*120, frame_end=_ge-_lv*120,
               global_offset=_lv*120, res_x=int(argv[4]), res_y=int(argv[5]),
               samples=int(argv[6]))
else:
    CFG = json.loads(argv[0]) if argv else {}
MODE = CFG.get("mode", "metrics")
LEVEL = int(CFG.get("level", 2))          # 2 = 50% SOFT
OUT_DIR = CFG.get("out_dir", "/tmp/sb-frames")
F_START = int(CFG.get("frame_start", 1))
F_END = int(CFG.get("frame_end", 120))
RES_X = int(CFG.get("res_x", 540)); RES_Y = int(CFG.get("res_y", 960))
SAMPLES = int(CFG.get("samples", 16))
ENGINE = CFG.get("engine", "CYCLES")
PARAMS = CFG.get("params", {})
CACHE_DIR = CFG.get("cache_dir", "")
METRICS_PATH = CFG.get("metrics_path", "")
GLOBAL_OFFSET = int(CFG.get("global_offset", 0))  # frame number offset for naming

FPS = 30
SIM_FRAMES = int(CFG.get("sim_frames",120))  # 4s per level

# softness presets per level: goal_default (shape retention), pull/push springs,
# bend, damping, plastic, mass, friction(air), ball_stiff
PRESETS = {
    0: dict(goal=0.65, pull=0.80, push=0.85, bend=5.0, damping=3.0, plastic=0.0, mass=1.2),
    1: dict(goal=0.26, pull=0.70, push=0.78, bend=3.0, damping=2.0, plastic=0.0, mass=1.0),
    2: dict(goal=0.24, pull=0.66, push=0.76, bend=2.2, damping=1.8, plastic=0.0, mass=1.0),
    3: dict(goal=0.23, pull=0.62, push=0.74, bend=1.8, damping=1.8, plastic=0.0, mass=1.0),
    4: dict(goal=0.20, pull=0.60, push=0.75, bend=1.8, damping=1.8, plastic=0.0, mass=1.0),
}
COMMON = dict(step_min=3, step_max=25, error_threshold=0.1, voxel=0.09,
              goal_friction=0.5, air_friction=0.0, col_friction=0.0,
              cap_R=0.25, cap_L=0.35, tube_x_scale=0.65, tube_radius=0.47, col_radius=0.49,
              pusher_frame_start=1, pusher_frame_end=112, pusher_radius=0.36, gravity_scale=1.5, goal_spring=0.85, pusher_stretch=2.2)
P = dict(COMMON); P.update(PRESETS[LEVEL]); P.update(PARAMS)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = FPS
scene.frame_start = 1
scene.frame_end = SIM_FRAMES
scene.gravity = (0, 0, -9.81 * float(P.get("gravity_scale", 1.0)))

def principled(name, color, metallic=0.0, rough=0.35, transmission=0.0, ior=1.45, clearcoat=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Roughness"].default_value = rough
    if "Transmission Weight" in b.inputs:
        b.inputs["Transmission Weight"].default_value = transmission
    b.inputs["IOR"].default_value = ior
    if "Coat Weight" in b.inputs:
        b.inputs["Coat Weight"].default_value = clearcoat
        b.inputs["Coat Roughness"].default_value = 0.08
    return m

MAT_GLASS  = principled("GlassTube", (0.92,0.98,1.0), rough=0.04, transmission=1.0)
MAT_CHROME = principled("Chrome", (0.95,0.97,1.0), metallic=1.0, rough=0.06)
MAT_TEAL   = principled("TealCapsuleTentative", (0.02,0.72,0.64), rough=0.18, clearcoat=1.0)
MAT_WOOD   = principled("PedestalWood", (0.50,0.30,0.13), rough=0.62)
MAT_WOOD_T = principled("PedestalTop", (0.66,0.43,0.20), rough=0.55)
MAT_DARK   = principled("HoleDark", (0.10,0.06,0.03), rough=0.9)
MAT_FLOOR  = principled("FloorPastel", (0.42,0.65,0.90), rough=0.85)

def assign(o,m): o.data.materials.append(m); return o
def smooth(o):
    for p in o.data.polygons: p.use_smooth = True
def add_collision(o, thickness=0.02, friction=0.05):
    c = o.modifiers.new("Collision", 'COLLISION')
    c.settings.thickness_outer = thickness
    c.settings.thickness_inner = thickness
    c.settings.cloth_friction = friction
    c.settings.damping = 0.3
    c.settings.stickiness = 0.0
    return c

world = bpy.data.worlds.new("World"); scene.world = world; world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.38,0.62,0.90,1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.35

bpy.ops.mesh.primitive_plane_add(size=40, location=(0,0,-1.55))
assign(bpy.context.object, MAT_FLOOR); add_collision(bpy.context.object, 0.05, 0.5)
bpy.ops.mesh.primitive_plane_add(size=40, location=(0,6,4), rotation=(math.radians(90),0,0))
assign(bpy.context.object, MAT_FLOOR)

# pedestal (+collision so capsule lands on it)
bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=1.85, depth=1.5, location=(0,0,-0.8))
ped = assign(bpy.context.object, MAT_WOOD); smooth(ped); add_collision(ped, 0.03, 0.4)
bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=1.86, depth=0.10, location=(0,0,-0.02))
top = assign(bpy.context.object, MAT_WOOD_T); smooth(top); add_collision(top, 0.03, 0.4)
bpy.ops.mesh.primitive_torus_add(major_radius=1.85, minor_radius=0.045,
    major_segments=72, minor_segments=16, location=(0,0,0.03))
assign(bpy.context.object, MAT_CHROME); smooth(bpy.context.object)
bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.34, depth=0.06, location=(0.55*float(P.get("tube_x_scale",1.0)),0,0.045))
assign(bpy.context.object, MAT_DARK); smooth(bpy.context.object)

# --- S-tube path (same as v1) ---
_xs=float(P.get("tube_x_scale",1.0))
TUBE_PTS = [(0.55*_xs,0,0.05),(-0.95*_xs,0,1.15),(0.95*_xs,0,2.45),(-0.45*_xs,0,3.75)]
PATH_PTS = [Vector(p) for p in reversed(TUBE_PTS)]  # top -> bottom
def catmull(p0,p1,p2,p3,t):
    t2,t3=t*t,t*t*t
    return 0.5*((2*p1)+(-p0+p2)*t+(2*p0-5*p1+4*p2-p3)*t2+(-p0+3*p1-3*p2+p3)*t3)
def dense_path():
    pts=[PATH_PTS[0]*2-PATH_PTS[1]]+PATH_PTS+[PATH_PTS[-1]*2-PATH_PTS[-2]]
    dense=[]
    for i in range(len(PATH_PTS)-1):
        for j in range(80):
            dense.append(catmull(pts[i],pts[i+1],pts[i+2],pts[i+3],j/80))
    dense.append(PATH_PTS[-1])
    return dense
DENSE = dense_path()
curve = bpy.data.curves.new("STubeCurve",'CURVE')
curve.dimensions='3D'; curve.bevel_depth=float(P.get('tube_radius',0.40)); curve.bevel_resolution=5
spline = curve.splines.new('POLY')
dense_rev = list(reversed(DENSE))[::3]
spline.points.add(len(dense_rev)-1)
for pt,co in zip(spline.points,dense_rev):
    pt.co=(*co,1)
tube = bpy.data.objects.new("GlassSTube",curve); scene.collection.objects.link(tube)
assign(tube,MAT_GLASS); tube.visible_shadow=False
if P.get('hide_glass'): tube.hide_render=True

# invisible collision tube: same curve converted to mesh, slightly larger bore
# (collision shell at radius 0.42 so glass wall 0.40 stays visual, capsule
#  surface may touch 0.42 without poking through glass much)
col_curve = bpy.data.curves.new("ColTubeCurve",'CURVE')
col_curve.dimensions='3D'; col_curve.bevel_depth=float(P.get("col_radius",0.42)); col_curve.bevel_resolution=1
sp2 = col_curve.splines.new('POLY')
sp2.points.add(len(dense_rev)-1)
for pt,co in zip(sp2.points,dense_rev):
    pt.co=(*co,1)
col_tube = bpy.data.objects.new("CollisionTube",col_curve); scene.collection.objects.link(col_tube)
bpy.context.view_layer.objects.active = col_tube
col_tube.select_set(True)
bpy.ops.object.convert(target='MESH')
col_tube = bpy.context.object
col_tube.hide_render = True
# flip normals: collision must CONTAIN capsule inside hollow tube, not treat
# tube as solid volume pushing capsule out (try2 evidence: centre escaped)
import bmesh
_bm=bmesh.new(); _bm.from_mesh(col_tube.data)
bmesh.ops.reverse_faces(_bm, faces=list(_bm.faces))
_bm.to_mesh(col_tube.data); _bm.free()
add_collision(col_tube, float(P.get("col_thickness",0.03)), float(P.get("col_friction",0.05)))

def collar(loc,deg):
    bpy.ops.mesh.primitive_torus_add(major_radius=0.42, minor_radius=0.07,
        major_segments=48, minor_segments=16, location=loc,
        rotation=(0,math.radians(deg),0))
    assign(bpy.context.object,MAT_CHROME); smooth(bpy.context.object)
_xs2=float(P.get("tube_x_scale",1.0)); collar((0.30*_xs2,0,0.32),-35); collar((-0.40*_xs2,0,3.68),-40)

# --- capsule: single mesh (cylinder + 2 spheres, voxel remesh) ---
R,L = float(P.get("cap_R",0.28)),float(P.get("cap_L",0.55))
parts=[]
bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=R, depth=L, location=(0,0,0))
parts.append(bpy.context.object)
for sgn in (1,-1):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=R, location=(0,0,sgn*L/2))
    parts.append(bpy.context.object)
for o in parts: o.select_set(True)
bpy.context.view_layer.objects.active = parts[0]
bpy.ops.object.join()
capsule = bpy.context.object
capsule.name = "SoftCapsule"
rem = capsule.modifiers.new("Remesh",'REMESH')
rem.mode='VOXEL'; rem.voxel_size=float(P.get("voxel",0.075))
bpy.ops.object.modifier_apply(modifier=rem.name)
assign(capsule,MAT_TEAL); smooth(capsule)

# start pose: just above tube entry, aligned with entry tangent
entry = DENSE[0]; entry_tan = (DENSE[4]-DENSE[0]).normalized()
# start INSIDE tube near entry (centre on path) so gravity slides it through;
# dropping from outside lands on tube exterior and never enters (try1 evidence)
_si = int(P.get("start_index", 14))
start_pos = DENSE[_si]
entry_tan = (DENSE[_si+4]-DENSE[_si]).normalized()
capsule.location = start_pos
capsule.rotation_mode='QUATERNION'
capsule.rotation_quaternion = Vector((0,0,1)).rotation_difference(entry_tan)

# --- soft body ---
sb = capsule.modifiers.new("SoftBody",'SOFT_BODY')
s = sb.settings
s.mass = float(P["mass"])
s.speed = float(P.get("speed",1.0))
s.use_goal = True
s.goal_default = float(P["goal"])
s.goal_spring = float(P.get("goal_spring",0.5))
s.goal_friction = float(P.get("goal_friction",5.0))
s.use_edges = True
s.pull = float(P["pull"]); s.push = float(P["push"])
s.bend = float(P["bend"]); s.shear = float(P.get("shear",0.5))
s.damping = float(P["damping"])
s.plastic = int(round(float(P["plastic"])*100))
s.friction = float(P.get("air_friction",0.2))
s.use_self_collision = bool(P.get("self_collision",False))
s.use_stiff_quads = bool(P.get("stiff_quads",False))
s.use_face_collision = bool(P.get("face_collision",False))
s.use_edge_collision = True
s.ball_size = float(P.get("ball_size",0.06))
s.ball_stiff = float(P.get("ball_stiff",1.0))
s.ball_damp = float(P.get("ball_damp",0.5))
s.step_min = int(P.get("step_min",10))
s.step_max = int(P.get("step_max",40))
s.error_threshold = float(P.get("error_threshold",0.05))
s.use_auto_step = True
cache = sb.point_cache
cache.frame_start = 1
cache.frame_end = SIM_FRAMES
if CACHE_DIR:
    os.makedirs(CACHE_DIR, exist_ok=True)
    cache.use_disk_cache = True
    cache.filepath = CACHE_DIR

# invisible pusher sphere: keyframed along path behind capsule, collision
# pushes soft body through tube (gravity alone too slow/sticky: try4-6 evidence)
if P.get("pusher", True):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=float(P.get("pusher_radius",0.36)), location=DENSE[0])
    pusher = bpy.context.object; pusher.name="Pusher"; pusher.hide_render=True
    pusher.scale=(1,1,float(P.get("pusher_stretch",1.0)))
    add_collision(pusher, 0.02, 0.0)
    p_start = int(P.get("pusher_start_index", -30))
    p_end = int(P.get("pusher_end_index", len(DENSE)-5))
    p_f0 = int(P.get("pusher_frame_start", 5))
    p_f1 = int(P.get("pusher_frame_end", 105))
    def path_point(idx):
        if idx < 0:
            tan=(DENSE[4]-DENSE[0]).normalized()
            return DENSE[0] + tan*idx*0.023
        return DENSE[min(idx, len(DENSE)-1)]
    for f in range(1, SIM_FRAMES+1):
        if f <= p_f0: idx = p_start
        elif f >= p_f1: idx = p_end + (f-p_f1)*2
        else:
            t=(f-p_f0)/(p_f1-p_f0); t=t*t*(3-2*t)
            idx = p_start + (p_end-p_start)*t
        pusher.location = path_point(int(idx))
        _i2=max(0,min(len(DENSE)-1,int(idx))); _tan=(DENSE[min(_i2+4,len(DENSE)-1)]-DENSE[max(_i2-4,0)]).normalized()
        pusher.rotation_mode='QUATERNION'
        pusher.rotation_quaternion=Vector((0,0,1)).rotation_difference(_tan)
        pusher.keyframe_insert("location", frame=f)
        pusher.keyframe_insert("rotation_quaternion", frame=f)

# lights + camera (same as v1)
bpy.ops.object.light_add(type='SUN', location=(4,-4,8)); sun=bpy.context.object
sun.data.energy=2.0; sun.rotation_euler=(math.radians(52),0,math.radians(32))
bpy.ops.object.light_add(type='AREA', location=(-3.5,-5,4.5)); area=bpy.context.object
area.data.energy=300; area.data.size=4; area.rotation_euler=(math.radians(70),0,math.radians(-25))
bpy.ops.object.light_add(type='AREA', location=(3.5,2.5,5)); rim=bpy.context.object
rim.data.energy=260; rim.data.size=3; rim.rotation_euler=(math.radians(120),0,math.radians(140))
bpy.ops.object.camera_add(location=(0,-9.6,2.05), rotation=(math.radians(88),0,0))
cam=bpy.context.object; cam.data.lens=50; scene.camera=cam

def capsule_metrics(frame):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = capsule.evaluated_get(dg)
    mesh = ev.to_mesh()
    verts = [ev.matrix_world @ v.co for v in mesh.vertices]
    import bmesh as _bm2
    _b=_bm2.new(); _b.from_mesh(mesh); _vol=abs(_b.calc_volume()); _b.free()
    ev.to_mesh_clear()
    centre = sum(verts, Vector())/len(verts)
    # deformation: bbox size vs rest (0.56,0.56,1.11)
    xs=[v.x for v in verts]; ys=[v.y for v in verts]; zs=[v.z for v in verts]
    size=(max(xs)-min(xs), max(ys)-min(ys), max(zs)-min(zs))
    # nearest path distance of centre + max vertex distance to path (leak check)
    def nearest_dist(p):
        return min((p-q).length for q in DENSE[::2])
    max_v = max(nearest_dist(v) for v in verts[::4])
    return dict(frame=frame, volume=round(_vol,4), centre=[round(c,3) for c in centre],
                size=[round(x,3) for x in size],
                centre_path_dist=round(nearest_dist(centre),3),
                max_vertex_path_dist=round(max_v,3),
                nverts=len(verts))

t0=time.time()
if MODE in ("metrics","bake"):
    rows=[]
    for f in range(1, SIM_FRAMES+1):
        _tf=time.time(); scene.frame_set(f); print(f"FRAME {f} {time.time()-_tf:.2f}s",flush=True)
        if f%5==0 or f<=3 or f==SIM_FRAMES:
            rows.append(capsule_metrics(f))
    bake_s = time.time()-t0
    # progress: centre z start/end, min z, reached pedestal?
    zs=[r["centre"][2] for r in rows]
    summary=dict(level=LEVEL, params=P, bake_seconds=round(bake_s,2),
                 start_centre=rows[0]["centre"], end_centre=rows[-1]["centre"],
                 min_centre_z=min(zs), max_vertex_path_dist=max(r["max_vertex_path_dist"] for r in rows),
                 rows=rows)
    print("SB_SUMMARY "+json.dumps({k:v for k,v in summary.items() if k!="rows"}))
    if METRICS_PATH:
        with open(METRICS_PATH,"w") as fh: json.dump(summary,fh,indent=1)
    if MODE=="bake":
        # bake point cache to disk for chunk renders
        bpy.context.view_layer.objects.active = capsule
        capsule.select_set(True)
        bpy.ops.ptcache.bake(bake=True)
        print(f"SB_BAKED seconds={time.time()-t0:.2f} cache={CACHE_DIR}")

if MODE=="render":
    scene.render.engine=ENGINE
    scene.render.resolution_x=RES_X; scene.render.resolution_y=RES_Y
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='JPEG'
    scene.render.image_settings.quality=95
    scene.view_settings.view_transform='AgX'
    if ENGINE=='CYCLES':
        scene.cycles.samples=SAMPLES; scene.cycles.device='CPU'
        scene.cycles.use_denoising=True
        scene.cycles.use_adaptive_sampling=True
        scene.cycles.adaptive_threshold=0.01
        scene.cycles.max_bounces=6; scene.cycles.diffuse_bounces=3
        scene.cycles.glossy_bounces=4; scene.cycles.transmission_bounces=6
        scene.cycles.transparent_max_bounces=6
        scene.cycles.caustics_reflective=False; scene.cycles.caustics_refractive=False
        scene.cycles.clamp_indirect=5.0
    elif ENGINE=='BLENDER_EEVEE_NEXT':
        scene.eevee.taa_render_samples=SAMPLES
        try: scene.eevee.use_raytracing=True
        except Exception: pass
    os.makedirs(OUT_DIR,exist_ok=True)
    # step through sim from frame 1 so physics state is correct (or read cache)
    for f in range(1, F_START):
        scene.frame_set(f)
    _every=int(CFG.get("render_every",1))
    for f in range(F_START, F_END+1):
        scene.frame_set(f)
        if (f-F_START)%_every!=0: continue
        scene.render.filepath=os.path.join(OUT_DIR,f"frame_{f+GLOBAL_OFFSET:04d}.jpg")
        bpy.ops.render.render(write_still=True)
    n=F_END-F_START+1
    print(f"RENDER_DONE engine={ENGINE} level={LEVEL} frames={n} res={RES_X}x{RES_Y} "
          f"samples={SAMPLES} render_seconds={time.time()-t0:.2f} sec_per_frame={(time.time()-t0)/n:.2f}")
