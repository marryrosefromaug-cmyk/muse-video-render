"""Original soft-capsule S-tube 20s proof (Cycles). 600 frames, 30fps, 5 levels.
Deterministic keyframed deformation along path (chunk-safe, no bake state):
capsule squash/stretch/speed changes per softness level. No competitor assets.
Usage: blender -b --python scene.py -- ENGINE OUT_DIR START END RES_X RES_Y SAMPLES FORMAT
"""
import bpy, math, sys, time, os
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ENGINE = argv[0] if argv else "CYCLES"
OUT_DIR = argv[1] if len(argv) > 1 else "/tmp/capsule-proof"
FRAME_START = int(argv[2]) if len(argv) > 2 else 1
FRAME_END = int(argv[3]) if len(argv) > 3 else 600
RES_X = int(argv[4]) if len(argv) > 4 else 1080
RES_Y = int(argv[5]) if len(argv) > 5 else 1920
SAMPLES = int(argv[6]) if len(argv) > 6 else 16
FORMAT = argv[7] if len(argv) > 7 else "JPEG"

FPS = 30
LEVEL_FRAMES = 120  # 4s x 5 levels = 600

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = FPS
scene.frame_start = 1
scene.frame_end = 600

def principled(name, color, metallic=0.0, rough=0.35, transmission=0.0,
               ior=1.45, clearcoat=0.0):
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
MAT_TEAL_L = principled("TealCapsuleLight", (0.45,0.95,0.86), rough=0.15, clearcoat=1.0)
MAT_WOOD   = principled("PedestalWood", (0.50,0.30,0.13), rough=0.62)
MAT_WOOD_T = principled("PedestalTop", (0.66,0.43,0.20), rough=0.55)
MAT_DARK   = principled("HoleDark", (0.10,0.06,0.03), rough=0.9)
MAT_FLOOR  = principled("FloorPastel", (0.42,0.65,0.90), rough=0.85)

def assign(o,m): o.data.materials.append(m); return o
def smooth(o):
    for p in o.data.polygons: p.use_smooth = True

world = bpy.data.worlds.new("World"); scene.world = world; world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.38,0.62,0.90,1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.35

bpy.ops.mesh.primitive_plane_add(size=40, location=(0,0,-1.55))
assign(bpy.context.object, MAT_FLOOR)
bpy.ops.mesh.primitive_plane_add(size=40, location=(0,6,4), rotation=(math.radians(90),0,0))
assign(bpy.context.object, MAT_FLOOR)

# pedestal
bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=1.85, depth=1.5, location=(0,0,-0.8))
ped = assign(bpy.context.object, MAT_WOOD); smooth(ped)
bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=1.86, depth=0.10, location=(0,0,-0.02))
top = assign(bpy.context.object, MAT_WOOD_T); smooth(top)
bpy.ops.mesh.primitive_torus_add(major_radius=1.85, minor_radius=0.045,
    major_segments=72, minor_segments=16, location=(0,0,0.03))
assign(bpy.context.object, MAT_CHROME); smooth(bpy.context.object)
bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.34, depth=0.06, location=(0.55,0,0.045))
assign(bpy.context.object, MAT_DARK); smooth(bpy.context.object)

# glass S-tube: poly spline sampled from SAME catmull path capsule follows
TUBE_PTS = [(0.55,0,0.05),(-0.95,0,1.15),(0.95,0,2.45),(-0.45,0,3.75)]
PATH_PTS_EARLY = [Vector(p) for p in reversed(TUBE_PTS)]
def _catmull(p0,p1,p2,p3,t):
    t2,t3=t*t,t*t*t
    return 0.5*((2*p1)+(-p0+p2)*t+(2*p0-5*p1+4*p2-p3)*t2+(-p0+3*p1-3*p2+p3)*t3)
def _dense_path():
    pts=[PATH_PTS_EARLY[0]*2-PATH_PTS_EARLY[1]]+PATH_PTS_EARLY+[PATH_PTS_EARLY[-1]*2-PATH_PTS_EARLY[-2]]
    dense=[]
    for i in range(len(PATH_PTS_EARLY)-1):
        for j in range(60):
            dense.append(_catmull(pts[i],pts[i+1],pts[i+2],pts[i+3],j/60))
    dense.append(PATH_PTS_EARLY[-1])
    return dense
curve = bpy.data.curves.new("STubeCurve",'CURVE')
curve.dimensions='3D'; curve.bevel_depth=0.40; curve.bevel_resolution=5
spline = curve.splines.new('POLY')
dense_rev = list(reversed(_dense_path()))[::3]
spline.points.add(len(dense_rev)-1)
for pt,co in zip(spline.points,dense_rev):
    pt.co=(*co,1)
tube = bpy.data.objects.new("GlassSTube",curve); scene.collection.objects.link(tube)
assign(tube,MAT_GLASS); tube.visible_shadow=False

