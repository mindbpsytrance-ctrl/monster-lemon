"""v14: Monster Lemon's panel in 3D (Blender, Cycles), seen straight from above (orthographic, no tilt:
every part stays centred on Bitwig's grid), lit from the top left. The flat layers come from
print3d.py (panel/render3d/: print.png, metal.png, caps.png, layout.json).

  preview      the whole panel at the device's default settings -> render3d/preview_raw.png

usage: blender -b -P panel/render3d.py -- [--scale 8] [--samples 64] [--what preview]
"""
import os
import argparse
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
DIR = HERE / "render3d"
L = json.loads((DIR / "layout.json").read_text())
W, H = L["W"], L["H"]


def args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--scale", type=int, default=8)
    p.add_argument("--samples", type=int, default=64)
    p.add_argument("--what", default="preview")
    p.add_argument("--out", type=Path, default=DIR)
    p.add_argument("--frames", type=lambda t: [int(x) for x in t.split(",")], default=None)
    return p.parse_args(argv)


def srgb(c):
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


# ---------------------------------------------------------------- scene

def scene(a):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = a.samples
    sc.cycles.use_denoising = True
    sc.cycles.seed = 3
    sc.render.use_persistent_data = True
    sc.render.resolution_x = W * a.scale
    sc.render.resolution_y = H * a.scale
    sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = "Standard"     # (AgX turned the lemon to mustard)
    # v17k (the user: shadows on the knobs too, "between the two"): the cream panel was 30 % over white,
    # crushing every shadow but the levers'; -0.2 EV keeps it pale and lets the shadows show
    sc.view_settings.exposure = float(os.environ.get("R3D_EXPOSURE", "-0.2"))
    sc.view_settings.look = "None"
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    world = bpy.data.worlds.new("world")
    world.use_nodes = True
    nodes, links = world.node_tree.nodes, world.node_tree.links
    bg = nodes["Background"]
    # a soft studio sky: brighter overhead, so metal reflects a gradient, not a flat grey
    sky = nodes.new("ShaderNodeTexGradient")
    sky.gradient_type = "SPHERICAL"
    coords = nodes.new("ShaderNodeTexCoord")
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.35, 0.35, 0.37, 1)
    ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1)
    sep = nodes.new("ShaderNodeSeparateXYZ")
    links.new(coords.outputs["Generated"], sep.inputs["Vector"])
    links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.5
    sc.world = world
    cam = bpy.data.cameras.new("cam")
    cam.type = "ORTHO"
    cam.ortho_scale = W
    cam.clip_end = 500.0
    cam_obj = bpy.data.objects.new("cam", cam)
    # v14b: a product shot's slight tilt (the knobs' sides show). Everything hangs under ROOT, stretched in
    # y by 1 / cos(TILT): the panel's plane still lands exactly on Bitwig's grid
    t = math.radians(TILT)
    cam_obj.rotation_euler = (t, 0.0, 0.0)
    cam_obj.location = (W / 2, -H / 2 / math.cos(t) - 200.0 * math.sin(t), 200.0 * math.cos(t))
    sc.collection.objects.link(cam_obj)
    sc.camera = cam_obj
    sun = bpy.data.lights.new("sun", "SUN")
    sun.energy = 4.2     # v17k (the user: shadows on the knobs too): a stronger key, a weaker fill
    sun.angle = math.radians(5.0)
    sun_obj = bpy.data.objects.new("sun", sun)
    el, az = math.radians(55.0), math.radians(128.0)   # (lower: the knobs' shadows darkened their labels)
    towards = -Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)))
    sun_obj.rotation_euler = towards.to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(sun_obj)
    for name, loc, energy, size, colour in (("softbox", (W / 2 - 40.0, 60.0, 160.0), 36000.0, 120.0, (1.0, 0.98, 0.95)),
                                            ("rim", (W / 2 + 110.0, -H - 70.0, 40.0), 9000.0, 40.0, (0.85, 0.9, 1.0))):
        lamp = bpy.data.lights.new(name, "AREA")
        lamp.energy = energy
        lamp.size = size
        lamp.color = colour
        obj = bpy.data.objects.new(name, lamp)
        obj.location = loc
        obj.rotation_euler = (Vector((W / 2, -H / 2, 0.0)) - obj.location).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(obj)
    global ROOT
    ROOT = bpy.data.objects.new("root", None)
    ROOT.scale = (1.0, 1.0 / math.cos(t), 1.0)
    sc.collection.objects.link(ROOT)
    return sc


TILT = 12.0
KNOB_LIFT = 0.5     # v17k: the knobs' bezels stand this high (their shadow shows on the panel)
ROOT = None


def rise(z):
    return z * math.sin(math.radians(TILT))


def link(obj):
    bpy.context.scene.collection.objects.link(obj)
    if ROOT is not None and obj is not ROOT:
        obj.parent = ROOT
    return obj


def mesh_object(name, bm, mat, smooth=True):
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for poly in mesh.polygons:
        poly.use_smooth = smooth
    mesh.materials.append(mat)
    return link(bpy.data.objects.new(name, mesh))


def bevel(obj, width, segments=3, angle=40):
    mod = obj.modifiers.new("bevel", "BEVEL")
    mod.width = width
    mod.segments = segments
    mod.limit_method = "ANGLE"
    mod.angle_limit = math.radians(angle)
    return obj


