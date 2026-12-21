"""Original soft-capsule S-tube still gate: one scene, Eevee vs Cycles test frame.
Usage: blender -b --python capsule_stube_scene.py -- ENGINE OUT.png
ENGINE: BLENDER_EEVEE_NEXT | CYCLES. Same scene/camera/resolution both runs.
Tentative colours only (teal capsule not locked). No competitor assets/copy.
"""
import bpy, math, sys, time
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
# GitHub workflow contract: ENGINE OUT_DIR FRAME_START FRAME_END RES_X RES_Y SAMPLES FORMAT
ENGINE = argv[0] if argv else "BLENDER_EEVEE_NEXT"
OUT_DIR = argv[1] if len(argv) > 1 else "/tmp/capsule-still"
FRAME_START = int(argv[2]) if len(argv) > 2 else 1
FRAME_END = int(argv[3]) if len(argv) > 3 else FRAME_START
RES_X = int(argv[4]) if len(argv) > 4 else 1080
RES_Y = int(argv[5]) if len(argv) > 5 else 1920
SAMPLES = int(argv[6]) if len(argv) > 6 else 64
FORMAT = argv[7] if len(argv) > 7 else "PNG"

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# ---------- materials ----------
def principled(name, color, metallic=0.0, rough=0.35, transmission=0.0,
               ior=1.45, alpha=1.0, clearcoat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Roughness"].default_value = rough
    b.inputs["Alpha"].default_value = alpha
    if "Transmission Weight" in b.inputs:
        b.inputs["Transmission Weight"].default_value = transmission
    elif "Transmission" in b.inputs:
        b.inputs["Transmission"].default_value = transmission
    b.inputs["IOR"].default_value = ior
    if "Coat Weight" in b.inputs:
        b.inputs["Coat Weight"].default_value = clearcoat
        b.inputs["Coat Roughness"].default_value = 0.08
    return m

MAT_GLASS  = principled("GlassTube", (0.92, 0.98, 1.0), rough=0.04,
                        transmission=1.0, ior=1.45)
MAT_CHROME = principled("Chrome", (0.95, 0.97, 1.0), metallic=1.0, rough=0.06)
MAT_TEAL   = principled("TealCapsuleTentative", (0.0, 0.42, 0.40), rough=0.18,
                        clearcoat=1.0)
MAT_TEAL_L = principled("TealCapsuleLight", (0.35, 0.85, 0.78), rough=0.15,
                        clearcoat=1.0)
MAT_WOOD   = principled("PedestalWood", (0.50, 0.30, 0.13), rough=0.62)
MAT_WOOD_T = principled("PedestalTop", (0.66, 0.43, 0.20), rough=0.55)
MAT_DARK   = principled("HoleDark", (0.10, 0.06, 0.03), rough=0.9)
MAT_FLOOR  = principled("FloorPastel", (0.42, 0.65, 0.90), rough=0.85)
MAT_WHITE  = principled("LabelWhite", (0.04, 0.16, 0.32), rough=0.4)

def assign(obj, mat):
    obj.data.materials.append(mat)
    return obj

def smooth(obj):
    for p in obj.data.polygons:
        p.use_smooth = True

# ---------- world / floor ----------
world = bpy.data.worlds.new("World")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.38, 0.62, 0.90, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.35

bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, -1.55))
assign(bpy.context.object, MAT_FLOOR)

# backdrop wall far behind for soft gradient feel
bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 6, 4),
                                 rotation=(math.radians(90), 0, 0))
assign(bpy.context.object, MAT_FLOOR)

# ---------- pedestal ----------
bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=1.85, depth=1.5,
                                    location=(0, 0, -0.8))
ped = assign(bpy.context.object, MAT_WOOD); smooth(ped)
bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=1.86, depth=0.10,
                                    location=(0, 0, -0.02))
top = assign(bpy.context.object, MAT_WOOD_T); smooth(top)
# chrome rim ring on pedestal edge (chrome-shine test surface)
bpy.ops.mesh.primitive_torus_add(major_radius=1.85, minor_radius=0.045,
                                 major_segments=72, minor_segments=16,
                                 location=(0, 0, 0.03))
assign(bpy.context.object, MAT_CHROME); smooth(bpy.context.object)
# dark socket hole where tube exits
bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.34, depth=0.06,
                                    location=(0.55, 0, 0.045))
assign(bpy.context.object, MAT_DARK); smooth(bpy.context.object)

# ---------- glass S-tube (bezier with bevel) ----------
curve = bpy.data.curves.new("STubeCurve", 'CURVE')
curve.dimensions = '3D'
curve.bevel_depth = 0.40
curve.bevel_resolution = 8
curve.resolution_u = 24
spline = curve.splines.new('BEZIER')
pts = [(0.55, 0, 0.05), (-0.95, 0, 1.15), (0.95, 0, 2.45), (-0.45, 0, 3.75)]
spline.bezier_points.add(len(pts) - 1)
for bp, co in zip(spline.bezier_points, pts):
    bp.co = co
    bp.handle_left_type = bp.handle_right_type = 'AUTO'