def collar(loc,deg):
    bpy.ops.mesh.primitive_torus_add(major_radius=0.42, minor_radius=0.07,
        major_segments=48, minor_segments=16, location=loc,
        rotation=(0,math.radians(deg),0))
    assign(bpy.context.object,MAT_CHROME); smooth(bpy.context.object)
collar((0.30,0,0.32),-35); collar((-0.40,0,3.68),-40)

# capsule: empty root + body parts (axis = local Z)
root = bpy.data.objects.new("CapsuleRoot", None); scene.collection.objects.link(root)
R,L = 0.28,0.55
bpy.ops.mesh.primitive_cylinder_add(vertices=40, radius=R, depth=L, location=(0,0,0))
body = assign(bpy.context.object,MAT_TEAL); smooth(body); body.parent=root
for sgn,mat in ((1,MAT_TEAL_L),(-1,MAT_TEAL)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=40, ring_count=24, radius=R, location=(0,0,sgn*L/2))
    cap = assign(bpy.context.object,mat); smooth(cap); cap.parent=root
bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.055, depth=L*0.9, location=(-0.10,-0.24,0))
stripe = assign(bpy.context.object,MAT_TEAL_L); smooth(stripe); stripe.parent=root

# lights + camera (same as still gate)
bpy.ops.object.light_add(type='SUN', location=(4,-4,8)); sun=bpy.context.object
sun.data.energy=2.0; sun.rotation_euler=(math.radians(52),0,math.radians(32))
bpy.ops.object.light_add(type='AREA', location=(-3.5,-5,4.5)); area=bpy.context.object
area.data.energy=300; area.data.size=4; area.rotation_euler=(math.radians(70),0,math.radians(-25))
bpy.ops.object.light_add(type='AREA', location=(3.5,2.5,5)); rim=bpy.context.object
rim.data.energy=260; rim.data.size=3; rim.rotation_euler=(math.radians(120),0,math.radians(140))
bpy.ops.object.camera_add(location=(0,-9.6,2.05), rotation=(math.radians(88),0,0))
cam=bpy.context.object; cam.data.lens=50; scene.camera=cam

# ---------- path sampling (Catmull-Rom through tube points, top->bottom) ----------
PATH_PTS = [Vector(p) for p in reversed(TUBE_PTS)]  # top entry -> bottom exit
def catmull(p0,p1,p2,p3,t):
    t2,t3=t*t,t*t*t
    return 0.5*((2*p1)+(-p0+p2)*t+(2*p0-5*p1+4*p2-p3)*t2+(-p0+3*p1-3*p2+p3)*t3)
def path_pos(u):
    """u 0..1 along tube centreline (approx arc-length via dense sampling)."""
    pts=[PATH_PTS[0]*2-PATH_PTS[1]]+PATH_PTS+[PATH_PTS[-1]*2-PATH_PTS[-2]]
    dense=[]
    for i in range(len(PATH_PTS)-1):
        for j in range(60):
            dense.append(catmull(pts[i],pts[i+1],pts[i+2],pts[i+3],j/60))
    dense.append(PATH_PTS[-1])
    # arc length table
    total=0; table=[0]
    for a,b in zip(dense,dense[1:]):
        total+=(b-a).length; table.append(total)
    target=u*total
    for i in range(1,len(table)):
        if table[i]>=target:
            f=(target-table[i-1])/max(table[i]-table[i-1],1e-6)
            return dense[i-1].lerp(dense[i],f)
    return dense[-1]
PATH_CACHE={}
def path_at(u):
    k=round(u,4)
    if k not in PATH_CACHE:
        p=path_pos(u)
        p2=path_pos(min(u+0.01,1.0)); p1=path_pos(max(u-0.01,0.0))
        PATH_CACHE[k]=(p,(p2-p1).normalized())
    return PATH_CACHE[k]

def smoothstep(a,b,x):
    t=max(0.0,min(1.0,(x-a)/(b-a))); return t*t*(3-2*t)
def ease_io(t): return t*t*(3-2*t)