def disc_prism(name, mat, radius_of, z0, z1, n, top_scale=1.0):
    bm = bmesh.new()
    rings = []
    for z, s in ((z0, 1.0), (z1, top_scale)):
        ring = []
        for j in range(n):
            a = 2 * math.pi * j / n
            r = radius_of(a) * s
            ring.append(bm.verts.new((r * math.cos(a), r * math.sin(a), z)))
        rings.append(ring)
    for j in range(n):
        bm.faces.new((rings[0][j], rings[0][(j + 1) % n], rings[1][(j + 1) % n], rings[1][j]))
    bm.faces.new(rings[1])
    bm.faces.new(list(reversed(rings[0])))
    obj = mesh_object(name, bm, mat)
    for poly in obj.data.polygons[-2:]:     # flat ends: a smooth n-gon shades in streaks
        poly.use_smooth = False
    return obj


def box(name, mat, x0, y0, x1, y1, z0, z1, smooth=False):
    """A box over panel units (y down) from (x0, y0) to (x1, y1), heights z0..z1."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        x, y, z = v.co
        v.co = (x0 + (x + 0.5) * (x1 - x0), -(y0 + (0.5 - y) * (y1 - y0)), z0 + (z + 0.5) * (z1 - z0))
    return mesh_object(name, bm, mat, smooth)


def subtract(obj, cut, transfer=False):
    cut.hide_render = True
    cut.display_type = "WIRE"
    mod = obj.modifiers.new(f"cut_{cut.name}", "BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.solver = "EXACT"
    mod.object = cut
    if transfer:   # the cut's faces take the cutter's material (a dark recess)
        mod.material_mode = "TRANSFER"


# ---------------------------------------------------------------- materials

def material(name, base, rough=0.5, metal=0.0, spec=0.5, coat=0.0, coat_rough=0.1):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*base, 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Specular IOR Level"].default_value = spec
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = coat_rough
    return m


def grain(m, scale, strength, stretch=1.0, radial=False):
    """A fine relief: a powder coat's or plastic's grain; stretched along x (brushed), or turned
    round the object's centre (spun metal)."""
    nodes, links = m.node_tree.nodes, m.node_tree.links
    coords = nodes.new("ShaderNodeTexCoord")
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Detail"].default_value = 4.0
    if radial:
        length = nodes.new("ShaderNodeVectorMath")
        length.operation = "LENGTH"
        links.new(coords.outputs["Object"], length.inputs[0])
        mul = nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = scale
        links.new(length.outputs["Value"], mul.inputs[0])
        comb = nodes.new("ShaderNodeCombineXYZ")
        links.new(mul.outputs[0], comb.inputs["X"])
        links.new(comb.outputs["Vector"], noise.inputs["Vector"])
    else:
        mapping = nodes.new("ShaderNodeMapping")
        mapping.inputs["Scale"].default_value = (scale / stretch, scale, scale)
        links.new(coords.outputs["Object"], mapping.inputs["Vector"])
        links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = strength
    bump.inputs["Distance"].default_value = 0.01
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], nodes["Principled BSDF"].inputs["Normal"])
    return bump


def rings(m, scale, strength, bump=True):
    """Spun metal: fine concentric rings round the object's centre (a bump)."""
    nodes, links = m.node_tree.nodes, m.node_tree.links
    coords = nodes.new("ShaderNodeTexCoord")
    wave = nodes.new("ShaderNodeTexWave")
    wave.wave_type = "RINGS"
    wave.inputs["Scale"].default_value = scale
    wave.inputs["Distortion"].default_value = 2.0
    wave.inputs["Detail"].default_value = 3.0
    links.new(coords.outputs["Object"], wave.inputs["Vector"])
    if bump:
        add_ring_bump(m, wave, strength)
    b = nodes["Principled BSDF"]
    b.inputs["Anisotropic"].default_value = 0.35
    tang = nodes.new("ShaderNodeTangent")
    tang.direction_type = "RADIAL"
    tang.axis = "Z"
    links.new(tang.outputs["Tangent"], b.inputs["Tangent"])


def add_ring_bump(m, wave, strength):
    nodes, links = m.node_tree.nodes, m.node_tree.links
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = strength
    bump.inputs["Distance"].default_value = 0.005
    links.new(wave.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], nodes["Principled BSDF"].inputs["Normal"])


def projected(m, image, input_name="Base Color", nonColor=False):
    """An image over the whole panel (panel units: u = x / W, v = 1 + y / H), read at the world
    position: every object shows the part of it above which it sits."""
    nodes, links = m.node_tree.nodes, m.node_tree.links
    geo = nodes.new("ShaderNodeTexCoord")          # ROOT's space: panel units
    geo.object = ROOT
    sep = nodes.new("ShaderNodeSeparateXYZ")
    links.new(geo.outputs["Object"], sep.inputs["Vector"])
    u = nodes.new("ShaderNodeMath")
    u.operation = "DIVIDE"
    u.inputs[1].default_value = W
    links.new(sep.outputs["X"], u.inputs[0])
    v = nodes.new("ShaderNodeMath")
    v.operation = "MULTIPLY_ADD"
    v.inputs[1].default_value = 1.0 / H
    v.inputs[2].default_value = 1.0
    links.new(sep.outputs["Y"], v.inputs[0])
    comb = nodes.new("ShaderNodeCombineXYZ")
    links.new(u.outputs[0], comb.inputs["X"])
    links.new(v.outputs[0], comb.inputs["Y"])
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(DIR / image), check_existing=True)
    if nonColor:
        tex.image.colorspace_settings.name = "Non-Color"
    tex.extension = "EXTEND"
    tex.interpolation = "Cubic"
    links.new(comb.outputs["Vector"], tex.inputs["Vector"])
    if input_name:
        links.new(tex.outputs["Color"], nodes["Principled BSDF"].inputs[input_name])
    return tex


# ---------------------------------------------------------------- the pieces

