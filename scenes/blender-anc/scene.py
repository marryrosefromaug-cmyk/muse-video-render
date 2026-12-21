"""
Headphones ANC — original engineering proof scene (Blender bpy, code only).
Locked engineering lane: one continuous scene, named-object camera punch-ins.
Portrait 540x960 proof (final lane 1080x1920), 24fps, frames 1-120 (5s).

Usage:
  blender -b -noaudio --python headphones_anc_scene.py -- \
      [ENGINE] [OUT_DIR] [FRAME_START] [FRAME_END] [RES_X] [RES_Y] [SAMPLES] [FORMAT]
  ENGINE: BLENDER_EEVEE_NEXT (default) or CYCLES
Frames render as PNG sequence frame_####.png in OUT_DIR.
"""
import bpy
import math
import os
import sys
import time

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ENGINE = argv[0] if len(argv) > 0 else "BLENDER_EEVEE_NEXT"
OUT_DIR = argv[1] if len(argv) > 1 else "/tmp/blender-anc-frames"
F_START = int(argv[2]) if len(argv) > 2 else 1
F_END = int(argv[3]) if len(argv) > 3 else 120
RES_X = int(argv[4]) if len(argv) > 4 else 540
RES_Y = int(argv[5]) if len(argv) > 5 else 960
SAMPLES = int(argv[6]) if len(argv) > 6 else 16
FORMAT = argv[7] if len(argv) > 7 else "PNG"
os.makedirs(OUT_DIR, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.frame_start, scene.frame_end = 1, 120
scene.render.fps = 24

# ---------- materials ----------
def mat(name, color, metallic=0.0, rough=0.4, emission=None, e_strength=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = rough
    if emission:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1)
        bsdf.inputs["Emission Strength"].default_value = e_strength
    return m

M_SHELL   = mat("Shell",   (0.19, 0.23, 0.34), metallic=0.35, rough=0.3)
M_CUSHION = mat("Cushion", (0.09, 0.09, 0.12), rough=0.9)
M_BAND    = mat("Band",    (0.15, 0.17, 0.24), metallic=0.5, rough=0.3)
M_DRIVER  = mat("Driver",  (0.75, 0.45, 0.12), metallic=0.85, rough=0.28)  # copper
M_CONE    = mat("Cone",    (0.12, 0.13, 0.18), metallic=0.2, rough=0.5)
M_MESH    = mat("Mesh",    (0.35, 0.38, 0.45), metallic=0.7, rough=0.45)
M_CHIP    = mat("Chip",    (0.02, 0.25, 0.12), rough=0.4,
                emission=(0.0, 0.9, 0.4), e_strength=0.35)
M_MIC     = mat("Mic",     (0.1, 0.1, 0.12), metallic=0.6, rough=0.3,
                emission=(1.0, 0.15, 0.1), e_strength=1.2)
M_NOISE   = mat("Noise",   (0.9, 0.12, 0.08), rough=0.4,
                emission=(1.0, 0.1, 0.05), e_strength=2.2)
M_ANTI    = mat("Anti",    (0.05, 0.7, 0.95), rough=0.4,
                emission=(0.05, 0.75, 1.0), e_strength=2.2)
M_FLAT    = mat("Flat",    (0.1, 0.95, 0.45), rough=0.4,
                emission=(0.1, 1.0, 0.45), e_strength=2.0)
M_FLOOR   = mat("Floor",   (0.025, 0.035, 0.065), rough=0.92)

# ---------- helpers ----------
def assign(obj, material):
    obj.data.materials.append(material)
    return obj

def smooth(obj):
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj

def key_loc(obj, frame, loc):
    obj.location = loc
    obj.keyframe_insert("location", frame=frame)

def key_scale(obj, frame, scale):
    obj.scale = scale
    obj.keyframe_insert("scale", frame=frame)

# ---------- world / floor ----------
world = bpy.data.worlds.new("World")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.02, 0.035, 0.085, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 1.5

bpy.ops.mesh.primitive_circle_add(vertices=48, radius=7.0, fill_type='NGON',
                                  location=(0, 0, -1.55))
assign(bpy.context.object, M_FLOOR)

# ---------- headphones ----------
# Headband: arc curve over the top in XZ plane, cup to cup
cu = bpy.data.curves.new("Band", 'CURVE')
cu.dimensions = '3D'
cu.bevel_depth = 0.145
cu.bevel_resolution = 4
sp = cu.splines.new('POLY')
npts = 33
sp.points.add(npts - 1)
for i in range(npts):
    a = math.pi * i / (npts - 1)          # 0..pi
    x = 1.55 * math.cos(a)
    z = -0.05 + 1.62 * math.sin(a)
    sp.points[i].co = (x, 0, z, 1)
band = bpy.data.objects.new("Band", cu)
scene.collection.objects.link(band)
cu.materials.append(M_BAND)
# padded inner band (slightly smaller arc, cushion material)
cu2 = bpy.data.curves.new("BandPad", 'CURVE')
cu2.dimensions = '3D'
cu2.bevel_depth = 0.11
cu2.bevel_resolution = 4
sp2 = cu2.splines.new('POLY')
sp2.points.add(npts - 1)
for i in range(npts):
    a = math.pi * (0.18 + 0.64 * i / (npts - 1))
    x = 1.42 * math.cos(a)
    z = -0.05 + 1.49 * math.sin(a)
    sp2.points[i].co = (x, 0, z, 1)
bandpad = bpy.data.objects.new("BandPad", cu2)
scene.collection.objects.link(bandpad)
cu2.materials.append(M_CUSHION)

def ear_cup(side):  # side = -1 left (assembled), +1 right (exploded)
    x = 1.55 * side
    parts = {}
    # outer shell: flattened sphere, axis along X
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=0.92,
                                         location=(x, 0, -0.55))
    shell = assign(smooth(bpy.context.object), M_SHELL)
    shell.scale = (0.42, 0.88, 1.05)
    parts['shell'] = shell
    bpy.ops.mesh.primitive_torus_add(major_radius=0.66, minor_radius=0.035,
                                     major_segments=40, minor_segments=8,
                                     location=(x + 0.34 * side, 0, -0.55),
                                     rotation=(0, math.radians(90), 0))
    ring = assign(smooth(bpy.context.object), M_ANTI)
    ring.scale = (1, 0.88, 1.05)
    parts['ring'] = ring
    # cushion torus facing inward
    bpy.ops.mesh.primitive_torus_add(major_radius=0.62, minor_radius=0.24,
                                     major_segments=32, minor_segments=12,
                                     location=(x - 0.38 * side, 0, -0.55),
                                     rotation=(0, math.radians(90), 0))
    cushion = assign(smooth(bpy.context.object), M_CUSHION)
    cushion.scale = (1, 0.9, 1.08)
    parts['cushion'] = cushion
    # driver: copper disc + cone
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.55, depth=0.14,
                                        location=(x - 0.1 * side, 0, -0.55),
                                        rotation=(0, math.radians(90), 0))
    driver = assign(smooth(bpy.context.object), M_DRIVER)
    parts['driver'] = driver
    bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=0.5, radius2=0.12,
                                    depth=0.34,
                                    location=(x - 0.32 * side, 0, -0.55),
                                    rotation=(0, math.radians(-90 * side), 0))
    cone = assign(smooth(bpy.context.object), M_CONE)
    parts['cone'] = cone
    # mesh disc
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.6, depth=0.04,
                                        location=(x - 0.52 * side, 0, -0.55),
                                        rotation=(0, math.radians(90), 0))
    mesh = assign(bpy.context.object, M_MESH)
    parts['mesh'] = mesh
    # yoke arm connecting band to cup
    bpy.ops.mesh.primitive_cube_add(size=1, location=(x, 0, 0.38))
    yoke = assign(bpy.context.object, M_BAND)
    yoke.scale = (0.1, 0.16, 0.34)
    parts['yoke'] = yoke
    return parts

