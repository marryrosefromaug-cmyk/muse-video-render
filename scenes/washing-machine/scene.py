"""
Washing Machine Spin Physics — 60s vertical engineering explainer (Blender bpy, code only).
Locked engineering lane: ONE continuous scene, zero hard cuts, camera punch-ins
arriving on the named object by its spoken word. Portrait 1080x1920 final, 24fps.
Captions are burned later at merge (NOT in scene); top ~18% kept clear via lens shift.
In-scene pill labels only: "≈400× GRAVITY" and RPM counter, shown only when the
narration reaches them. Numbers only from facts sheet (~400x gravity, 1,200 rpm).

Timing interface: reads timings.json beside this file:
  {"duration": float, "words": [{"w","start","end"}], "lines": [...]}
Camera cues + animation beats derive from cue-word timings. If timings.json is
missing, falls back to evenly-spaced line timings over 60s (warning printed).

Usage:
  blender -b -noaudio --python scene.py -- \
      [ENGINE] [OUT_DIR] [FRAME_START] [FRAME_END] [RES_X] [RES_Y] [SAMPLES] [FORMAT]
  ENGINE: BLENDER_EEVEE_NEXT (default) or CYCLES
Frames render as frame_####.<ext> in OUT_DIR. Prints CUE_MAP, SCENE_STATS, RENDER_DONE.
"""
import bpy
import json
import math
import os
import random
import sys
import time

random.seed(42)
FPS = 24
HERE = os.path.dirname(os.path.abspath(__file__))

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ENGINE = argv[0] if len(argv) > 0 else "BLENDER_EEVEE_NEXT"
OUT_DIR = argv[1] if len(argv) > 1 else "/tmp/washing-machine-frames"
F_START = int(argv[2]) if len(argv) > 2 else 1
F_END = int(argv[3]) if len(argv) > 3 else 1440
RES_X = int(argv[4]) if len(argv) > 4 else 1080
RES_Y = int(argv[5]) if len(argv) > 5 else 1920
SAMPLES = int(argv[6]) if len(argv) > 6 else 16
FORMAT = argv[7] if len(argv) > 7 else "PNG"
os.makedirs(OUT_DIR, exist_ok=True)

# ---------------------------------------------------------------- script/timings
SCRIPT_LINES = [
    "Your washing machine doesn't squeeze water out. At full spin, it pins clothes with about four hundred times gravity.",
    "Inside, a steel drum full of holes spins inside a sealed outer tub that never turns.",
    "Slowly, lifters carry wet clothes up, then gravity drops them back through soapy water.",
    "That repeated lift and drop pushes detergent through every fibre and loosens the dirt.",
    "But spin is different. The motor drives the drum toward twelve hundred revolutions a minute.",
    "Faster and faster, clothes stop tumbling and plaster flat against the drum wall.",
    "The wall forces them around a circle, but water in the fabric wants to travel straight.",
    "Wherever a hole opens, water escapes straight through the drum and into the tub.",
    "A pump carries it away, while springs, dampers and concrete stop the machine walking.",
    "So spin does not dry by heat. It turns laundry into a centrifuge, and physics throws the water out.",
]
LINE_WORD_COUNTS = [len(l.split()) for l in SCRIPT_LINES]  # 19,16,14,14,15,13,16,14,14,19 = 154


def norm(w):
    return w.lower().strip(".,!?;:'\"")


def load_timings():
    path = os.path.join(HERE, "timings.json")
    if os.path.exists(path):
        with open(path) as fh:
            data = json.load(fh)
        words = [{"w": norm(x["w"]), "start": float(x["start"]), "end": float(x["end"])}
                 for x in data["words"]]
        duration = float(data.get("duration") or (words[-1]["end"] + 0.6))
        print(f"TIMINGS loaded {path}: {len(words)} words, duration={duration:.2f}s")
        return duration, words
    print("WARNING: timings.json missing beside scene.py — "
          "falling back to evenly-spaced line timings over 60s")
    duration, words = 60.0, []
    per_line = duration / len(SCRIPT_LINES)
    for li, line in enumerate(SCRIPT_LINES):
        ws = line.split()
        for wi, w in enumerate(ws):
            s = li * per_line + wi * per_line / len(ws)
            words.append({"w": norm(w), "start": s, "end": s + per_line / len(ws)})
    return duration, words


DURATION, WORDS = load_timings()
TOTAL_FRAMES = int(round(DURATION * FPS))

# line start times from cumulative word counts (robust to lines-field schema)
LINE_START = []
if len(WORDS) == sum(LINE_WORD_COUNTS):
    idx = 0
    for c in LINE_WORD_COUNTS:
        LINE_START.append(WORDS[idx]["start"])
        idx += c
else:  # unexpected word count: even split of duration
    LINE_START = [DURATION * i / len(SCRIPT_LINES) for i in range(len(SCRIPT_LINES))]
L = LINE_START + [DURATION]  # L[0..9] line starts, L[10] = end


def cue(word, after=0.0, occurrence=1):
    """Start time of the n-th occurrence of `word` at/after `after` seconds."""
    seen = 0
    for x in WORDS:
        if x["w"] == word and x["start"] >= after - 1e-6:
            seen += 1
            if seen == occurrence:
                return x["start"]
    return after  # fallback: beat fires at window start rather than crashing


CUES = {
    "spin":       cue("spin"),
    "gravity":    cue("gravity"),
    "drum":       cue("drum", after=L[1]),
    "tub":        cue("tub", after=L[1]),
    "lifters":    cue("lifters", after=L[2]),
    "drops":      cue("drops", after=L[2]),
    "detergent":  cue("detergent", after=L[3]),
    "fibre":      cue("fibre", after=L[3]),
    "motor":      cue("motor", after=L[4]),
    "twelve":     cue("twelve", after=L[4]),
    "plaster":    cue("plaster", after=L[5]),
    "straight":   cue("straight", after=L[6]),
    "hole":       cue("hole", after=L[7]),
    "escapes":    cue("escapes", after=L[7]),
    "pump":       cue("pump", after=L[8]),
    "springs":    cue("springs", after=L[8]),
    "dampers":    cue("dampers", after=L[8]),
    "concrete":   cue("concrete", after=L[8]),
    "centrifuge": cue("centrifuge", after=L[9]),
    "throws":     cue("throws", after=L[9]),
}
print("CUE_MAP " + json.dumps({k: round(v, 2) for k, v in CUES.items()}))
print(f"LINE_STARTS {[round(x, 2) for x in LINE_START]} duration={DURATION:.2f} frames={TOTAL_FRAMES}")


def fr(t):
    """Seconds -> frame number (1-based)."""
    return max(1, int(round(t * FPS)) + 1)


def clamp01(x):
    return max(0.0, min(1.0, x))


def smoothstep(a, b, x):
    u = clamp01((x - a) / (b - a)) if b > a else (1.0 if x >= b else 0.0)
    return u * u * (3 - 2 * u)


def piecewise(points, t):
    """Smoothstep-interpolated value through (time, value) keypoints."""
    if t <= points[0][0]:
        return points[0][1]
    for (t0, v0), (t1, v1) in zip(points, points[1:]):
        if t <= t1:
            u = smoothstep(t0, t1, t)
            return v0 + (v1 - v0) * u
    return points[-1][1]


# ------------------------------------------------- drum speed profile (visual, readable)
# rad/s: hook fast spin -> decay in line 2 -> slow tumble lines 3-4 ->
# ramp from "motor" (counter hits 1,200 at "twelve", visual speed lags on
# purpose so clothes finish plastering on the word "plaster") -> hold payoff.
OMEGA_PTS = [
    (0.0, 9.5), (L[1], 9.5), (L[2] - 0.4, 2.0), (L[2], 1.9), (L[4], 1.9),
    (CUES["motor"], 2.4), (CUES["twelve"], 6.8), (CUES["plaster"], 9.5),
    (DURATION - 0.8, 9.5), (DURATION, 8.6),
]


def omega(t):
    w = piecewise(OMEGA_PTS, t)
    if L[2] <= t <= L[4]:  # tumble speed pulsing
        w *= 1.0 + 0.22 * math.sin(2 * math.pi * (t - L[2]) / 3.4)
    return w


# integrate drum angle theta(t) at frame resolution (4 substeps/frame)
THETA = [0.0] * (TOTAL_FRAMES + 2)
_acc = 0.0
for f in range(1, TOTAL_FRAMES + 2):
    t = (f - 1) / FPS
    for s in range(4):
        _acc += omega(t + s / (4 * FPS)) / (4 * FPS)
    THETA[f] = _acc


def theta_at(t):
    f = clamp01(t / DURATION) * TOTAL_FRAMES + 1
    f0 = int(f)
    return THETA[f0] + (THETA[min(f0 + 1, TOTAL_FRAMES + 1)] - THETA[f0]) * (f - f0)


def plaster_amount(t, offset=0.0):
    """0 = tumbling loose, 1 = plastered flat on drum wall (from drum speed)."""
    return smoothstep(5.6 + offset, 9.2 + offset, omega(t))


# ---------------------------------------------------------------- scene reset
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.frame_start, scene.frame_end = 1, TOTAL_FRAMES
scene.render.fps = FPS

# layout constants (metres-ish diagram scale; front of machine faces -Y)
DRUM_C = (0.0, 0.05, 1.78)     # drum centre
R_DRUM = 0.80
R_TUB = 0.96
DRUM_FRONT_Y = -0.52
DRUM_BACK_Y = 0.62

# ---------------------------------------------------------------- materials
def mat(name, color, metallic=0.0, rough=0.4, emission=None, e_strength=0.0, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Alpha"].default_value = alpha
    if emission:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1)
        bsdf.inputs["Emission Strength"].default_value = e_strength
    if alpha < 1.0 and hasattr(m, "surface_render_method"):
        m.surface_render_method = 'BLENDED'
    return m


def bsdf_of(m):
    return m.node_tree.nodes["Principled BSDF"]


def key_input(m, input_name, t, value):
    inp = bsdf_of(m).inputs[input_name]
    inp.default_value = value
    inp.keyframe_insert("default_value", frame=fr(t))