def panel():
    m = material("panel", (1, 1, 1), rough=0.5)
    nodes, links = m.node_tree.nodes, m.node_tree.links
    b = nodes["Principled BSDF"]
    projected(m, "print.png")
    mask = projected(m, "metal.png", None, nonColor=True)
    mtl = nodes.new("ShaderNodeMath")            # dyed anodising: half metal, half its dye's colour
    mtl.operation = "MULTIPLY"
    mtl.inputs[1].default_value = 0.0      # v16: ivory paint and wood, no metal
    links.new(mask.outputs["Color"], mtl.inputs[0])
    links.new(mtl.outputs[0], b.inputs["Metallic"])
    rough = nodes.new("ShaderNodeMapRange")       # bare anodised metal satin, ink matt
    rough.inputs["To Min"].default_value = 0.6
    rough.inputs["To Max"].default_value = 0.32
    links.new(mask.outputs["Color"], rough.inputs["Value"])
    links.new(rough.outputs["Result"], b.inputs["Roughness"])
    # (anisotropy drew a false crease across the panel: the brushing is a relief) v14b: long fine streaks,
    # the anodising's slight unevenness, the inks standing a hair proud of the metal
    brush = grain(m, 60.0, 0.06, stretch=2000.0)
    bs = nodes.new("ShaderNodeMath")             # the brushing on the bare metal only
    bs.operation = "MULTIPLY"
    bs.inputs[1].default_value = 0.06
    links.new(mask.outputs["Color"], bs.inputs[0])
    links.new(bs.outputs[0], brush.inputs["Strength"])
    ink = nodes.new("ShaderNodeBump")
    ink.inputs["Strength"].default_value = 0.15
    ink.inputs["Distance"].default_value = 0.02
    ink.invert = True
    links.new(mask.outputs["Color"], ink.inputs["Height"])
    links.new(brush.outputs["Normal"], ink.inputs["Normal"])
    links.new(ink.outputs["Normal"], b.inputs["Normal"])
    col = nodes.new("ShaderNodeTexNoise")
    col.inputs["Scale"].default_value = 0.08
    col.inputs["Detail"].default_value = 2.0
    var = nodes.new("ShaderNodeMapRange")
    var.inputs["To Min"].default_value = 0.9
    var.inputs["To Max"].default_value = 1.06
    links.new(col.outputs["Fac"], var.inputs["Value"])
    tint = nodes.new("ShaderNodeMix")
    tint.data_type = "RGBA"
    tint.blend_type = "MULTIPLY"
    tint.inputs["Factor"].default_value = 1.0
    printed = [n for n in nodes if n.type == "TEX_IMAGE" and n.image.name.startswith("print")][0]
    links.new(printed.outputs["Color"], tint.inputs[6])
    links.new(var.outputs["Result"], tint.inputs[7])
    links.new(tint.outputs[2], b.inputs["Base Color"])
    obj = box("panel", m, 0, 0, W, H, -1.0, 0.0)
    # v14b: the name band is its own plate, screwed on, its edges bevelled
    plate = box("band", m, L["cheek"], 0, W - L["cheek"], L["band"], -1.0, 0.6)
    bevel(plate, 0.25, 4)
    # the wooden cheeks stand a little proud, their edges rounded
    wood = material("wood", (1, 1, 1), rough=0.45, coat=0.5, coat_rough=0.25)
    wtex = projected(wood, "print.png")
    wb = wood.node_tree.nodes.new("ShaderNodeBump")
    wb.inputs["Strength"].default_value = 0.4
    wb.inputs["Distance"].default_value = 0.05
    wood.node_tree.links.new(wtex.outputs["Color"], wb.inputs["Height"])
    wood.node_tree.links.new(wb.outputs["Normal"], wood.node_tree.nodes["Principled BSDF"].inputs["Normal"])
    for x0 in (0.0, W - L["cheek"]):
        cheek = box(f"cheek_{x0}", m, x0, 0, x0 + L["cheek"], H, -1.0, 0.9)   # v15: brushed rack ears
        bevel(cheek, 0.35, 4)
    return obj


LEDS = 15
LEMON_LED = srgb((1.0, 0.55, 0.35))   # v16: the lit pads' coral
# v16 (the user: a colour temperature): each LED its own colour, cold blue at the start to red at the end
HEAT = [(0.12, 0.35, 1.0), (0.3, 0.72, 1.0), (1.0, 0.85, 0.62), (1.0, 0.45, 0.1), (1.0, 0.1, 0.05)]


def heat(t):
    t = min(max(t, 0.0), 1.0) * (len(HEAT) - 1)
    k = min(int(t), len(HEAT) - 2)
    u = t - k
    return srgb(tuple(a + (b - a) * u for a, b in zip(HEAT[k], HEAT[k + 1])))