# per-level behaviour: returns (pos, tangent, scale_xyz) for local t 0..1
def level_pose(level, t):
    if level==0:   # 0% rigid: enters, stuck at first bend, pops back out, falls on pedestal
        if t<0.30:
            u=0.30*ease_io(t/0.30); p,tan=path_at(u); return p,tan,(1,1,1)
        if t<0.55:  # stuck wobble
            u=0.30+0.012*math.sin((t-0.30)*90); p,tan=path_at(u); return p,tan,(1,1,1)
        if t<0.72:  # pushed back out the top
            u=0.30*(1-ease_io((t-0.55)/0.17)); p,tan=path_at(max(u,0.0)); return p,tan,(1,1,1)
        # fall onto pedestal top left side, bounce settle
        ft=(t-0.72)/0.28
        start,_=path_at(0.0)
        end=Vector((-1.05,0,0.32))
        p=start.lerp(end,ease_io(ft))
        p.z=start.z+(end.z-start.z)*min(ft*1.6,1)**2+abs(math.sin(ft*math.pi*2))*0.15*(1-ft)
        tan=Vector((0.9,0,0.25)).normalized()
        return p,tan,(1,1,1)
    # levels 1..4 travel full tube with different speed/squash
    speeds={1:0.92,2:0.80,3:0.94,4:0.86}   # fraction of level spent travelling
    squash={1:0.82,2:0.70,3:0.52,4:0.34}   # radial scale at bends
    stretch={1:1.12,2:1.28,3:1.55,4:1.35}
    travel=speeds[level]
    if t<0.08:  # drop in from above entry
        p0,tan=path_at(0.0)
        p=p0+Vector((0,0,0.85*(1-ease_io(t/0.08))))
        return p,tan,(1,1,1)
    if t<travel:
        tt=(t-0.08)/(travel-0.08)
        # ease with slow-down at bends (u near 0.33, 0.66)
        u=tt - 0.05*math.sin(tt*math.pi*2)*(0.4+0.15*level)
        u=max(0.0,min(1.0,u))
        p,tan=path_at(u)
        bend=math.exp(-((u-0.33)/0.13)**2)+math.exp(-((u-0.66)/0.13)**2)
        bend=min(bend,1.0)
        radial=1-(1-squash[level])*bend
        length=1+(stretch[level]-1)*bend
        if level==4:  # liquid: progressively flattens
            radial*=1+0.35*u; length*=1-0.45*u
        return p,tan,(radial,radial,length)
    # exit: drop into hole / spread
    ft=(t-travel)/(1-travel)
    p_end,tan=path_at(1.0)
    if level==4:  # liquid puddle spreads on pedestal around hole
        p=p_end.lerp(Vector((0.30,0,0.14)),ease_io(ft))
        s=1+2.2*ease_io(ft)
        return p,Vector((0,0,1)),(s,s,0.40-0.16*ease_io(ft))
    p=p_end+Vector((0.25*ease_io(ft),0,-0.55*ft*ft))
    squash_land=1-0.25*math.sin(min(ft*1.4,1)*math.pi)
    return p,Vector((0.2,0,1)).normalized(),(2-squash_land,2-squash_land,squash_land*0.8)

for level in range(5):
    for lf in range(LEVEL_FRAMES):
        frame=level*LEVEL_FRAMES+lf+1
        t=lf/(LEVEL_FRAMES-1)
        pos,tan,scale=level_pose(level,t)
        root.location=pos
        root.rotation_mode='QUATERNION'
        root.rotation_quaternion=Vector((0,0,1)).rotation_difference(tan)
        root.scale=scale
        root.keyframe_insert("location",frame=frame)
        root.keyframe_insert("rotation_quaternion",frame=frame)
        root.keyframe_insert("scale",frame=frame)

# ---------- render settings (Cycles quality, optimised) ----------
scene.render.engine=ENGINE
scene.render.resolution_x=RES_X; scene.render.resolution_y=RES_Y
scene.render.resolution_percentage=100
scene.render.image_settings.file_format=FORMAT
if FORMAT=='JPEG': scene.render.image_settings.quality=95
scene.view_settings.view_transform='AgX'
if ENGINE=='CYCLES':
    scene.cycles.samples=SAMPLES
    scene.cycles.device='CPU'
    scene.cycles.use_denoising=True
    scene.cycles.use_adaptive_sampling=True
    scene.cycles.adaptive_threshold=0.01
    scene.cycles.max_bounces=6
    scene.cycles.diffuse_bounces=3
    scene.cycles.glossy_bounces=4
    scene.cycles.transmission_bounces=6
    scene.cycles.transparent_max_bounces=6
    scene.cycles.caustics_reflective=False
    scene.cycles.caustics_refractive=False
    scene.cycles.clamp_indirect=5.0
elif ENGINE=='BLENDER_EEVEE_NEXT':
    scene.eevee.taa_render_samples=SAMPLES
    try: scene.eevee.use_raytracing=True
    except Exception: pass

os.makedirs(OUT_DIR,exist_ok=True)
ext='jpg' if FORMAT=='JPEG' else 'png'
t0=time.time()
for frame in range(FRAME_START,FRAME_END+1):
    scene.frame_set(frame)
    scene.render.filepath=os.path.join(OUT_DIR,f"frame_{frame:04d}.{ext}")
    bpy.ops.render.render(write_still=True)
elapsed=time.time()-t0; n=FRAME_END-FRAME_START+1
print(f"RENDER_DONE engine={ENGINE} frames={n} res={RES_X}x{RES_Y} samples={SAMPLES} "
      f"render_seconds={elapsed:.2f} sec_per_frame={elapsed/n:.2f}")