left = ear_cup(-1)
right = ear_cup(1)

# ANC chip + mic on right cup (named objects for camera)
bpy.ops.mesh.primitive_cube_add(size=1, location=(1.78, 0.42, -0.15))
chip = assign(bpy.context.object, M_CHIP)
chip.scale = (0.05, 0.34, 0.34)
chip.rotation_euler = (0, 0, math.radians(18))

bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.13, depth=0.12,
                                    location=(1.95, -0.45, -0.95),
                                    rotation=(0, math.radians(90), 0))
mic = assign(smooth(bpy.context.object), M_MIC)

# Explode right cup layers outward (+X) frames 28 -> 55, hold, stay exploded
explode = {'shell': 0.85, 'ring': 0.85, 'driver': 0.45, 'cone': 0.18, 'mesh': -0.05,
           'cushion': -0.35}
for name, dx in explode.items():
    obj = right[name]
    base = tuple(obj.location)
    key_loc(obj, 1, base)
    key_loc(obj, 28, base)
    key_loc(obj, 55, (base[0] + dx, base[1], base[2]))
    key_loc(obj, 120, (base[0] + dx, base[1], base[2]))
# chip + mic ride with shell
for obj in (chip, mic):
    base = tuple(obj.location)
    key_loc(obj, 1, base)
    key_loc(obj, 28, base)
    key_loc(obj, 55, (base[0] + 0.85, base[1], base[2]))
    key_loc(obj, 120, (base[0] + 0.85, base[1], base[2]))