tube = bpy.data.objects.new("GlassSTube", curve)
scene.collection.objects.link(tube)
assign(tube, MAT_GLASS)

# chrome collar rings at both tube ends, aligned to end tangents (approx)
def collar(loc, rot_z_deg):
    bpy.ops.mesh.primitive_torus_add(major_radius=0.42, minor_radius=0.07,
                                     major_segments=48, minor_segments=16,
                                     location=loc,
                                     rotation=(0, math.radians(rot_z_deg), 0))
    assign(bpy.context.object, MAT_CHROME); smooth(bpy.context.object)

collar((0.30, 0, 0.32), -35)      # bottom end
collar((-0.40, 0, 3.68), -40)    # top end

# ---------- soft teal capsule inside lower bend (squashed = soft look) ----------
# diagonal segment around (-0.35,0,1.55) heading up-right
cap_center = Vector((-0.30, 0, 1.62))
cap_dir = Vector((0.72, 0, 0.69)).normalized()   # along tube there
quat = Vector((0, 0, 1)).rotation_difference(cap_dir)
R, L = 0.30, 0.78  # radius, cylinder length; squashed radially below
bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=R, depth=L,
                                    location=cap_center)
body = assign(bpy.context.object, MAT_TEAL); smooth(body)
body.rotation_mode = 'QUATERNION'; body.rotation_quaternion = quat
body.scale = (1.06, 0.88, 1.0)  # gentle squash
for sgn, mat in ((1, MAT_TEAL_L), (-1, MAT_TEAL)):
    c = cap_center + cap_dir * (sgn * L / 2)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=32,
                                         radius=R, location=c)
    cap = assign(bpy.context.object, mat); smooth(cap)
    cap.rotation_mode = 'QUATERNION'; cap.rotation_quaternion = quat
    cap.scale = (1.06, 0.88, 1.0)
# glossy highlight stripe along capsule
stripe_c = cap_center + Vector((-0.10, -0.24, 0.10))
bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.055, depth=L * 0.9,
                                    location=stripe_c)
stripe = assign(bpy.context.object, MAT_TEAL_L); smooth(stripe)
stripe.rotation_mode = 'QUATERNION'; stripe.rotation_quaternion = quat

# ---------- label ----------
bpy.ops.object.text_add(location=(0, -0.4, 4.85),
                        rotation=(math.radians(90), 0, 0))
label = bpy.context.object
label.data.body = "50% SOFT"
label.data.align_x = 'CENTER'
label.data.size = 0.62
label.data.extrude = 0.02
label.data.materials.append(MAT_WHITE)
label.visible_shadow = False

# ---------- lights ----------
bpy.ops.object.light_add(type='SUN', location=(4, -4, 8))
sun = bpy.context.object
sun.data.energy = 2.0
sun.rotation_euler = (math.radians(52), 0, math.radians(32))
bpy.ops.object.light_add(type='AREA', location=(-3.5, -5, 4.5))
area = bpy.context.object
area.data.energy = 300
area.data.size = 4
area.rotation_euler = (math.radians(70), 0, math.radians(-25))
bpy.ops.object.light_add(type='AREA', location=(3.5, 2.5, 5))
rim = bpy.context.object
rim.data.energy = 260
rim.data.size = 3
rim.rotation_euler = (math.radians(120), 0, math.radians(140))

# ---------- camera (locked same for both engines) ----------
bpy.ops.object.camera_add(location=(0, -10.5, 2.15),
                          rotation=(math.radians(88), 0, 0))
cam = bpy.context.object
cam.data.lens = 42
scene.camera = cam

# ---------- render settings ----------
scene.render.engine = ENGINE
scene.render.resolution_x = RES_X
scene.render.resolution_y = RES_Y
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = FORMAT
if FORMAT == 'JPEG':
    scene.render.image_settings.quality = 95
scene.view_settings.view_transform = 'AgX'
if ENGINE == 'CYCLES':
    scene.cycles.samples = SAMPLES
    scene.cycles.device = 'CPU'
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 12
    scene.cycles.transmission_bounces = 12
    scene.cycles.transparent_max_bounces = 12
elif ENGINE == 'BLENDER_EEVEE_NEXT':
    scene.eevee.taa_render_samples = SAMPLES
    try:
        scene.eevee.use_raytracing = True
    except Exception as e:
        print("EEVEE_RAYTRACING_UNAVAILABLE", e)

import os
os.makedirs(OUT_DIR, exist_ok=True)
ext = 'jpg' if FORMAT == 'JPEG' else 'png'
t0 = time.time()
for frame in range(FRAME_START, FRAME_END + 1):
    scene.frame_set(frame)
    scene.render.filepath = os.path.join(OUT_DIR, f"frame_{frame:04d}.{ext}")
    bpy.ops.render.render(write_still=True)
elapsed = time.time() - t0
n = FRAME_END - FRAME_START + 1
print(f"RENDER_DONE engine={ENGINE} frames={n} res={RES_X}x{RES_Y} "
      f"samples={SAMPLES} render_seconds={elapsed:.2f} "
      f"sec_per_frame={elapsed/n:.2f}")