# colour locks: water cyan/blue, detergent light green, force orange,
# drum shiny steel, gravity label red accent. Emission <= ~1.0 pure colours
# (higher washes to peach in Standard view transform — ANC lesson).
M_CAB_SIDE  = mat("CabSide",  (0.68, 0.72, 0.78), metallic=0.15, rough=0.32)
M_CAB_FRONT = mat("CabFront", (0.72, 0.75, 0.81), metallic=0.15, rough=0.30)
M_CAB_TOP   = mat("CabTop",   (0.64, 0.68, 0.74), metallic=0.20, rough=0.28)
M_PANEL     = mat("Panel",    (0.16, 0.19, 0.26), metallic=0.4, rough=0.35)
M_CHROME    = mat("Chrome",   (0.75, 0.78, 0.82), metallic=1.0, rough=0.16)
M_DARKMETAL = mat("DarkMetal",(0.22, 0.24, 0.28), metallic=0.85, rough=0.38)
M_GLASS     = mat("Glass",    (0.45, 0.65, 0.85), metallic=0.0, rough=0.14, alpha=0.10)
M_TUB       = mat("Tub",      (0.45, 0.62, 0.78), metallic=0.1, rough=0.25,
                  emission=(0.05, 0.55, 0.95), e_strength=0.0, alpha=0.34)
M_LIFTER    = mat("Lifter",   (0.55, 0.65, 0.75), metallic=0.2, rough=0.4,
                  emission=(0.1, 0.6, 0.95), e_strength=0.0)
M_WATER     = mat("Water",    (0.04, 0.38, 0.80), rough=0.08,
                  emission=(0.02, 0.30, 0.85), e_strength=0.12, alpha=0.66)
M_DROP      = mat("Droplet",  (0.15, 0.60, 1.00), rough=0.05,
                  emission=(0.05, 0.5, 1.0), e_strength=0.55)
M_BUBBLE    = mat("Bubble",   (0.85, 0.95, 1.00), rough=0.05,
                  emission=(0.4, 0.75, 1.0), e_strength=0.25, alpha=0.55)
M_FOAM      = mat("Foam",     (0.92, 0.97, 1.00), rough=0.6, alpha=0.85)
M_DETERGENT = mat("Detergent",(0.35, 0.95, 0.45), rough=0.3,
                  emission=(0.15, 0.95, 0.3), e_strength=0.8)
M_DIRT      = mat("Dirt",     (0.42, 0.28, 0.14), rough=0.9)
M_FORCE     = mat("Force",    (0.98, 0.45, 0.05), rough=0.4,
                  emission=(1.0, 0.42, 0.02), e_strength=0.95)
M_COPPER    = mat("Copper",   (0.72, 0.38, 0.14), metallic=0.9, rough=0.3,
                  emission=(0.95, 0.4, 0.05), e_strength=0.0)
M_PCB       = mat("PCB",      (0.03, 0.32, 0.14), rough=0.45,
                  emission=(0.0, 0.7, 0.3), e_strength=0.18)
M_CHIP      = mat("Chip",     (0.05, 0.05, 0.07), rough=0.4)
M_LED_C     = mat("LedCyan",  (0.1, 0.8, 1.0), emission=(0.05, 0.8, 1.0), e_strength=1.0)
M_LED_G     = mat("LedGreen", (0.2, 1.0, 0.4), emission=(0.1, 1.0, 0.35), e_strength=1.0)
M_LED_R     = mat("LedRed",   (1.0, 0.1, 0.05), emission=(1.0, 0.08, 0.03), e_strength=1.0)
M_CONCRETE  = mat("Concrete", (0.48, 0.48, 0.50), rough=0.95,
                  emission=(0.95, 0.55, 0.1), e_strength=0.0)
M_SPRING    = mat("Spring",   (0.65, 0.68, 0.72), metallic=0.9, rough=0.3,
                  emission=(0.95, 0.55, 0.1), e_strength=0.0)
M_DAMPER    = mat("Damper",   (0.15, 0.35, 0.55), metallic=0.5, rough=0.4,
                  emission=(0.95, 0.55, 0.1), e_strength=0.0)
M_PUMP      = mat("Pump",     (0.20, 0.45, 0.70), metallic=0.3, rough=0.35,
                  emission=(0.05, 0.6, 1.0), e_strength=0.0)
M_HOSE      = mat("Hose",     (0.30, 0.33, 0.38), rough=0.7)
M_RUBBER    = mat("Rubber",   (0.08, 0.08, 0.10), rough=0.9)
M_PILL      = mat("Pill",     (0.03, 0.05, 0.12), metallic=0.2, rough=0.35, alpha=0.92)
M_TEXT_W    = mat("TextWhite",(1, 1, 1), emission=(1, 1, 1), e_strength=0.85)
M_TEXT_R    = mat("TextRed",  (1, 0.12, 0.06), emission=(1, 0.08, 0.03), e_strength=0.95)
M_TEXT_C    = mat("TextCyan", (0.3, 0.85, 1), emission=(0.1, 0.8, 1), e_strength=0.9)
M_WINDOW    = mat("Window",   (0.55, 0.72, 0.92), emission=(0.45, 0.65, 0.95), e_strength=0.55)
M_COUNTER   = mat("Counter",  (0.35, 0.28, 0.22), rough=0.5)
M_BOTTLE    = mat("Bottle",   (0.25, 0.75, 0.40), rough=0.35)
M_TOWEL_A   = mat("TowelA",   (0.90, 0.88, 0.82), rough=0.95)
M_TOWEL_B   = mat("TowelB",   (0.35, 0.60, 0.85), rough=0.95)

CLOTH_COLORS = [
    (0.78, 0.10, 0.14), (0.10, 0.25, 0.75), (0.92, 0.68, 0.10), (0.05, 0.60, 0.58),
    (0.92, 0.45, 0.62), (0.92, 0.92, 0.90), (0.92, 0.45, 0.08),
]
M_CLOTH = []
for i, c in enumerate(CLOTH_COLORS):
    m = mat(f"Cloth{i}", c, rough=0.92)
    bsdf = bsdf_of(m)
    if "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = 0.25
    M_CLOTH.append(m)


def _node(nt, type_, x, y):
    n = nt.nodes.new(type_)
    n.location = (x, y)
    return n


def _math(nt, op, x, y, a=None, b=None):
    n = _node(nt, 'ShaderNodeMath', x, y)
    n.operation = op
    if a is not None:
        nt.links.new(a, n.inputs[0])
    if b is not None:
        if hasattr(b, "name") or str(type(b)).find("Socket") >= 0:
            nt.links.new(b, n.inputs[1])
        else:
            n.inputs[1].default_value = b
    return n.outputs[0]