def silicone(m, unit=1.0):
    """KickForge's pad and grip silicone: a velvet sheen, some translucency, a stippled skin."""
    nodes, links = m.node_tree.nodes, m.node_tree.links
    b = nodes["Principled BSDF"]
    b.inputs["Sheen Weight"].default_value = 0.7
    b.inputs["Sheen Roughness"].default_value = 0.35
    b.inputs["Subsurface Weight"].default_value = 0.2
    b.inputs["Subsurface Radius"].default_value = (0.05, 0.05, 0.06)
    coords = nodes.new("ShaderNodeTexCoord")
    stipple = nodes.new("ShaderNodeTexVoronoi")
    stipple.feature = "SMOOTH_F1"
    stipple.inputs["Scale"].default_value = 2.3 / unit
    stipple.inputs["Randomness"].default_value = 0.85
    links.new(coords.outputs["Object"], stipple.inputs["Vector"])
    mottle = nodes.new("ShaderNodeTexNoise")
    mottle.inputs["Scale"].default_value = 1.4 / unit
    links.new(coords.outputs["Object"], mottle.inputs["Vector"])
    rough = nodes.new("ShaderNodeMapRange")
    rough.inputs["To Min"].default_value = 0.45
    rough.inputs["To Max"].default_value = 0.68
    links.new(mottle.outputs["Fac"], rough.inputs["Value"])
    links.new(rough.outputs["Result"], b.inputs["Roughness"])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 1.0
    bump.inputs["Distance"].default_value = 0.09 * unit
    links.new(stipple.outputs["Distance"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def emissive(name, colour, strength):
    m = material(name, colour, rough=0.2)
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Emission Color"].default_value = (*colour, 1.0)
    b.inputs["Emission Strength"].default_value = strength
    return m


def torus(name, major, minor, z, mat, x=0.0, y=0.0):
    bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor, major_segments=160,
                                     minor_segments=12, location=(x, y, z))
    obj = bpy.context.object
    obj.name = name
    for poly in obj.data.polygons:
        poly.use_smooth = True
    obj.data.materials.append(mat)
    if ROOT is not None:
        obj.parent = ROOT
    return obj


def lathe(name, mat, profile, n=128):
    """A solid of revolution from an (r, z) profile running from the axis outwards; smooth."""
    bm = bmesh.new()
    rings = []
    for r, z in profile:
        if r < 1e-6:
            rings.append([bm.verts.new((0.0, 0.0, z))])
            continue
        rings.append([bm.verts.new((r * math.cos(2 * math.pi * j / n), r * math.sin(2 * math.pi * j / n), z))
                      for j in range(n)])
    for a, b in zip(rings, rings[1:]):
        for j in range(n):
            if len(a) == 1:
                bm.faces.new((a[0], b[j], b[(j + 1) % n]))
            elif len(b) == 1:
                bm.faces.new((a[j], b[0], a[(j + 1) % n]))
            else:
                bm.faces.new((a[j], b[j], b[(j + 1) % n], a[(j + 1) % n]))
    return mesh_object(name, bm, mat)


def knob(key, x, y, d, f, mats):
    """v15 (the user liked KickForge's): KickForge's encoder at this size: a dark bezel with a chrome lip,
    a ring of LEDS lemon LEDs lit up to the value, a knurled soft-touch silicone grip on a flange, a spun
    aluminium cap, a white pointer. Built turned to fraction f of the travel."""
    s = d / 2 / 0.95
    cx, cy = x + d / 2, -(y + d / 2)
    skirt_h = 0.44 * s
    root = link(bpy.data.objects.new(f"knob_{key}", None))     # turns: the grip, cap and pointer
    lift = KNOB_LIFT                                           # v17k: the encoder stands on the panel
    root.location = (cx, cy - rise(skirt_h) / 2 - rise(lift), lift)
    base = link(bpy.data.objects.new(f"base_{key}", None))     # still: the bezel and its LEDs
    base.location = root.location
    bez = disc_prism(f"bezel_{key}", mats["bezel"], lambda a: 0.93 * s, -0.1 - lift, 0.08 * s, 128)
    bevel(bez, 0.03 * s, 3)
    bez.parent = base
    for name, r, rr, z in (("lip", 0.92, 0.012, 0.08), ("lip_in", 0.625, 0.008, 0.08)):
        t = torus(f"{name}_{key}", r * s, rr * s, z * s, mats["sw_chrome"])
        t.parent = base
    ch = torus(f"chan_{key}", 0.745 * s, 0.1 * s, -0.02 * s, mats["channel"])   # a smoked channel, the LEDs in it
    ch.parent = base
    lit = round(f * (LEDS - 1))
    for i in range(LEDS):
        a = math.radians(225.0 - 270.0 * i / (LEDS - 1))
        on = i <= lit
        dot = disc_prism(f"led_{key}_{i}", mats[f"heat_{i}" if on else f"heat_dim_{i}"], lambda _: 0.07 * s,
                         0.06 * s, 0.13 * s, 24, top_scale=0.6)
        bevel(dot, 0.03 * s, 2)
        dot.location = (0.745 * s * math.cos(a), 0.745 * s * math.sin(a), 0.0)
        dot.parent = base
    fl = disc_prism(f"flange_{key}", mats["grip"], lambda a: 0.6 * s, 0.0, 0.07 * s, 128)
    bevel(fl, 0.03 * s, 3)
    fl.parent = root
    ridges = 64
    grip = disc_prism(f"grip_{key}", mats["grip"],
                      lambda a: 0.52 * s * (0.962 + 0.038 * (0.5 + 0.5 * math.cos(a * ridges))),
                      0.0, skirt_h, ridges * 4, top_scale=0.94)
    bevel(grip, 0.012 * s, 2)
    grip.parent = root
    # v16b (the user: no silver top; another ivory, hollow): a bone-ivory plastic cap, dished like a
    # fingertip rest, its rim rolled
    top, depth, rd, rc = skirt_h + 0.075 * s, 0.035 * s, 0.27 * s, 0.34 * s

    def dish(r):
        return top - depth * (1 - (r / rd) ** 2)
    prof = [(rd * k / 10, dish(rd * k / 10)) for k in range(11)]
    for k in range(1, 9):                   # the rolled rim: up to the top, round and down the side
        a = math.pi * k / 8
        prof.append((rd + (rc - rd) * 0.5 * (1 - math.cos(a)), top + 0.012 * s * math.sin(a) - 0.035 * s * (k / 8) ** 3))
    prof += [(rc, skirt_h - 0.01 * s), (0.0, skirt_h - 0.01 * s)]
    cap = lathe(f"cap_{key}", mats["cap"], prof)
    cap.parent = root
    # the pointer: a white bar on the grip's top, a dark inlaid line down the dish, a notch down the grip
    # (+y: 12 o'clock)
    e = 0.52 * 0.94 * s - 0.01 * s
    bar = box(f"ptr_{key}", mats["pointer"], -0.026 * s, -e, 0.026 * s, -(rc + 0.01 * s), skirt_h - 0.01 * s, skirt_h + 0.035 * s)
    bevel(bar, 0.008 * s, 2)
    notch = box(f"notch_{key}", mats["pointer"], -0.026 * s, -0.53 * s, 0.026 * s, -0.5 * s, 0.05 * s, skirt_h * 0.95)
    parts = [bar, notch]
    for k in range(6):
        r0, r1 = 0.08 * s + (rd - 0.09 * s) * k / 6, 0.08 * s + (rd - 0.09 * s) * (k + 1) / 6
        parts.append(box(f"ptrin_{key}_{k}", mats["pointer_ink"], -0.022 * s, -r1, 0.022 * s, -r0,
                         dish(r0) - 0.01 * s, dish(r1) + 0.0025 * s))
    for o in parts:
        o.parent = root
    root.rotation_euler.z = -math.radians(-135.0 + 270.0 * f)
    return root


def screw(x, y, z, r, mats):
    """v17i (the user: the screws looked dull): a polished stainless pan head, domed, with a
    Phillips recess (two tapered slots that stop short of the rim), in the studio's reflections."""
    prof = [(0.0, 0.42 * r)] + [(r * math.sin(math.pi / 2 * k / 10) * 0.97, 0.12 * r + 0.30 * r * math.cos(math.pi / 2 * k / 10))
                                for k in range(1, 11)] + [(r, 0.08 * r), (r, 0.0), (0.0, 0.0)]
    head = lathe(f"screw_{x}_{y}", mats["screw_steel"], prof, 64)
    head.location = (x, -y, z)
    for a in (0.7, 0.7 + math.pi / 2):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        for v in bm.verts:
            vx, vy, vz = v.co
            taper = 1.0 if vz > 0 else 0.35          # V-shaped walls, as a real cross recess
            px, py = vx * 1.05 * r * (1.0 if vz > 0 else 0.6), vy * 0.26 * r * taper
            v.co = (x + px * math.cos(a) - py * math.sin(a), -y + px * math.sin(a) + py * math.cos(a), z + 0.42 * r + vz * 0.36 * r)
        subtract(head, mesh_object(f"slot_{x}_{y}_{a}", bm, mats["screw_recess"], False), transfer=True)

def pad(name, x, y, w, h, lit, mats, z1=0.9):
    """A KickForge silicone pad: its legend from the caps print; lit (selected): a lemon glow from
    beneath round its edge and its legend lit."""
    p = box(f"pad_{name}", mats["pad_on" if lit else "pad"], x, y, x + w, y + h, 0.1, z1)
    bevel(p, 0.3, 4)
    ring = box(f"glow_{name}", mats["glow"], x - 0.12, y - 0.12, x + w + 0.12, y + h + 0.12, 0.1, 0.3)
    subtract(ring, box(f"glowcut_{name}", mats["glow"], x + 0.05, y + 0.05, x + w - 0.05, y + h - 0.05, 0.0, 1.0))
    ring.hide_render = not lit
    return p


def toggle(key, g, state, mats):
    """v17 (the user: metal selectors as on the TD-3-MO): a miniature bat-handle toggle: a keyed washer,
    a hex nut, the threaded bushing, a ball pivot and a polished bat lever tilted to the state."""
    px, py = g["pivot"]
    base = link(bpy.data.objects.new(f"tbase_{key}", None))
    base.location = (px, -py, 0.0)
    # v17i (the user: the base looked dull): a flat washer and a chamfered nut in bright nickel
    washer = disc_prism(f"washer_{key}", mats["sw_base"], lambda a: 2.8, 0.0, 0.16, 128)   # a plain flat washer
    bevel(washer, 0.05, 2)
    parts = [washer]
    nut = disc_prism(f"nut_{key}", mats["sw_base"], lambda a: 2.3, 0.16, 0.76, 6, top_scale=0.86)
    nut.rotation_euler.z = math.radians(30)
    bevel(nut, 0.1, 3, 30)
    parts.append(nut)
    # v17d: the threaded bushing (a thread every 0.08 unit), its top chamfered
    prof = [(0.0, 0.72)]
    for k in range(7):
        z = 0.72 + 0.07 * k
        prof += [(1.45, z), (1.32, z + 0.035)]
    prof += [(1.45, 1.21), (1.3, 1.27), (0.0, 1.27)]
    bush = lathe(f"bush_{key}", mats["sw_thread"], prof, 96)
    parts.append(bush)
    parts.append(lathe(f"ball_{key}", mats["sw_chrome"],
                       [(0.0, 1.2 + 0.68)] + [(0.95 * math.sin(math.pi / 2 * k / 8), 1.2 + 0.68 * math.cos(math.pi / 2 * k / 8)) for k in range(1, 9)]
                       + [(0.0, 1.2)], 64))
    for o in parts:
        o.parent = base
    lever = lathe(f"lever_{key}", mats["sw_chrome"],
                  [(r, z - 1.3) for r, z in ((0.0, 0.9), (0.5, 0.9), (0.53, 1.8), (0.7, 3.0), (0.88, 3.85),
                                             (0.86, 4.1), (0.7, 4.32), (0.38, 4.45), (0.0, 4.48))], 64)
    lever.parent = base
    lever.location = (0.0, 0.0, 1.5)     # it swings round the ball's centre
    set_switch(key, g, state)


def rotary(key, g, state, mats):
    """v17: the 4-way rotary selector: a chrome skirt, a knurled chrome body, a spun top, a dark
    pointer line across the top and a notch down the skirt."""
    px, py = g["pivot"]
    r = g["d"] / 2
    root = link(bpy.data.objects.new(f"rot_{key}", None))
    root.location = (px, -py, 0.0)
    skirt = disc_prism(f"rskirt_{key}", mats["sw_alu"], lambda a: r, 0.0, 0.45, 128, top_scale=0.96)
    bevel(skirt, 0.08, 3)
    ridges = 36
    body = disc_prism(f"rbody_{key}", mats["sw_nickel"],
                      lambda a: 0.72 * r * (0.955 + 0.045 * (0.5 + 0.5 * math.cos(a * ridges))), 0.45, 2.0, ridges * 4, top_scale=0.95)
    bevel(body, 0.03, 2)
    top = disc_prism(f"rtop_{key}", mats["sw_spun"], lambda a: 0.64 * r, 2.0, 2.12, 96)
    bevel(top, 0.04, 2)
    line = box(f"rline_{key}", mats["pointer_ink"], -0.12, -0.08 * r, 0.12, -0.6 * r, 2.1, 2.16)
    notch = box(f"rnotch_{key}", mats["pointer_ink"], -0.12, -0.97 * r, 0.12, -0.74 * r, 0.3, 0.5)
    for o in (skirt, body, top, line, notch):
        o.parent = root
    set_switch(key, g, state)


def add_studio(m, tint, strength, ior=None):
    """v17d: add a photo studio's reflection to material m (dark floor and horizon, a grey ceiling,
    two softbox bands, read from the reflection vector): this scene's sky is a flat light grey, and
    real chrome or varnish looks real because it mirrors contrast. ior: a dielectric's (varnish,
    plastic) Fresnel weighting instead of a metal's full reflection."""
    nodes, links = m.node_tree.nodes, m.node_tree.links
    coords = nodes.new("ShaderNodeTexCoord")
    sep = nodes.new("ShaderNodeSeparateXYZ")
    links.new(coords.outputs["Reflection"], sep.inputs["Vector"])

    def ramp(channel, stops):
        rm = nodes.new("ShaderNodeMapRange")
        rm.inputs["From Min"].default_value, rm.inputs["From Max"].default_value = -1.0, 1.0
        links.new(sep.outputs[channel], rm.inputs["Value"])
        r = nodes.new("ShaderNodeValToRGB")
        els = r.color_ramp.elements
        els[0].position, els[0].color = stops[0][0], (stops[0][1],) * 3 + (1,)
        els[1].position, els[1].color = stops[-1][0], (stops[-1][1],) * 3 + (1,)
        for pos, val in stops[1:-1]:
            e = els.new(pos)
            e.color = (val,) * 3 + (1,)
        links.new(rm.outputs["Result"], r.inputs["Fac"])
        return r.outputs["Color"]

    def mix(a, b, kind="ADD"):
        n = nodes.new("ShaderNodeMix")
        n.data_type, n.blend_type = "RGBA", kind
        n.inputs["Factor"].default_value = 1.0
        for socket, src in (("A", a), ("B", b)):
            if isinstance(src, tuple):
                n.inputs[socket].default_value = src
            else:
                links.new(src, n.inputs[socket])
        return n.outputs["Result"]
    sky = ramp("Z", [(0.0, 0.0), (0.55, 0.02), (0.66, 0.12), (0.8, 0.3), (1.0, 0.42)])
    back = ramp("Y", [(0.0, 0.0), (0.74, 0.0), (0.82, 1.1), (0.88, 1.1), (0.95, 0.0), (1.0, 0.0)])
    side = ramp("X", [(0.0, 0.0), (0.16, 0.0), (0.27, 0.7), (0.33, 0.7), (0.45, 0.0), (1.0, 0.0)])
    env = mix(mix(sky, back), side)
    env = mix(env, (*tint, 1.0), "MULTIPLY")
    if ior is not None:
        fr = nodes.new("ShaderNodeFresnel")
        fr.inputs["IOR"].default_value = ior
        env = mix(env, fr.outputs["Fac"], "MULTIPLY")
    em = nodes.new("ShaderNodeEmission")
    links.new(env, em.inputs["Color"])
    em.inputs["Strength"].default_value = strength
    out = nodes["Material Output"]
    addsh = nodes.new("ShaderNodeAddShader")
    links.new(nodes["Principled BSDF"].outputs["BSDF"], addsh.inputs[0])
    links.new(em.outputs["Emission"], addsh.inputs[1])
    links.new(addsh.outputs["Shader"], out.inputs["Surface"])
    return m


def studio_metal(name, tint, rough, base=0.32):
    """v17d: polished metal: a darker true metal (the sun's highlights, shadows) plus the studio's
    reflection."""
    m = material(name, tuple(base * c for c in tint), rough=rough, metal=1.0)
    return add_studio(m, tint, 1.0 - rough)


SWITCH_PARTS = ("washer_", "nut_", "bush_", "ball_", "lever_", "rskirt_", "rbody_", "rtop_", "rline_", "rnotch_")


def switch_lights():
    """v17d: a studio's strip lights for the selectors' metal only (light linking: the rest of the
    panel, already approved, is lit as before): a long strip above and one low on the left, so the
    chrome shows bright bands against the darker sky, as in a product photo."""
    coll = bpy.data.collections.new("switch_parts")
    bpy.context.scene.collection.children.link(coll)
    for o in bpy.data.objects:
        if o.name.startswith(SWITCH_PARTS) and o.type == "MESH":
            coll.objects.link(o)
    for name, loc, energy, sx, sy, colour in (("strip_top", (W / 2, 45.0, 55.0), 2600.0, W * 1.4, 2.5, (1.0, 0.99, 0.97)),
                                              ("strip_left", (-60.0, -H / 2, 30.0), 1400.0, 3.0, H * 3.0, (0.95, 0.97, 1.0))):
        lamp = bpy.data.lights.new(name, "AREA")
        lamp.shape = "RECTANGLE"
        lamp.size, lamp.size_y = sx, sy
        lamp.energy = energy
        lamp.color = colour
        obj = bpy.data.objects.new(name, lamp)
        obj.location = loc
        obj.rotation_euler = (Vector((W / 2, -H / 2, 0.0)) - obj.location).to_track_quat("-Z", "Y").to_euler()
        obj.visible_camera = False
        obj.light_linking.receiver_collection = coll
        bpy.context.scene.collection.objects.link(obj)


def set_switch(key, g, state):
    """v17 (cells): a toggle's lever to the state's angle, the rotary turned to it (+y: 12 o'clock)."""
    a = math.radians(g["angles"][state])
    if g["kind"] == "rotary":
        bpy.data.objects[f"rot_{key}"].rotation_euler.z = -a
    else:
        bpy.data.objects[f"lever_{key}"].rotation_euler.x = -a


def set_pad(name, lit, mats):
    """v16c (cells): light a pad or not."""
    bpy.data.objects[f"pad_{name}"].data.materials[0] = mats["pad_on" if lit else "pad"]
    bpy.data.objects[f"glow_{name}"].hide_render = not lit


def set_knob(key, f, mats):
    """v16c (cells): turn a knob to fraction f, its LED ring lit up to it."""
    bpy.data.objects[f"knob_{key}"].rotation_euler.z = -math.radians(-135.0 + 270.0 * f)
    lit = round(f * (LEDS - 1))
    for i in range(LEDS):
        bpy.data.objects[f"led_{key}_{i}"].data.materials[0] = mats[f"heat_{i}" if i <= lit else f"heat_dim_{i}"]


def tray(name, x, y, w, h, mats):
    t = box(f"tray_{name}", mats["frame"], x, y, x + w, y + h, -0.2, 0.55)
    bevel(t, 0.25, 3)
    subtract(t, box(f"trayhole_{name}", mats["frame"], x + 0.35, y + 0.35, x + w - 0.35, y + h - 0.35, 0.05, 2.0))
    return t


def type_window(key, xywh, mats):
    x, y, w, h = xywh
    box(f"glass_{key}", mats["glass"], x, y, x + w, y + h, -0.1, 0.05)
    bez = box(f"bez_{key}", mats["frame"], x - 0.45, y - 0.45, x + w + 0.45, y + h + 0.45, -0.2, 0.45)
    bevel(bez, 0.18, 3)
    subtract(bez, box(f"bh_{key}", mats["frame"], x, y, x + w, y + h, -0.1, 1.0))


def bays(mats):
    """KickForge's bays: each section a recess framed by a dark rim, small screws at its corners."""
    for k, (x, y, w, h) in enumerate(L["sections"]):
        rim = box(f"rim_{k}", mats["frame"], x, y, x + w, y + h, -0.3, 0.35)
        bevel(rim, 0.2, 3)
        subtract(rim, box(f"rimcut_{k}", mats["frame"], x + 0.45, y + 0.45, x + w - 0.45, y + h - 0.45, -0.2, 1.0))
        for sx, sy in ((x + 0.25, y + 0.25), (x + w - 0.25, y + 0.25), (x + 0.25, y + h - 0.25), (x + w - 0.25, y + h - 0.25)):
            screw(sx, sy, 0.35, 0.28, mats)


def main():
    a = args()
    a.out.mkdir(parents=True, exist_ok=True)
    sc = scene(a)
    mats = {
        # v17d (the user: more realism, the knobs too): the bezel's and cap's varnish mirror the studio
        "bezel": add_studio(material("bezel", srgb((0.025, 0.025, 0.03)), rough=0.3, spec=0.12), (1, 1, 1), 2.6, ior=1.5),
        "channel": material("channel", srgb((0.01, 0.01, 0.012)), rough=0.12, coat=1.0),
        "chrome": material("chrome", srgb((0.82, 0.83, 0.86)), rough=0.12, metal=1.0),
        "chrome_satin": material("chrome_satin", srgb((0.7, 0.7, 0.72)), rough=0.3, metal=1.0),
        "grip": silicone(material("grip", srgb((0.075, 0.075, 0.08)), rough=0.55), 0.19),
        "cap": add_studio(material("cap", srgb((0.84, 0.78, 0.66)), rough=0.33, spec=0.3), (1, 0.97, 0.92), 1.6, ior=1.5),   # v16b: bone ivory
        "pointer_ink": material("pointer_ink", srgb((0.16, 0.08, 0.05)), rough=0.35),
        "pointer": emissive("pointer", (0.92, 0.92, 0.9), 0.9),
        "led_on": emissive("led_on", LEMON_LED, 6.0),
        "led_dim": material("led_dim", srgb((0.18, 0.14, 0.04)), rough=0.1, coat=1.0),
        "frame": material("frame", srgb((0.05, 0.05, 0.055)), rough=0.4, coat=0.3),
        "glass": material("glass", srgb((0.015, 0.012, 0.01)), rough=0.05, spec=0.8, coat=1.0, coat_rough=0.03),
        "glow": emissive("glow", LEMON_LED, 2.2),
        "led_off": material("led_off", srgb((0.3, 0.06, 0.04)), rough=0.12),
        "led_red": emissive("led_red", srgb((1.0, 0.25, 0.1)), 5.0),
    }
    for i in range(LEDS):
        c = heat(i / (LEDS - 1))
        mats[f"heat_{i}"] = emissive(f"heat_{i}", c, 2.6)   # v16b: 6 clipped every hue to white
        mats[f"heat_dim_{i}"] = material(f"heat_dim_{i}", tuple(0.08 * x + 0.01 for x in c), rough=0.1, coat=1.0)
    for name, image in (("pad", "caps.png"), ("pad_on", "caps_on.png")):
        m = material(name, (1, 1, 1), rough=0.55)
        projected(m, image)
        silicone(m, 0.19)
        mats[name] = m
    for key, t in L["taps"].items():
        m = material(f"tap_{key}", (1, 1, 1), rough=0.55)
        projected(m, "caps.png")
        silicone(m, 0.19)
        mats[f"tap_{key}"] = m

    # v17d (the user: more realism): the selectors' own metals: polished nickel (a little roughness
    # varying), satin nickel, a spun aluminium top, a thread's darker grime
    mats["sw_chrome"] = studio_metal("sw_chrome", srgb((0.9, 0.9, 0.93)), 0.06)
    mats["screw_steel"] = studio_metal("screw_steel", srgb((0.86, 0.86, 0.88)), 0.1)   # v17i
    rings(mats["screw_steel"], 160.0, 0.0, bump=False)    # radial anisotropy: a turned head
    mats["screw_recess"] = material("screw_recess", srgb((0.06, 0.06, 0.065)), rough=0.5, metal=1.0)
    grain(mats["sw_chrome"], 30.0, 0.04)
    mats["sw_nickel"] = studio_metal("sw_nickel", srgb((0.82, 0.8, 0.77)), 0.22)
    grain(mats["sw_nickel"], 60.0, 0.08)
    mats["sw_base"] = studio_metal("sw_base", srgb((0.93, 0.93, 0.95)), 0.08, base=0.25)   # v17i
    rings(mats["sw_base"], 160.0, 0.0, bump=False)    # radial anisotropy: turned faces
    mats["sw_thread"] = studio_metal("sw_thread", srgb((0.62, 0.6, 0.57)), 0.3)
    mats["sw_alu"] = studio_metal("sw_alu", srgb((0.88, 0.88, 0.9)), 0.16)
    mats["sw_spun"] = studio_metal("sw_spun", srgb((0.9, 0.9, 0.92)), 0.12)
    rings(mats["sw_spun"], 160.0, 0.25, bump=False)   # v17g: the fine rings made a moire grid at 2 angles
    panel()
    bays(mats)
    pv = L["preview"]
    for key, (x, y, d) in L["knobs"].items():
        knob(key, x, y, d, pv["knobs"].get(key, 0.5), mats)
    for key, sw in L["switches"].items():     # v17: metal toggles and a rotary selector
        (rotary if sw["kind"] == "rotary" else toggle)(key, sw, pv["switches"].get(key, 0), mats)
    for key, t in L["taps"].items():
        tray(f"t{key}", *t["frame"], mats)
        cx, cy, cw, chh = t["cap"]
        p = box(f"tpad_{key}", mats[f"tap_{key}"], cx, cy, cx + cw, cy + chh, 0.1, 1.0)
        bevel(p, 0.35, 4)
        lx, ly, lw, lh = t["led"]
        # the native LED's square window (Bitwig draws its LED there)
        win = box(f"lw_{key}", mats["frame"], lx - 0.25, ly - 0.25, lx + lw + 0.25, ly + lh + 0.25, 0.9, 1.15)
        bevel(win, 0.1, 2)
        box(f"lwg_{key}", mats["glass"], lx, ly, lx + lw, ly + lh, 1.0, 1.2)
    for key, xywh in L["types"].items():
        type_window(key, xywh, mats)
    for x, y in L["screws"]:
        screw(x, y, 0.6 if L["cheek"] < x < W - L["cheek"] else 0.9, 0.85, mats)   # v17i: the cheeks' top ones were sunk
    px, py = L["power_led"]
    dot = disc_prism("power", mats["led_red"], lambda _: 0.55, 0.6, 0.9, 32, top_scale=0.6)
    dot.location = (px, -py, 0.0)

    if "preview" in a.what:
        sc.render.filepath = str(a.out / "preview_raw.png")
        bpy.ops.render.render(write_still=True)
        print("rendered preview", flush=True)
    if "cells" in a.what:
        # v16c: frame k has every knob at k / (POINTERS - 1), every switch with k selected (if it has a
        # k-th state), the smiley at stage k (if any): cells3d.py crops each part's cell from its frame
        out = a.out / "frames"
        out.mkdir(exist_ok=True)
        print_image = bpy.data.images["print.png"]
        em = L["emblem"]
        frames = range(L["pointers"]) if a.frames is None else a.frames
        for k in frames:
            for key in L["knobs"]:
                set_knob(key, k / (L["pointers"] - 1), mats)
            for key, sw in L["switches"].items():
                set_switch(key, sw, k if k < sw["states"] else pv["switches"].get(key, 0))
            stage = k if k < em["stages"] else em["default"]
            print_image.filepath = str(DIR / f"print_e{stage}.png")
            print_image.reload()
            sc.render.filepath = str(out / f"frame_{k:02d}.png")
            bpy.ops.render.render(write_still=True)
            print(f"rendered frame {k}", flush=True)


main()