# driver pulse (anti-noise playing) frames 78-120: small X oscillation
drv = right['driver']
for f in range(78, 121, 6):
    off = 0.045 if (f // 6) % 2 == 0 else -0.045
    key_loc(drv, f, (1.45 + 0.45 + off, 0, -0.55))

# ---------- sound waves (sine ribbons as bevelled curves) ----------
def sine_wave(name, material, phase=0.0, amp=0.34, length=3.4, waves=3):
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '3D'
    cu.bevel_depth = 0.06
    cu.bevel_resolution = 3
    sp = cu.splines.new('POLY')
    n = 90
    sp.points.add(n - 1)
    for i in range(n):
        t = i / (n - 1)
        x = (t - 0.5) * length
        z = amp * math.sin(t * waves * 2 * math.pi + phase)
        sp.points[i].co = (x, 0, z, 1)
    ob = bpy.data.objects.new(name, cu)
    scene.collection.objects.link(ob)
    cu.materials.append(material)
    return ob

# incoming noise: red wave above right cup, travels in, flattens at the end
noise = sine_wave("NoiseWave", M_NOISE)
noise.rotation_euler = (0, math.radians(90), 0)  # length vertical, amp in X
key_loc(noise, 1, (2.35, -2.2, 1.5))
key_loc(noise, 40, (2.32, -2.2, 1.25))
key_loc(noise, 80, (2.32, -2.2, 1.1))
key_loc(noise, 120, (2.32, -2.2, 1.1))
key_scale(noise, 1, (1, 1, 1))
key_scale(noise, 82, (1, 1, 1))
key_scale(noise, 108, (1, 1, 0.06))   # amplitude -> flat (cancelled)
key_scale(noise, 120, (1, 1, 0.06))

# anti-noise: cyan wave, opposite phase, grows from driver then flattens too
anti = sine_wave("AntiWave", M_ANTI, phase=math.pi)
anti.rotation_euler = (0, math.radians(90), 0)
key_loc(anti, 1, (2.32, -2.2, 1.1))
key_loc(anti, 120, (2.32, -2.2, 1.1))
key_scale(anti, 1, (0.001, 0.001, 0.001))
key_scale(anti, 55, (0.001, 0.001, 0.001))
key_scale(anti, 80, (1, 1, 1))
key_scale(anti, 108, (1, 1, 0.06))
key_scale(anti, 120, (1, 1, 0.06))

# silence line: green flat bar appearing at payoff
bpy.ops.mesh.primitive_cube_add(size=1, location=(2.48, -2.2, 1.1))
flat = assign(bpy.context.object, M_FLAT)
flat.scale = (0.035, 0.035, 1.7)
key_scale(flat, 1, (0.001, 0.001, 0.001))
key_scale(flat, 100, (0.001, 0.001, 0.001))
key_scale(flat, 112, (0.035, 0.035, 1.7))
key_scale(flat, 120, (0.035, 0.035, 1.7))

# mic glow pulse while listening (frames 40-80)
mic_bsdf = M_MIC.node_tree.nodes["Principled BSDF"]
estr = mic_bsdf.inputs["Emission Strength"]
for f, v in [(1, 0.6), (40, 0.6), (52, 3.2), (64, 0.8), (76, 3.2), (90, 1.0),
             (120, 1.0)]:
    estr.default_value = v
    estr.keyframe_insert("default_value", frame=f)

# ---------- lights ----------
def light(ltype, loc, energy, color=(1, 1, 1), size=3.0):
    bpy.ops.object.light_add(type=ltype, location=loc)
    ob = bpy.context.object
    ob.data.energy = energy
    ob.data.color = color
    if ltype == 'AREA':
        ob.data.size = size
    return ob

key = light('AREA', (4.5, -6, 5), 2100, (1.0, 0.96, 0.9), size=5)
fill = light('AREA', (-6, -4, 1.5), 800, (0.75, 0.85, 1.0), size=5)
rim = light('POINT', (0, 4.5, 3.5), 380, (0.2, 0.75, 1.0))
for ob in (key, fill):
    con = ob.constraints.new('TRACK_TO')
    con.track_axis = 'TRACK_NEGATIVE_Z'
    con.up_axis = 'UP_Y'

target = bpy.data.objects.new("CamTarget", None)
scene.collection.objects.link(target)
for ob in (key, fill):
    ob.constraints["Track To"].target = target

# ---------- camera: named-object punch-ins, one continuous move ----------
bpy.ops.object.camera_add()
cam = bpy.context.object
cam.data.lens = 40
scene.camera = cam
con = cam.constraints.new('TRACK_TO')
con.target = target
con.track_axis = 'TRACK_NEGATIVE_Z'
con.up_axis = 'UP_Y'

# (frame, camera loc, target loc)
shots = [
    (1,   (3.2, -9.1, 1.55),  (0.3, 0, 0.1)),    # wide hero
    (28,  (3.0, -8.0, 1.3),  (0.5, 0, 0.0)),    # slow push, explode begins
    (55,  (5.4, -5.8, 0.6),  (2.05, 0, -0.45)),   # punch: DRIVER layers
    (70,  (5.8, -5.0, 0.0),  (2.8, -0.25, -0.7)),  # punch: MIC + CHIP
    (88,  (5.9, -6.8, 1.1),  (2.2, -0.4, 0.0)),   # waves meet
    (120, (3.7, -8.8, 1.65), (0.7, 0, 0.1)),    # pull back payoff
]
for f, cloc, tloc in shots:
    key_loc(cam, f, cloc)
    key_loc(target, f, tloc)

# ---------- render settings ----------
scene.render.engine = ENGINE
scene.render.resolution_x = RES_X
scene.render.resolution_y = RES_Y
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = FORMAT
if FORMAT == 'JPEG':
    scene.render.image_settings.quality = 92
scene.render.filepath = os.path.join(OUT_DIR, "frame_")
scene.render.use_file_extension = True
scene.view_settings.view_transform = 'Standard'
if ENGINE == 'CYCLES':
    scene.cycles.samples = SAMPLES
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.12
    scene.cycles.device = 'CPU'
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    scene.cycles.max_bounces = 2
    scene.cycles.diffuse_bounces = 1
    scene.cycles.glossy_bounces = 1
    scene.cycles.transmission_bounces = 0
    scene.cycles.volume_bounces = 0
    scene.cycles.caustics_reflective = False
    scene.cycles.caustics_refractive = False
    scene.render.use_persistent_data = True
elif ENGINE == 'BLENDER_EEVEE_NEXT':
    scene.eevee.taa_render_samples = SAMPLES
    scene.eevee.use_shadow = True

scene.frame_start, scene.frame_end = F_START, F_END
t0 = time.time()
bpy.ops.render.render(animation=True)
elapsed = time.time() - t0
n = F_END - F_START + 1
print(f"RENDER_DONE engine={ENGINE} frames={n} res={RES_X}x{RES_Y} "
      f"total={elapsed:.1f}s sec_per_frame={elapsed/n:.2f}")