def drum_steel_material():
    """Shiny steel with texture-based perforation dots (no boolean holes):
    dark dot grid from UV + bump + cyan hole-glow uniform for the hole beat."""
    m = bpy.data.materials.new("DrumSteel")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = bsdf_of(m)
    bsdf.inputs["Metallic"].default_value = 0.92
    bsdf.inputs["Roughness"].default_value = 0.30
    if "Anisotropic" in bsdf.inputs:
        bsdf.inputs["Anisotropic"].default_value = 0.5
    tc = _node(nt, 'ShaderNodeTexCoord', -900, 0)
    sep = _node(nt, 'ShaderNodeSeparateXYZ', -720, 0)
    nt.links.new(tc.outputs["UV"], sep.inputs[0])
    # grid coords: 72 around x 13 along depth
    gu = _math(nt, 'MULTIPLY', -560, 120, sep.outputs[0], 72.0)
    gv = _math(nt, 'MULTIPLY', -560, -40, sep.outputs[1], 13.0)
    fu = _math(nt, 'SUBTRACT', -400, 120, _math(nt, 'FRACT', -480, 120, gu), 0.5)
    fv = _math(nt, 'SUBTRACT', -400, -40, _math(nt, 'FRACT', -480, -40, gv), 0.5)
    d2 = _math(nt, 'ADD', -240, 40,
               _math(nt, 'MULTIPLY', -320, 120, fu, fu),
               _math(nt, 'MULTIPLY', -320, -40, fv, fv))
    dist = _math(nt, 'SQRT', -160, 40, d2)
    # hole mask: 1 inside dot
    mask = _math(nt, 'SUBTRACT', -40, 40, None, None)
    ramp = _node(nt, 'ShaderNodeValToRGB', -80, 160)
    ramp.color_ramp.elements[0].position = 0.16
    ramp.color_ramp.elements[0].color = (1, 1, 1, 1)
    ramp.color_ramp.elements[1].position = 0.30
    ramp.color_ramp.elements[1].color = (0, 0, 0, 1)
    nt.links.new(dist, ramp.inputs[0])
    mask_out = ramp.outputs["Color"]
    mix = _node(nt, 'ShaderNodeMixRGB', 140, 220)
    mix.inputs[1].default_value = (0.62, 0.66, 0.72, 1)   # steel
    mix.inputs[2].default_value = (0.015, 0.02, 0.035, 1)  # hole darkness
    nt.links.new(mask_out, mix.inputs[0])
    nt.links.new(mix.outputs[0], bsdf.inputs["Base Color"])
    bump = _node(nt, 'ShaderNodeBump', 140, -60)
    bump.inputs["Strength"].default_value = 0.55
    bump.inputs["Distance"].default_value = 0.012
    inv = _math(nt, 'SUBTRACT', -40, -160, None, None)
    inv_node = nt.nodes[-1]
    inv_node.inputs[0].default_value = 1.0
    nt.links.new(mask_out, inv_node.inputs[1])
    nt.links.new(inv, bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    # hole glow: emission cyan * mask * uniform value (keyframed)
    glow = _node(nt, 'ShaderNodeValue', -80, -320)
    glow.name = "HoleGlow"
    glow.outputs[0].default_value = 0.0
    bsdf.inputs["Emission Color"].default_value = (0.05, 0.55, 1.0, 1)
    estr = _math(nt, 'MULTIPLY', 140, -320, mask_out, glow.outputs[0])
    nt.links.new(estr, bsdf.inputs["Emission Strength"])
    return m, glow


M_DRUM, HOLE_GLOW = drum_steel_material()


def tiled_material(name, base, line, rough, repeat):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = bsdf_of(m)
    bsdf.inputs["Roughness"].default_value = rough
    tc = _node(nt, 'ShaderNodeTexCoord', -700, 0)
    mapping = _node(nt, 'ShaderNodeMapping', -540, 0)
    mapping.inputs["Scale"].default_value = (*repeat, 1)
    nt.links.new(tc.outputs["UV"], mapping.inputs[0])
    brick = _node(nt, 'ShaderNodeTexBrick', -340, 0)
    brick.inputs["Color1"].default_value = (*base, 1)
    brick.inputs["Color2"].default_value = (*(c * 0.92 for c in base), 1)
    brick.inputs["Mortar"].default_value = (*line, 1)
    brick.inputs["Scale"].default_value = 1.0
    brick.inputs["Mortar Size"].default_value = 0.012
    brick.inputs["Brick Width"].default_value = 0.5
    brick.inputs["Row Height"].default_value = 0.25
    nt.links.new(mapping.outputs[0], brick.inputs[0])
    nt.links.new(brick.outputs["Color"], bsdf.inputs["Base Color"])
    bump = _node(nt, 'ShaderNodeBump', -120, -220)
    bump.inputs["Strength"].default_value = 0.25
    bump.inputs["Distance"].default_value = 0.01
    nt.links.new(brick.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m


M_WALL = tiled_material("WallTiles", (0.23, 0.34, 0.47), (0.15, 0.23, 0.33), 0.35, (5, 3))
M_FLOOR = tiled_material("FloorTiles", (0.155, 0.19, 0.27), (0.09, 0.11, 0.16), 0.18, (6, 6))


def weave_material():
    m = bpy.data.materials.new("FibreWeave")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = bsdf_of(m)
    bsdf.inputs["Roughness"].default_value = 0.95
    tc = _node(nt, 'ShaderNodeTexCoord', -700, 0)
    mapping = _node(nt, 'ShaderNodeMapping', -540, 0)
    mapping.inputs["Scale"].default_value = (46, 46, 1)
    nt.links.new(tc.outputs["UV"], mapping.inputs[0])
    chk = _node(nt, 'ShaderNodeTexChecker', -340, 0)
    chk.inputs["Color1"].default_value = (0.62, 0.17, 0.19, 1)
    chk.inputs["Color2"].default_value = (0.76, 0.36, 0.29, 1)
    chk.inputs["Scale"].default_value = 1.0
    nt.links.new(mapping.outputs[0], chk.inputs[0])
    nt.links.new(chk.outputs["Color"], bsdf.inputs["Base Color"])
    bump = _node(nt, 'ShaderNodeBump', -120, -220)
    bump.inputs["Strength"].default_value = 0.8
    bump.inputs["Distance"].default_value = 0.02
    nt.links.new(chk.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m


M_WEAVE = weave_material()

# ---------------------------------------------------------------- helpers
def assign(obj, material):
    if material:
        obj.data.materials.append(material)
    return obj


def smooth(obj):
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def empty(name, loc=(0, 0, 0), parent=None):
    ob = bpy.data.objects.new(name, None)
    scene.collection.objects.link(ob)
    ob.location = loc
    if parent:
        ob.parent = parent
    return ob


def box(name, loc, scale, material, rot=(0, 0, 0), parent=None, bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    ob = assign(bpy.context.object, material)
    ob.name = name
    ob.scale = scale
    if bevel > 0:
        mod = ob.modifiers.new("bev", 'BEVEL')
        mod.width = bevel
        mod.segments = 3
    if parent:
        ob.parent = parent
        ob.matrix_parent_inverse = parent.matrix_world.inverted()
    return ob


def cyl(name, loc, radius, depth, material, rot=(math.radians(90), 0, 0),
        verts=40, parent=None, cap='NGON', do_smooth=True):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth,
                                        end_fill_type=cap, location=loc, rotation=rot)
    ob = assign(bpy.context.object, material)
    ob.name = name
    if do_smooth:
        for p in ob.data.polygons:  # smooth sides only, caps stay flat
            p.use_smooth = abs(p.normal.z) < 0.5
    if parent:
        ob.parent = parent
        ob.matrix_parent_inverse = parent.matrix_world.inverted()
    return ob


def sphere(name, loc, radius, material, scale=(1, 1, 1), parent=None, sub=2):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=sub, radius=radius, location=loc)
    ob = assign(smooth(bpy.context.object), material)
    ob.name = name
    ob.scale = scale
    if parent:
        ob.parent = parent
        ob.matrix_parent_inverse = parent.matrix_world.inverted()
    return ob


def torus(name, loc, major, minor, material, rot=(math.radians(90), 0, 0), parent=None):
    bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor,
                                     major_segments=56, minor_segments=12,
                                     location=loc, rotation=rot)
    ob = assign(smooth(bpy.context.object), material)
    ob.name = name
    if parent:
        ob.parent = parent
        ob.matrix_parent_inverse = parent.matrix_world.inverted()
    return ob


def curve_obj(name, points, bevel, material, parent=None, spline='POLY'):
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '3D'
    cu.bevel_depth = bevel
    cu.bevel_resolution = 3
    cu.resolution_u = 24
    sp = cu.splines.new(spline)
    if spline == 'BEZIER':
        sp.bezier_points.add(len(points) - 1)
        for bp, co in zip(sp.bezier_points, points):
            bp.co = co
            bp.handle_left_type = bp.handle_right_type = 'AUTO'
    else:
        sp.points.add(len(points) - 1)
        for p, co in zip(sp.points, points):
            p.co = (*co, 1)
    ob = bpy.data.objects.new(name, cu)
    scene.collection.objects.link(ob)
    if material:
        cu.materials.append(material)
    if parent:
        bpy.context.view_layer.update()
        ob.parent = parent
        ob.matrix_parent_inverse = parent.matrix_world.inverted()
    return ob


def mesh_obj(name, verts, faces, material, parent=None, do_smooth=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    if material:
        me.materials.append(material)
    if do_smooth:
        smooth(ob)
    if parent:
        bpy.context.view_layer.update()
        ob.parent = parent
        ob.matrix_parent_inverse = parent.matrix_world.inverted()
    return ob


def annulus_segment(name, r_in, r_out, a0, a1, y0, y1, material, parent=None, seg=28):
    """Curved block (counterweight) in X-Z plane around drum centre, extruded in Y."""
    verts, faces = [], []
    for y in (y0, y1):
        for r in (r_in, r_out):
            for i in range(seg + 1):
                a = a0 + (a1 - a0) * i / seg
                verts.append((r * math.cos(a), y, DRUM_C[2] + r * math.sin(a)))
    ring = seg + 1
    # index blocks: [y0r_in, y0r_out, y1r_in, y1r_out] each `ring` verts
    def quad(b1, b2, flip=False):
        for i in range(seg):
            q = (b1 + i, b1 + i + 1, b2 + i + 1, b2 + i)
            faces.append(q[::-1] if flip else q)
    quad(0, 2 * ring, True)        # inner wall
    quad(ring, 3 * ring)           # outer wall
    quad(0, ring)                  # front annulus face
    quad(2 * ring, 3 * ring, True)  # back annulus face
    # end caps
    faces.append((0, ring, 3 * ring, 2 * ring))
    faces.append((seg, 2 * ring + seg, 3 * ring + seg, ring + seg))
    return mesh_obj(name, verts, faces, material, parent=parent, do_smooth=True)


def pool_mesh(name, radius, level_z, y0, y1, material, parent=None, seg=36):
    """Water pool: circular segment below level_z (relative to drum centre z), extruded in Y."""
    dz = max(-radius + 0.02, min(radius - 0.02, level_z))
    half = math.acos(dz / radius)          # angle from +Z axis
    a0, a1 = -math.pi / 2 - (math.pi - half) + math.pi, 0  # placeholder, computed below
    # angles (from +X axis) where circle crosses level: sin(a)=dz/r
    a_cross = math.asin(dz / radius)
    a_start, a_end = math.pi - a_cross, 2 * math.pi + a_cross  # through bottom (3pi/2)
    verts, faces = [], []
    for y in (y0, y1):
        for i in range(seg + 1):
            a = a_start + (a_end - a_start) * i / seg
            verts.append((radius * math.cos(a), y, DRUM_C[2] + radius * math.sin(a)))
    ring = seg + 1
    for i in range(seg):  # curved wall
        faces.append((i, i + 1, ring + i + 1, ring + i))
    faces.append(tuple(range(ring - 1, -1, -1)))          # front cap
    faces.append(tuple(range(ring, 2 * ring)))            # back cap
    faces.append((0, ring, 2 * ring - 1, seg))            # flat top surface
    return mesh_obj(name, verts, faces, material, parent=parent)


# ---- animation baking (layered-action fcurves, Blender 4.5 API) ----
_ACTIONS = {}


def _channelbag(obj):
    key = obj.name
    if key in _ACTIONS:
        return _ACTIONS[key]
    if obj.animation_data and obj.animation_data.action:
        act = obj.animation_data.action
        slot = obj.animation_data.action_slot
        strip = act.layers[0].strips[0]
        ch = strip.channelbag(slot, ensure=True)
        _ACTIONS[key] = ch
        return ch
    act = bpy.data.actions.new(f"Bake_{key}")
    layer = act.layers.new("L")
    strip = layer.strips.new(type='KEYFRAME')
    slot = act.slots.new(id_type='OBJECT', name=obj.name)
    ch = strip.channelbag(slot, ensure=True)
    obj.animation_data_create()
    obj.animation_data.action = act
    obj.animation_data.action_slot = slot
    _ACTIONS[key] = ch
    return ch


def bake(obj, path, frames, values):
    """values: list of tuples (or scalars) aligned with frames."""
    if values and not isinstance(values[0], (tuple, list)):
        values = [(v,) for v in values]
    ch = _channelbag(obj)
    dim = len(values[0])
    for idx in range(dim):
        fc = ch.fcurves.new(path, index=idx)
        fc.keyframe_points.add(len(frames))
        flat = []
        for f, v in zip(frames, values):
            flat += [float(f), float(v[idx])]
        fc.keyframe_points.foreach_set("co", flat)
        for kp in fc.keyframe_points:
            kp.interpolation = 'BEZIER'
            kp.handle_left_type = kp.handle_right_type = 'AUTO_CLAMPED'
        fc.update()


def bake_fn(obj, path, fn, step=2, t0=0.0, t1=None):
    """Sample fn(t)->tuple over time and bake."""
    t1 = DURATION if t1 is None else t1
    frames, values = [], []
    f = fr(t0)
    while f <= fr(t1):
        frames.append(f)
        values.append(fn((f - 1) / FPS))
        f += step
    if frames[-1] != fr(t1):
        frames.append(fr(t1))
        values.append(fn(t1))
    bake(obj, path, frames, values)


def key_sparse(obj, path, pairs):
    """pairs: [(time, tuple)] via keyframe_insert (sparse beats)."""
    for t, v in pairs:
        setattr(obj, path, v)
        obj.keyframe_insert(path, frame=fr(t))


def pulse_emission(material, t_on, peak=0.55, hold=1.2, ramp=0.35):
    key_input(material, "Emission Strength", max(0.0, t_on - ramp), 0.0)
    key_input(material, "Emission Strength", t_on + 0.1, peak)
    key_input(material, "Emission Strength", t_on + hold, peak)
    key_input(material, "Emission Strength", t_on + hold + ramp, 0.0)

M_STEEL = mat("SteelPlain", (0.60, 0.64, 0.70), metallic=0.9, rough=0.35)
M_TUBSOLID = mat("TubSolid", (0.50, 0.60, 0.70), metallic=0.2, rough=0.4, alpha=0.88)


def tube_between(name, p1, p2, radius, material, parent=None, verts=20):
    from mathutils import Vector
    a, b = Vector(p1), Vector(p2)
    mid = (a + b) / 2
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius,
                                        depth=(b - a).length, location=mid)
    ob = assign(smooth(bpy.context.object), material)
    ob.name = name
    ob.rotation_mode = 'QUATERNION'
    ob.rotation_quaternion = (b - a).normalized().to_track_quat('Z', 'Y')
    if parent:
        bpy.context.view_layer.update()
        ob.parent = parent
        ob.matrix_parent_inverse = parent.matrix_world.inverted()
    return ob


def no_shadow(ob):
    if hasattr(ob, "visible_shadow"):
        ob.visible_shadow = False
    return ob


# ---------------------------------------------------------------- room (light hint)
world = bpy.data.worlds.new("World")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.025, 0.04, 0.075, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.55

bpy.ops.mesh.primitive_plane_add(size=2, location=(0, 0.5, 0))
floor = assign(bpy.context.object, M_FLOOR)
floor.name = "Floor"
floor.scale = (9, 7, 1)

bpy.ops.mesh.primitive_plane_add(size=2, location=(0, 3.1, 4.2),
                                 rotation=(math.radians(90), 0, 0))
wall = assign(bpy.context.object, M_WALL)
wall.name = "Wall"
wall.scale = (11, 5.0, 1)

# window glow on back-left wall + frame
bpy.ops.mesh.primitive_plane_add(size=2, location=(-3.15, 3.04, 3.35),
                                 rotation=(math.radians(90), 0, 0))
win = assign(bpy.context.object, M_WINDOW)
win.name = "Window"
win.scale = (0.95, 1.25, 1)
for dx in (-0.98, 0.0, 0.98):
    box("WinBarV", (-3.15 + dx, 3.0, 3.35), (0.07, 0.06, 2.56), M_PANEL)
for dz in (-1.28, 0.0, 1.28):
    box("WinBarH", (-3.15, 3.0, 3.35 + dz), (2.02, 0.06, 0.07), M_PANEL)

# counter + detergent bottle (no text) + folded towels, right side
box("Counter", (2.85, 0.65, 0.46), (2.0, 1.6, 0.92), M_COUNTER, bevel=0.03)
box("CounterTop", (2.85, 0.65, 0.96), (2.16, 1.76, 0.08), M_TOWEL_A, bevel=0.02)
cyl("Bottle", (2.35, 0.25, 1.30), 0.17, 0.58, M_BOTTLE, rot=(0, 0, 0), verts=28)
cyl("BottleCap", (2.35, 0.25, 1.65), 0.09, 0.13, M_PANEL, rot=(0, 0, 0), verts=20)
box("BottleLabel", (2.35, 0.075, 1.30), (0.24, 0.02, 0.34), M_TOWEL_A)  # blank label, no text
for i, (m_t, dz) in enumerate([(M_TOWEL_A, 0), (M_TOWEL_B, 0.17), (M_TOWEL_A, 0.34)]):
    box(f"Towel{i}", (3.30, 0.85, 1.09 + dz), (0.78, 0.62, 0.16), m_t, bevel=0.06)

# laundry basket with coloured clothes, left foreground
basket = cyl("Basket", (-2.55, -0.55, 0.36), 0.56, 0.72, M_TOWEL_B, rot=(0, 0, 0),
             verts=36, cap='NOTHING')
torus("BasketRim", (-2.55, -0.55, 0.72), 0.56, 0.035, M_TOWEL_B, rot=(0, 0, 0))
for i in range(4):
    a = i * 1.7
    sphere(f"BasketCloth{i}", (-2.55 + 0.24 * math.cos(a), -0.55 + 0.24 * math.sin(a), 0.74),
           0.27, M_CLOTH[i % len(M_CLOTH)], scale=(1.1, 1.0, 0.62), sub=2)

# dust motes drifting in window light
motes = empty("DustMotes")
M_MOTE = mat("Mote", (0.9, 0.95, 1.0), emission=(0.8, 0.9, 1.0), e_strength=0.35, alpha=0.5)
_mote_objs = []
for i in range(24):
    _mote_objs.append(sphere(f"Mote{i}", (random.uniform(-2.6, 1.2),
                                          random.uniform(-2.2, 1.4),
                                          random.uniform(0.5, 3.6)),
                             random.uniform(0.012, 0.026), M_MOTE, sub=1))
bpy.ops.object.select_all(action='DESELECT')
for _o in _mote_objs:
    _o.select_set(True)
bpy.context.view_layer.objects.active = _mote_objs[0]
bpy.ops.object.join()
_mote_objs[0].name = "DustMotesMesh"
bpy.context.view_layer.update()
_mote_objs[0].parent = motes
_mote_objs[0].matrix_parent_inverse = motes.matrix_world.inverted()
bake_fn(motes, "location",
        lambda t: (0.10 * math.sin(t * 0.23), 0.05 * math.sin(t * 0.17 + 1),
                   0.07 * math.sin(t * 0.19 + 2)), step=12)

# ---------------------------------------------------------------- cabinet (ghostable)
cabinet = empty("Cabinet")
bpy.context.view_layer.update()
for sx in (-1, 1):
    no_shadow(box("CabSide", (1.12 * sx, 0.05, 1.69), (0.05, 1.94, 3.26),
                  M_CAB_SIDE, parent=cabinet))
no_shadow(box("CabTop", (0, 0.05, 3.32), (2.29, 1.99, 0.06), M_CAB_TOP, parent=cabinet))
box("Plinth", (0, 0.05, 0.13), (2.24, 1.90, 0.14), M_PANEL, parent=cabinet)
for sx in (-1, 1):
    for sy in (-0.72, 0.78):
        cyl("Foot", (0.95 * sx, sy, 0.05), 0.09, 0.11, M_RUBBER, rot=(0, 0, 0),
            verts=20, parent=cabinet)
# front frame around door opening
no_shadow(box("FrontL", (-1.005, -0.92, 1.78), (0.23, 0.06, 2.20), M_CAB_FRONT, parent=cabinet))
no_shadow(box("FrontR", (1.005, -0.92, 1.78), (0.23, 0.06, 2.20), M_CAB_FRONT, parent=cabinet))
no_shadow(box("FrontTop", (0, -0.92, 2.83), (2.24, 0.06, 0.30), M_CAB_FRONT, parent=cabinet))
no_shadow(box("FrontBot", (0, -0.92, 0.49), (2.24, 0.06, 0.82), M_CAB_FRONT, parent=cabinet))
torus("DoorAperture", (0, -0.92, DRUM_C[2]), 0.88, 0.065, M_CAB_FRONT, parent=cabinet)
# back frame edges (open back, diagram style)
for sx in (-1, 1):
    box("BackEdge", (1.12 * sx, 1.02, 1.69), (0.06, 0.06, 3.26), M_CAB_SIDE, parent=cabinet)
box("BackEdgeTop", (0, 1.02, 3.30), (2.29, 0.06, 0.06), M_CAB_SIDE, parent=cabinet)

# control strip (stays solid: machine identity) — dial, display bars, drawer, buttons
box("ControlStrip", (0, -0.93, 3.15), (2.24, 0.09, 0.34), M_PANEL, parent=cabinet)
cyl("Dial", (0.80, -1.00, 3.15), 0.135, 0.08, M_CHROME, verts=36, parent=cabinet)
sphere("DialMark", (0.80, -1.05, 3.26), 0.028, M_LED_C, parent=cabinet, sub=1)
box("Display", (-0.48, -0.985, 3.15), (0.72, 0.03, 0.20), M_CHIP, parent=cabinet)
for i in range(5):  # glowing level bars, deliberately not digits/text
    box(f"DispBar{i}", (-0.72 + i * 0.12, -1.005, 3.15), (0.075, 0.015, 0.10 + i * 0.018),
        M_LED_C, parent=cabinet)
for i in range(3):
    cyl(f"Button{i}", (0.18 + i * 0.17, -0.99, 3.15), 0.045, 0.04, M_DARKMETAL,
        verts=20, parent=cabinet)
box("Drawer", (-0.62, -0.96, 2.83), (0.68, 0.03, 0.24), M_CAB_FRONT, parent=cabinet)
box("DrawerGroove", (-0.62, -0.98, 2.76), (0.56, 0.02, 0.035), M_PANEL, parent=cabinet)

for _m in (M_CAB_SIDE, M_CAB_FRONT, M_CAB_TOP):
    if hasattr(_m, "surface_render_method"):
        _m.surface_render_method = 'BLENDED'
# cabinet ghost timeline: solid hook -> ghost from line 2 -> half-solid payoff
for m_cab, ghost_a in [(M_CAB_SIDE, 0.15), (M_CAB_FRONT, 0.10), (M_CAB_TOP, 0.15)]:
    key_input(m_cab, "Alpha", 0.0, 1.0)
    key_input(m_cab, "Alpha", L[1], 1.0)
    key_input(m_cab, "Alpha", CUES["drum"] + 0.5, ghost_a)
    key_input(m_cab, "Alpha", CUES["centrifuge"], ghost_a)
    key_input(m_cab, "Alpha", DURATION - 0.4, 0.5)

# control board inside top (visible once cabinet ghosts)
board = empty("ControlBoard", parent=cabinet)
bpy.context.view_layer.update()
box("PCB", (-0.30, -0.68, 3.08), (1.05, 0.04, 0.30), M_PCB, parent=board)
for i, (cx, cz, s) in enumerate([(-0.62, 3.10, 0.20), (-0.30, 3.04, 0.15),
                                 (0.02, 3.12, 0.17), (-0.45, 2.99, 0.11)]):
    box(f"BoardChip{i}", (cx, -0.72, cz), (s, 0.05, s * 0.8), M_CHIP, parent=board)
for i in range(5):
    cyl(f"Cap{i}", (-0.72 + i * 0.19, -0.73, 3.20), 0.035, 0.07, M_DARKMETAL,
        verts=14, parent=board)
for i, m_led in enumerate([M_LED_C, M_LED_G, M_LED_C, M_LED_R, M_LED_G, M_LED_C]):
    sphere(f"BoardLed{i}", (-0.70 + i * 0.16, -0.715, 2.97), 0.023, m_led,
           parent=board, sub=1)
curve_obj("RibbonCable", [(0.18, -0.66, 3.05), (0.55, -0.2, 2.9), (0.62, 0.5, 2.55),
                          (0.35, 0.92, 2.15)], 0.017,
          mat("Ribbon", (0.10, 0.55, 0.65), emission=(0.05, 0.5, 0.65), e_strength=0.35),
          parent=board, spline='BEZIER')

# ---------------------------------------------------------------- door (hinged, glass)
hinge = empty("DoorHinge", (-0.88, -0.94, DRUM_C[2]))
bpy.context.view_layer.update()
torus("DoorRing", (0, -0.94, DRUM_C[2]), 0.84, 0.085, M_CHROME, parent=hinge)
no_shadow(cyl("DoorGlass", (0, -0.94, DRUM_C[2]), 0.80, 0.035, M_GLASS,
              verts=56, parent=hinge))
torus("DoorInnerRing", (0, -0.90, DRUM_C[2]), 0.66, 0.04, M_DARKMETAL, parent=hinge)
box("DoorHandle", (0.87, -0.99, DRUM_C[2]), (0.08, 0.10, 0.44), M_PANEL, parent=hinge)
key_sparse(hinge, "rotation_euler", [
    (0.0, (0, 0, 0)), (L[1] + 0.15, (0, 0, 0)),
    (CUES["drum"] + 0.95, (0, 0, -1.92)),           # swings open as cabinet ghosts
    (CUES["centrifuge"] - 0.2, (0, 0, -1.92)),
    (min(DURATION - 0.3, CUES["centrifuge"] + 0.9), (0, 0, 0)),  # closes for payoff
])

# ---------------------------------------------------------------- tub assembly (static, vibrates)
tub_group = empty("TubAssembly")
bpy.context.view_layer.update()
no_shadow(cyl("TubWall", (0, 0.06, DRUM_C[2]), R_TUB, 1.32, M_TUB,
              verts=64, cap='NOTHING', parent=tub_group))
no_shadow(cyl("TubBack", (0, 0.72, DRUM_C[2]), R_TUB, 0.06, M_TUB,
              verts=64, parent=tub_group))
torus("TubFrontRing", (0, -0.60, DRUM_C[2]), R_TUB, 0.07, M_TUBSOLID, parent=tub_group)
torus("Bellows", (0, -0.70, DRUM_C[2]), 0.85, 0.105, M_RUBBER, parent=tub_group)
pulse_emission(M_TUB, CUES["tub"], peak=0.38, hold=1.6)

# concrete counterweights (top arc + bottom block)
annulus_segment("CounterweightTop", 0.97, 1.13, math.radians(32), math.radians(148),
                -0.52, -0.28, M_CONCRETE, parent=tub_group)
box("CounterweightBot", (0, -0.42, 0.64), (0.98, 0.38, 0.26), M_CONCRETE,
    parent=tub_group, bevel=0.04)
pulse_emission(M_CONCRETE, CUES["concrete"], peak=0.5, hold=1.4)

# springs (helix curves, tub top -> cabinet top) + dampers (bottom)
springs = []
for sx in (-1, 1):
    p_bot = (0.60 * sx, 0.05, 2.64)
    p_top = (0.84 * sx, 0.05, 3.24)
    pts = []
    turns, n = 9, 90
    for i in range(n + 1):
        s = i / n
        cx = p_bot[0] + (p_top[0] - p_bot[0]) * s
        cz = p_bot[2] + (p_top[2] - p_bot[2]) * s
        a = s * turns * 2 * math.pi
        pts.append((cx + 0.055 * math.cos(a), 0.05 + 0.055 * math.sin(a), cz))
    springs.append(curve_obj(f"Spring{sx}", pts, 0.02, M_SPRING, parent=tub_group))
    sphere(f"SpringMount{sx}", p_bot, 0.06, M_DARKMETAL, parent=tub_group, sub=1)
pulse_emission(M_SPRING, CUES["springs"], peak=0.6, hold=1.4)

for sx in (-1, 1):
    tube_between(f"DamperBody{sx}", (0.96 * sx, 0.0, 0.20), (0.87 * sx, 0.0, 0.62),
                 0.078, M_DAMPER, parent=tub_group)
    tube_between(f"DamperRod{sx}", (0.87 * sx, 0.0, 0.62), (0.80 * sx, 0.0, 0.96),
                 0.036, M_CHROME, parent=tub_group)
    sphere(f"DamperMount{sx}", (0.80 * sx, 0.0, 0.96), 0.065, M_DARKMETAL,
           parent=tub_group, sub=1)
pulse_emission(M_DAMPER, CUES["dampers"], peak=0.6, hold=1.4)

# motor at back (direct-drive disc + copper windings + shaft)
cyl("MotorStator", (0, 0.86, DRUM_C[2]), 0.45, 0.08, M_PANEL, verts=48, parent=tub_group)
torus("MotorCopper", (0, 0.92, DRUM_C[2]), 0.31, 0.095, M_COPPER, parent=tub_group)
cyl("MotorBody", (0, 1.04, DRUM_C[2]), 0.40, 0.26, M_DARKMETAL, verts=48, parent=tub_group)
for i in range(10):
    a = i * 2 * math.pi / 10
    box(f"MotorFin{i}", (0.42 * math.cos(a), 1.04, DRUM_C[2] + 0.42 * math.sin(a)),
        (0.05, 0.24, 0.10), M_DARKMETAL, rot=(0, math.pi / 2 - a, 0), parent=tub_group)
cyl("MotorCap", (0, 1.20, DRUM_C[2]), 0.24, 0.08, M_PANEL, verts=36, parent=tub_group)
cyl("Shaft", (0, 0.74, DRUM_C[2]), 0.07, 0.34, M_CHROME, verts=24, parent=tub_group)
pulse_emission(M_COPPER, CUES["motor"], peak=0.55, hold=1.8)

# drain pump bottom-right + hoses + water stream (appears on "pump")
cyl("PumpBody", (0.68, -0.56, 0.40), 0.21, 0.26, M_PUMP, verts=36, parent=tub_group)
cyl("PumpFilter", (0.68, -0.72, 0.40), 0.115, 0.07, M_PANEL, verts=28, parent=tub_group)
sphere("PumpHub", (0.68, -0.77, 0.40), 0.05, M_CHROME, parent=tub_group, sub=1)
curve_obj("InletHose", [(0.30, -0.25, 0.86), (0.48, -0.42, 0.66), (0.62, -0.52, 0.56)],
          0.078, M_HOSE, parent=tub_group, spline='BEZIER')
curve_obj("DrainHose", [(0.84, -0.52, 0.46), (1.06, 0.05, 0.36), (1.02, 0.85, 0.62),
                        (0.98, 1.30, 1.05)], 0.058, M_HOSE, parent=tub_group, spline='BEZIER')
M_STREAM = mat("PumpStream", (0.10, 0.55, 0.95), rough=0.1,
               emission=(0.05, 0.5, 1.0), e_strength=0.5, alpha=0.0)
curve_obj("PumpStream", [(0.30, -0.25, 0.86), (0.48, -0.42, 0.66), (0.64, -0.54, 0.50),
                         (0.84, -0.52, 0.46), (1.06, 0.05, 0.36), (1.02, 0.85, 0.62)],
          0.036, M_STREAM, parent=tub_group, spline='BEZIER')
key_input(M_STREAM, "Alpha", CUES["pump"] - 0.15, 0.0)
key_input(M_STREAM, "Alpha", CUES["pump"] + 0.25, 0.85)
key_input(M_STREAM, "Alpha", DURATION - 0.6, 0.85)
key_input(M_STREAM, "Alpha", DURATION, 0.25)
pulse_emission(M_PUMP, CUES["pump"], peak=0.6, hold=1.6)

# tub vibration: tiny shake growing with speed, damped (machine does not walk)
def tub_shake(t):
    amp = 0.004 + 0.010 * smoothstep(5.0, 9.5, omega(t))
    if L[8] <= t <= L[9]:
        amp *= 1.5
    return (amp * math.sin(2 * math.pi * 6.3 * t), 0.0,
            amp * 0.7 * math.sin(2 * math.pi * 6.3 * t + 1.3))
bake_fn(tub_group, "location", tub_shake, step=2)
bake_fn(cabinet, "location",
        lambda t: (0.35 * tub_shake(t)[0], 0.0, 0.3 * tub_shake(t)[2]), step=2)

# ---------------------------------------------------------------- drum (rotating)
drum = empty("Drum", DRUM_C)
bpy.context.view_layer.update()
wall_ob = cyl("DrumWall", DRUM_C, R_DRUM, DRUM_BACK_Y - DRUM_FRONT_Y, M_DRUM,
              verts=96, cap='NOTHING', parent=drum)
cyl("DrumBack", (0, 0.58, DRUM_C[2]), R_DRUM, 0.06, M_STEEL, verts=64, parent=drum)
torus("DrumMouthRim", (0, DRUM_FRONT_Y, DRUM_C[2]), R_DRUM, 0.045, M_CHROME, parent=drum)
torus("DrumBackRim", (0, DRUM_BACK_Y, DRUM_C[2]), R_DRUM, 0.04, M_STEEL, parent=drum)
cyl("DrumHub", (0, 0.50, DRUM_C[2]), 0.17, 0.16, M_DARKMETAL, verts=32, parent=drum)
for i in range(3):  # back spokes
    box(f"DrumSpoke{i}", (0, 0.53, DRUM_C[2]), (1.48, 0.045, 0.11), M_STEEL,
        rot=(0, i * math.pi / 3, 0), parent=drum)
for i in range(3):  # lifters (paddles) inside wall
    a = i * 2 * math.pi / 3 + 0.5
    px, pz = 0.685 * math.cos(a), DRUM_C[2] + 0.685 * math.sin(a)
    box(f"Lifter{i}", (px, 0.05, pz), (0.17, 1.0, 0.21), M_LIFTER,
        rot=(0, math.pi / 2 - a, 0), parent=drum)
    cyl(f"LifterTop{i}", (0.60 * math.cos(a), 0.05, DRUM_C[2] + 0.60 * math.sin(a)),
        0.075, 1.0, M_LIFTER, verts=20, parent=drum)
pulse_emission(M_LIFTER, CUES["lifters"], peak=0.5, hold=1.8)
# hole glow on "hole opens / escapes" + brief hook shimmer
for t_g, v_g in [(0.0, 0.25), (L[1], 0.25), (L[1] + 0.6, 0.0),
                 (CUES["hole"] - 0.2, 0.0), (CUES["hole"] + 0.15, 0.85),
                 (CUES["escapes"] + 1.4, 0.85), (L[8] + 0.4, 0.15),
                 (CUES["centrifuge"], 0.15), (DURATION, 0.4)]:
    HOLE_GLOW.outputs[0].default_value = v_g
    HOLE_GLOW.outputs[0].keyframe_insert("default_value", frame=fr(t_g))
bake_fn(drum, "rotation_euler", lambda t: (0.0, theta_at(t), 0.0), step=1)

# ---------------------------------------------------------------- pill labels (Anton)
FONT = None
_font_path = os.path.join(HERE, "Anton-Regular.ttf")
if os.path.exists(_font_path):
    FONT = bpy.data.fonts.load(_font_path)
else:
    print("WARNING: Anton-Regular.ttf missing beside scene.py — default font for labels")


def make_text(name, body, size, material, loc, parent):
    bpy.ops.object.text_add(location=loc, rotation=(math.radians(90), 0, 0))
    ob = bpy.context.object
    ob.name = name
    ob.data.body = body
    ob.data.size = size
    ob.data.align_x = 'CENTER'
    ob.data.align_y = 'CENTER'
    ob.data.extrude = 0.012
    if FONT:
        ob.data.font = FONT
    ob.data.materials.append(material)
    bpy.context.view_layer.update()
    ob.parent = parent
    ob.matrix_parent_inverse = parent.matrix_world.inverted()
    return ob


def make_pill(name, pos, width, height):
    grp = empty(name, pos)
    bpy.context.view_layer.update()
    back = box(name + "Back", pos, (width, 0.055, height), M_PILL, parent=grp, bevel=0.16)
    no_shadow(back)
    return grp


def pill_pop(grp, t_in, t_out):
    key_sparse(grp, "scale", [
        (0.0, (0.001, 0.001, 0.001)), (max(0.0, t_in - 0.06), (0.001, 0.001, 0.001)),
        (t_in + 0.20, (1.13, 1.13, 1.13)), (t_in + 0.36, (1.0, 1.0, 1.0)),
        (t_out, (1.0, 1.0, 1.0)), (t_out + 0.32, (0.001, 0.001, 0.001)),
        (DURATION, (0.001, 0.001, 0.001)),
    ])


# gravity money-shot label: pops on the word "gravity", red accent bar
grav_pill = make_pill("GravityPill", (0.28, -1.50, 1.20), 1.00, 0.32)
make_text("GravityText", "≈400× GRAVITY", 0.145, M_TEXT_W, (0.28, -1.56, 1.238), grav_pill)
box("GravityRedBar", (0.28, -1.545, 1.115), (0.84, 0.02, 0.04),
    mat("GravRed", (1, 0.03, 0.01), emission=(1, 0.02, 0.005), e_strength=0.85),
    parent=grav_pill)
pill_pop(grav_pill, CUES["gravity"], L[1] + 1.1)

# RPM counter pill: counts up during ramp, settles on 1,200 exactly at "twelve"
rpm_pill = make_pill("RpmPill", (0.28, -1.50, 1.20), 0.98, 0.32)
rpm_texts = []
for label in ["0 RPM", "300 RPM", "600 RPM", "900 RPM", "1,200 RPM"]:
    rpm_texts.append(make_text(f"Rpm_{label}", label, 0.182,
                               M_TEXT_C if label != "1,200 RPM" else M_TEXT_W,
                               (0.28, -1.56, 1.20), rpm_pill))
pill_pop(rpm_pill, CUES["motor"], CUES["plaster"] + 0.7)
_ramp0, _ramp1 = CUES["motor"] + 0.25, CUES["twelve"]
for i, txt in enumerate(rpm_texts):
    t_show = _ramp0 + (_ramp1 - _ramp0) * i / (len(rpm_texts) - 1) if i else _ramp0
    t_hide = (_ramp0 + (_ramp1 - _ramp0) * (i + 1) / (len(rpm_texts) - 1)
              if i < len(rpm_texts) - 1 else CUES["plaster"] + 1.0)
    key_sparse(txt, "scale", [
        (0.0, (0.001, 0.001, 0.001)), (max(0.0, t_show - 0.03), (0.001, 0.001, 0.001)),
        (t_show + 0.03, (1, 1, 1)), (t_hide - 0.03, (1, 1, 1)),
        (t_hide + 0.03, (0.001, 0.001, 0.001)), (DURATION, (0.001, 0.001, 0.001)),
    ])

# ---------------------------------------------------------------- clothes
CLOTH_Y = [-0.28, 0.18, -0.05, 0.34, -0.38, 0.02, 0.26]
CLOTH_SIZE = [1.18, 1.05, 0.95, 1.0, 0.9, 1.08, 0.92]


def cloth_state(i, t):
    """Position/rotation/scale of cloth i: tumble <-> plastered blend by drum speed."""
    p = plaster_amount(t, offset=(i % 3 - 1) * 0.35)
    # plastered: flat on wall, rotating with drum
    a_p = i * 2 * math.pi / 7 + 0.4 - theta_at(t)
    pos_p = (0.615 * math.cos(a_p), CLOTH_Y[i], DRUM_C[2] + 0.615 * math.sin(a_p))
    rot_p = math.pi / 2 - a_p
    # tumbling: lifters carry up the left side, then gravity drop through water
    period = 3.5 + 0.22 * (i % 3)
    u = (t / period + i * 0.37) % 1.0
    squash = 1.0
    if u < 0.60:
        a = math.radians(252 - 134 * smoothstep(0, 1, u / 0.60))
        pos_t = (0.56 * math.cos(a), CLOTH_Y[i] + 0.05 * math.sin(t * 1.3 + i),
                 DRUM_C[2] + 0.56 * math.sin(a))
    else:
        v = (u - 0.60) / 0.40
        a1, a2 = math.radians(118), math.radians(252)
        x1, z1 = 0.56 * math.cos(a1), DRUM_C[2] + 0.56 * math.sin(a1)
        x2, z2 = 0.56 * math.cos(a2), DRUM_C[2] + 0.56 * math.sin(a2)
        pos_t = (x1 + (x2 - x1) * smoothstep(0, 1, v), CLOTH_Y[i],
                 z1 + (z2 - z1) * (v ** 1.7) + 0.08 * math.sin(v * math.pi) * (1 - v))
        if v > 0.9:
            squash = 0.72 + 0.28 * (v - 0.9) / 0.1
    pos = tuple(pos_t[k] + (pos_p[k] - pos_t[k]) * p for k in range(3))
    rot_t = i * 1.3 + t * (0.55 + 0.1 * (i % 3))
    d_rot = (rot_p - rot_t + math.pi) % (2 * math.pi) - math.pi
    rot_y = rot_t + d_rot * p
    wob = (1 - p) * 0.35
    rot = (wob * math.sin(t * 1.7 + i * 2.0), rot_y, wob * math.cos(t * 1.4 + i))
    s = CLOTH_SIZE[i]
    scale_t = (1.05 * s, 0.72 * s, 0.92 * s * squash)
    scale_p = (1.18 * s, 0.98 * s, 0.36 * s)
    scale = tuple(scale_t[k] + (scale_p[k] - scale_t[k]) * p for k in range(3))
    return pos, rot, scale


clothes = []
for i in range(7):
    ob = sphere(f"Cloth{i}", (0, CLOTH_Y[i], DRUM_C[2]), 0.24, M_CLOTH[i], sub=2)
    # crumple vertices deterministically for fabric look
    for v in ob.data.vertices:
        n = 1.0 + 0.24 * math.sin(v.co.x * 23 + i * 7) * math.cos(v.co.y * 19 + i * 3) + 0.10 * math.sin(v.co.z * 31 + i)
        v.co = v.co * n
    clothes.append(ob)
    bake_fn(ob, "location", lambda t, i=i: cloth_state(i, t)[0], step=2)
    bake_fn(ob, "rotation_euler", lambda t, i=i: cloth_state(i, t)[1], step=2)
    bake_fn(ob, "scale", lambda t, i=i: cloth_state(i, t)[2], step=2)

# ---------------------------------------------------------------- water pools + foam
def make_pool(name, radius, level0, y0, y1):
    from mathutils import Matrix
    ob = pool_mesh(name, radius, level0, y0, y1, M_WATER)
    ob.data.transform(Matrix.Translation((0, 0, -DRUM_C[2])))
    ob.location = (0, 0, DRUM_C[2])
    no_shadow(ob)
    return ob


def pool_bake(ob, radius, level0, level_fn):
    depth0 = level0 + radius
    chord0 = math.sqrt(max(0.01, radius ** 2 - level0 ** 2))

    def scale_fn(t):
        lvl = level_fn(t)
        s_z = max(0.04, (lvl + radius) / depth0)
        chord = math.sqrt(max(0.01, radius ** 2 - lvl ** 2))
        return (chord / chord0, 1.0, s_z)

    def loc_fn(t):
        s_z = scale_fn(t)[2]
        return (0.0, 0.0, DRUM_C[2] - radius + radius * s_z)
    bake_fn(ob, "scale", scale_fn, step=4)
    bake_fn(ob, "location", loc_fn, step=4)


drum_level = lambda t: piecewise([
    (0.0, -0.68), (L[1], -0.68), (L[2], -0.40), (L[4], -0.40),
    (CUES["plaster"], -0.67), (CUES["hole"], -0.70), (DURATION, -0.72)], t)
tub_level = lambda t: piecewise([
    (0.0, -0.66), (L[2], -0.54), (L[4], -0.54), (CUES["hole"], -0.46),
    (CUES["pump"] + 0.4, -0.46), (CUES["centrifuge"], -0.78), (DURATION, -0.80)], t)
pool_bake(make_pool("DrumWater", 0.76, -0.34, -0.48, 0.55), 0.76, -0.34, drum_level)
pool_bake(make_pool("TubWater", 0.93, -0.52, -0.55, 0.65), 0.93, -0.52, tub_level)

foam = box("Foam", (0, 0.0, DRUM_C[2] - 0.33), (1.30, 0.95, 0.035), M_FOAM)
no_shadow(foam)
def foam_state(t):
    act = smoothstep(L[2] - 0.5, L[2] + 0.3, t) * (1 - smoothstep(L[4], CUES["twelve"], t))
    lvl = drum_level(t)
    chord = math.sqrt(max(0.01, 0.76 ** 2 - lvl ** 2))
    return act, lvl, chord
bake_fn(foam, "location",
        lambda t: (0.03 * math.sin(t * 0.9), 0.0, DRUM_C[2] + foam_state(t)[1] + 0.012),
        step=4)
bake_fn(foam, "scale",
        lambda t: (max(0.001, 2 * foam_state(t)[2] * foam_state(t)[0]),
                   max(0.001, 0.95 * foam_state(t)[0]), 0.035), step=4)

# soapy bubbles during tumble
bubbles = []
for i in range(28):
    bx, by = random.uniform(-0.52, 0.52), random.uniform(-0.42, 0.42)
    br = random.uniform(0.035, 0.085)
    ob = sphere(f"Bubble{i}", (bx, by, DRUM_C[2] - 0.3), br, M_BUBBLE, sub=1)
    no_shadow(ob)
    bubbles.append(ob)
    per, off = random.uniform(1.6, 2.8), random.random()

    def bub_loc(t, bx=bx, by=by, per=per, off=off):
        u = (t / per + off) % 1.0
        return (bx + 0.03 * math.sin(t * 2.1 + off * 9), by,
                DRUM_C[2] + drum_level(t) + 0.02 + 0.13 * u)

    def bub_scale(t, per=per, off=off):
        u = (t / per + off) % 1.0
        act = (smoothstep(L[2] - 0.6, L[2] + 0.4, t)
               * (1 - smoothstep(L[4] + 0.3, CUES["twelve"], t)))
        s = max(0.001, act * math.sin(u * math.pi) ** 0.6)
        return (s, s, s)
    bake_fn(ob, "location", bub_loc, step=4)
    bake_fn(ob, "scale", bub_scale, step=4)

# ---------------------------------------------------------------- droplets flung out
def droplet_state(i, t):
    a0 = i * 2.39996  # golden-angle spread
    y = -0.38 + 0.88 * ((i * 0.61803) % 1.0)
    period = 0.55 + 0.13 * ((i * 7) % 3)
    u = (t / period + i * 0.371) % 1.0
    act = smoothstep(7.0, 8.6, omega(t))
    a_rel = a0 - theta_at(max(0.0, t - u * period))
    if u < 0.38:  # straight radial flight through the holes
        v = u / 0.38
        r = 0.78 + 0.185 * (1 - (1 - v) ** 2)
        a = a_rel
        rot_y = math.pi / 2 - a
        stretch = 2.1
        s = act
    else:         # hits tub wall, slides down to the bottom
        v = (u - 0.38) / 0.62
        target = -math.pi / 2
        d = (target - a_rel + math.pi) % (2 * math.pi) - math.pi
        a = a_rel + d * (v ** 1.35)
        r = 0.925
        rot_y = math.pi - a
        stretch = 1.5
        s = act * (1 - 0.45 * v)
    pos = (r * math.cos(a), y, DRUM_C[2] + r * math.sin(a))
    return pos, (0.0, rot_y, 0.0), (max(0.001, 0.85 * s), max(0.001, 0.85 * s),
                                     max(0.001, stretch * s))


for i in range(36):
    ob = sphere(f"Droplet{i}", (0, 0, DRUM_C[2]), 0.043, M_DROP, sub=1)
    no_shadow(ob)
    bake_fn(ob, "location", lambda t, i=i: droplet_state(i, t)[0], step=3)
    bake_fn(ob, "rotation_euler", lambda t, i=i: droplet_state(i, t)[1], step=3)
    bake_fn(ob, "scale", lambda t, i=i: droplet_state(i, t)[2], step=3)

# ---------------------------------------------------------------- fibre macro callout (line 4)
FIBRE_C = (0.98, -1.30, 1.34)
fibre_grp = empty("FibreCallout", FIBRE_C)
bpy.context.view_layer.update()
cyl("FibreDisc", FIBRE_C, 0.44, 0.05, M_WEAVE, verts=48, parent=fibre_grp)
torus("FibreRing", (FIBRE_C[0], FIBRE_C[1] - 0.02, FIBRE_C[2]), 0.44, 0.045,
      mat("FibreRingMat", (0.05, 0.65, 0.70), metallic=0.4, rough=0.3,
          emission=(0.02, 0.6, 0.7), e_strength=0.45), parent=fibre_grp)
pill_pop(fibre_grp, CUES["detergent"] - 0.15, L[4] - 0.35)
M_LINK = mat("FibreLink", (0.2, 0.8, 0.9), emission=(0.1, 0.75, 0.95),
             e_strength=0.7, alpha=0.0)
curve_obj("FibreLinkLine", [(0.66, -1.12, 1.52), (0.48, -0.82, 1.78), (0.34, -0.56, 1.98)],
          0.014, M_LINK, spline='BEZIER')
key_input(M_LINK, "Alpha", CUES["detergent"] - 0.2, 0.0)
key_input(M_LINK, "Alpha", CUES["detergent"] + 0.2, 0.85)
key_input(M_LINK, "Alpha", L[4] - 0.35, 0.85)
key_input(M_LINK, "Alpha", L[4], 0.0)

fibre_window = lambda t: (smoothstep(CUES["detergent"] - 0.2, CUES["detergent"] + 0.25, t)
                          * (1 - smoothstep(L[4] - 0.4, L[4] - 0.05, t)))
for i in range(24):  # detergent particles spiralling into the weave
    ob = sphere(f"DetergentP{i}", FIBRE_C, 0.045, M_DETERGENT, sub=1)
    no_shadow(ob)
    off = i / 24.0

    def det_state(t, off=off):
        u = (t / 1.7 + off) % 1.0
        r = 0.58 * (1 - u) + 0.07
        phi = off * 6.28 + t * 2.4 + u * 3.0
        pos = (FIBRE_C[0] + r * math.cos(phi), FIBRE_C[1] - 0.16 - 0.10 * (1 - u),
               FIBRE_C[2] + r * math.sin(phi))
        s = max(0.001, fibre_window(t) * math.sin(u * math.pi) ** 0.5)
        return pos, (s, s, s)
    bake_fn(ob, "location", lambda t, f=det_state: f(t)[0], step=3, t0=L[3] - 1, t1=L[4] + 0.5)
    bake_fn(ob, "scale", lambda t, f=det_state: f(t)[1], step=3, t0=L[3] - 1, t1=L[4] + 0.5)
for i in range(14):  # dirt particles loosened out of the weave
    ob = sphere(f"DirtP{i}", FIBRE_C, 0.052, M_DIRT, sub=1)
    off = i / 14.0

    def dirt_state(t, off=off):
        u = (t / 2.1 + off) % 1.0
        phi = off * 6.28 + 0.7
        r = 0.10 + 0.55 * u
        pos = (FIBRE_C[0] + r * math.cos(phi), FIBRE_C[1] - 0.14 - 0.15 * u,
               FIBRE_C[2] + r * math.sin(phi) - 0.25 * u * u)
        s = max(0.001, fibre_window(t) * (1 - u) ** 0.7)
        return pos, (s, s, s)
    bake_fn(ob, "location", lambda t, f=dirt_state: f(t)[0], step=3, t0=L[3] - 1, t1=L[4] + 0.5)
    bake_fn(ob, "scale", lambda t, f=dirt_state: f(t)[1], step=3, t0=L[3] - 1, t1=L[4] + 0.5)

# ---------------------------------------------------------------- force arrows + hero straight droplet
force_grp = empty("ForceArrows", (0, -0.80, DRUM_C[2]))
bpy.context.view_layer.update()
for k in range(3):
    a_start = k * 2 * math.pi / 3 + 0.35
    pts = []
    for j in range(17):
        a = a_start - 1.15 * j / 16  # arc sweeping clockwise (spin direction)
        pts.append((1.04 * math.cos(a), -0.80, DRUM_C[2] + 1.04 * math.sin(a)))
    curve_obj(f"ForceArc{k}", pts, 0.035, M_FORCE, parent=force_grp)
    a_end = a_start - 1.15
    tip = (1.04 * math.cos(a_end), -0.80, DRUM_C[2] + 1.04 * math.sin(a_end))
    bpy.ops.mesh.primitive_cone_add(vertices=20, radius1=0.105, radius2=0.0, depth=0.30,
                                    location=tip)
    cone = assign(smooth(bpy.context.object), M_FORCE)
    cone.name = f"ForceHead{k}"
    # cone +Z -> clockwise tangent (sin a, 0, -cos a) in X-Z
    from mathutils import Vector
    tangent = Vector((math.sin(a_end), 0, -math.cos(a_end)))
    cone.rotation_mode = 'QUATERNION'
    cone.rotation_quaternion = tangent.to_track_quat('Z', 'Y')
    bpy.context.view_layer.update()
    cone.parent = force_grp
    cone.matrix_parent_inverse = force_grp.matrix_world.inverted()
pill_pop(force_grp, CUES["plaster"] - 0.45, CUES["straight"] - 0.45)
bake_fn(force_grp, "rotation_euler",
        lambda t: (0.0, 0.30 * theta_at(t), 0.0), step=3)

# hero droplet: wall forces circle, water travels STRAIGHT (tangent line)
HERO_A = math.radians(55)
HERO_START = (R_DRUM * math.cos(HERO_A), -0.30, DRUM_C[2] + R_DRUM * math.sin(HERO_A))
HERO_DIR = (math.sin(HERO_A), 0.0, -math.cos(HERO_A))  # clockwise tangent
hero_grp = empty("HeroStraight", HERO_START)
bpy.context.view_layer.update()
torus("CircleGuide", (0, -0.30, DRUM_C[2]), R_DRUM, 0.013,
      mat("CircleGuideMat", (0.98, 0.45, 0.05), emission=(1.0, 0.42, 0.02),
          e_strength=0.8, alpha=0.75), parent=hero_grp)
tube_between("StraightArrowShaft",
             tuple(HERO_START[k] + HERO_DIR[k] * 0.10 for k in range(3)),
             tuple(HERO_START[k] + HERO_DIR[k] * 0.78 for k in range(3)),
             0.032, M_FORCE, parent=hero_grp)
bpy.ops.mesh.primitive_cone_add(
    vertices=20, radius1=0.10, radius2=0.0, depth=0.28,
    location=tuple(HERO_START[k] + HERO_DIR[k] * 0.90 for k in range(3)))
hero_head = assign(smooth(bpy.context.object), M_FORCE)
hero_head.name = "StraightArrowHead"
from mathutils import Vector as _V
hero_head.rotation_mode = 'QUATERNION'
hero_head.rotation_quaternion = _V(HERO_DIR).to_track_quat('Z', 'Y')
bpy.context.view_layer.update()
hero_head.parent = hero_grp
hero_head.matrix_parent_inverse = hero_grp.matrix_world.inverted()
pill_pop(hero_grp, CUES["straight"] - 0.35, CUES["hole"] + 0.9)

hero_drop = sphere("HeroDroplet", HERO_START, 0.088, M_DROP, sub=2)
no_shadow(hero_drop)
def hero_state(t):
    u = smoothstep(CUES["straight"] - 0.1, CUES["hole"] + 0.55, t)
    pos = tuple(HERO_START[k] + HERO_DIR[k] * 0.88 * u for k in range(3))
    act = (smoothstep(CUES["straight"] - 0.35, CUES["straight"], t)
           * (1 - smoothstep(CUES["hole"] + 0.7, CUES["hole"] + 1.05, t)))
    return pos, (max(0.001, 0.85 * act), max(0.001, 0.85 * act), max(0.001, 1.9 * act))
bake_fn(hero_drop, "location", lambda t: hero_state(t)[0], step=2,
        t0=max(0.0, CUES["straight"] - 1), t1=min(DURATION, CUES["hole"] + 1.6))
bake_fn(hero_drop, "scale", lambda t: hero_state(t)[1], step=2,
        t0=max(0.0, CUES["straight"] - 1), t1=min(DURATION, CUES["hole"] + 1.6))
hero_drop.rotation_euler = (0, math.pi / 2 - HERO_A, 0)

# ---------------------------------------------------------------- lights
def light(ltype, loc, energy, color=(1, 1, 1), size=3.0):
    bpy.ops.object.light_add(type=ltype, location=loc)
    ob = bpy.context.object
    ob.data.energy = energy
    ob.data.color = color
    if ltype == 'AREA':
        ob.data.size = size
    return ob


light_target = empty("LightTarget", (0, 0, 1.7))
key_light = light('AREA', (4.5, -6.0, 6.0), 840, (1.0, 0.96, 0.90), size=5)
fill_light = light('AREA', (-6.0, -4.0, 2.5), 300, (0.75, 0.85, 1.0), size=5)
win_light = light('AREA', (-3.1, 2.4, 3.4), 260, (0.80, 0.90, 1.0), size=3)
rim_light = light('POINT', (0, 4.5, 4.2), 200, (0.25, 0.75, 1.0))
drum_light = light('POINT', (0, -3.4, 2.5), 38, (1.0, 0.98, 0.95))
for ob in (key_light, fill_light, win_light):
    con = ob.constraints.new('TRACK_TO')
    con.target = light_target
    con.track_axis = 'TRACK_NEGATIVE_Z'
    con.up_axis = 'UP_Y'

# ---------------------------------------------------------------- camera journey
# (arrive_time, camera_loc, target_loc) — move starts 0.55s before the cue word,
# arrives on the word with slight overshoot; slow arc drift between beats.
BEATS = [
    (0.0,                (2.51, -7.05, 2.82),  (0.0, 0.0, 1.70)),    # hook wide, full spin
    (CUES["spin"],       (2.36, -6.59, 2.77),  (0.0, -0.1, 1.75)),   # push in
    (CUES["gravity"],    (1.15, -4.70, 2.30),  (0.20, -0.25, 1.70)), # punch: drum wall + pill
    (CUES["drum"],       (-3.62, -6.18, 3.06), (0.0, 0.15, 1.80)),   # ghost cabinet, drum/tub
    (CUES["lifters"],    (1.05, -4.77, 2.15),  (-0.05, 0.0, 1.68)),  # inside drum mouth, tumble
    (CUES["detergent"],  (0.95, -4.05, 1.60),  (0.95, -1.25, 1.34)), # fibre macro callout
    (CUES["motor"],      (5.20, 2.45, 2.75),   (-0.15, 0.70, 1.72)),   # back-right: motor + copper
    (CUES["twelve"],     (2.35, -6.48, 2.65),  (0.0, 0.0, 1.78)),    # counter settles 1,200
    (CUES["plaster"],    (-1.96, -4.92, 2.46), (-0.10, 0.0, 1.78)),  # clothes plaster flat
    (CUES["straight"],   (2.78, -5.20, 2.86),  (0.35, -0.2, 2.05)),  # hero droplet straight
    (CUES["hole"],       (3.00, -3.60, 2.85),  (0.55, -0.05, 2.15)), # hole macro, droplets out
    (CUES["pump"],       (2.50, -5.60, 1.35),  (0.55, -0.45, 0.72)), # drain pump
    (CUES["springs"],    (-3.55, -6.14, 3.17), (0.0, 0.10, 1.95)),   # springs/dampers/concrete
    (CUES["centrifuge"], (2.58, -7.24, 2.94),  (0.0, 0.0, 1.70)),    # payoff wide
]
MOVE_DUR = 0.55


def ease_out_back(u, s=1.15):
    return 1 + (s + 1) * (u - 1) ** 3 + s * (u - 1) ** 2


def hold_pose(idx, t):
    bt, cam_p, tgt_p = BEATS[idx]
    cam, tgt = list(cam_p), list(tgt_p)
    hold_end = BEATS[idx + 1][0] - MOVE_DUR if idx + 1 < len(BEATS) else DURATION
    if hold_end > bt:
        u = clamp01((t - bt) / (hold_end - bt))
        ang = 0.05 * u
        dx, dy = cam[0] - tgt[0], cam[1] - tgt[1]
        ca, sa = math.cos(ang), math.sin(ang)
        push = 1.0 - 0.02 * u
        cam[0] = tgt[0] + (dx * ca - dy * sa) * push
        cam[1] = tgt[1] + (dx * sa + dy * ca) * push
        cam[2] += 0.06 * u
    return tuple(cam), tuple(tgt)


def pose_at(t):
    idx = 0
    for i, (bt, _, _) in enumerate(BEATS):
        if t >= bt - MOVE_DUR:
            idx = i
    bt, cam_p, tgt_p = BEATS[idx]
    if idx == 0 or t >= bt:
        return hold_pose(idx, t)
    prev_cam, prev_tgt = hold_pose(idx - 1, bt - MOVE_DUR)
    u = clamp01((t - (bt - MOVE_DUR)) / MOVE_DUR)
    e = ease_out_back(u)
    cam = tuple(prev_cam[k] + (cam_p[k] - prev_cam[k]) * e for k in range(3))
    tgt = tuple(prev_tgt[k] + (tgt_p[k] - prev_tgt[k]) * e for k in range(3))
    return cam, tgt


cam_target = empty("CamTarget", BEATS[0][2])
bpy.ops.object.camera_add(location=BEATS[0][1])
cam = bpy.context.object
cam.name = "Camera"
cam.data.lens = 42
cam.data.clip_start = 0.1
cam.data.clip_end = 80
cam.data.shift_y = 0.16  # subject sits lower; top ~18% clear for caption zone
scene.camera = cam
con = cam.constraints.new('TRACK_TO')
con.target = cam_target
con.track_axis = 'TRACK_NEGATIVE_Z'
con.up_axis = 'UP_Y'
bake_fn(cam, "location", lambda t: pose_at(t)[0], step=2)
bake_fn(cam_target, "location", lambda t: pose_at(t)[1], step=2)

# pill labels + fibre callout always face camera
for grp in (grav_pill, rpm_pill, fibre_grp):
    con = grp.constraints.new('DAMPED_TRACK')
    con.target = cam
    con.track_axis = 'TRACK_NEGATIVE_Y'

# ---------------------------------------------------------------- render settings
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
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 1
    scene.cycles.glossy_bounces = 2
    scene.cycles.transmission_bounces = 0
    scene.cycles.transparent_max_bounces = 6
    scene.cycles.volume_bounces = 0
    scene.cycles.caustics_reflective = False
    scene.cycles.caustics_refractive = False
    scene.render.use_persistent_data = True
elif ENGINE == 'BLENDER_EEVEE_NEXT':
    scene.eevee.taa_render_samples = SAMPLES
    if hasattr(scene.eevee, "use_shadow"):
        scene.eevee.use_shadow = True

# scene stats (evaluated, frame 1)
scene.frame_set(1)
deps = bpy.context.evaluated_depsgraph_get()
n_verts = n_tris = 0
for ob in scene.objects:
    if ob.type == 'MESH':
        ev = ob.evaluated_get(deps)
        me = ev.to_mesh()
        n_verts += len(me.vertices)
        n_tris += sum(len(p.vertices) - 2 for p in me.polygons)
        ev.to_mesh_clear()
print(f"SCENE_STATS objects={len(scene.objects)} verts={n_verts} tris={n_tris}")

scene.frame_start, scene.frame_end = F_START, F_END
t0 = time.time()
_still_frames = os.environ.get("WM_STILL_FRAMES")
if _still_frames:
    for _f in [int(x) for x in _still_frames.split(",") if x.strip()]:
        scene.frame_set(_f)
        scene.render.filepath = os.path.join(OUT_DIR, f"frame_{_f:04d}")
        bpy.ops.render.render(write_still=True)
        print(f"STILL_DONE frame={_f}")
    print(f"RENDER_DONE engine={ENGINE} frames={len(_still_frames.split(','))} "
          f"res={RES_X}x{RES_Y} total={time.time() - t0:.1f}s sec_per_frame=0.00")
    raise SystemExit(0)
bpy.ops.render.render(animation=True)
elapsed = time.time() - t0
n = F_END - F_START + 1
print(f"RENDER_DONE engine={ENGINE} frames={n} res={RES_X}x{RES_Y} "
      f"total={elapsed:.1f}s sec_per_frame={elapsed / n:.2f}")
