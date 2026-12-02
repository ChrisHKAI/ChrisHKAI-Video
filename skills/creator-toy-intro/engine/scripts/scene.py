"""Builds the world in Blender from build/anim.json and renders it with Cycles.

X's panels are floating slabs of black glossy glass with the UI as emission;
the profile picture is a sticker cut in strips that peel; the toy is smooth
vinyl parts under one empty; the view counter is glass with digit drums; the
cover is a wall whose pieces (boxes, lettering, the title) are extruded from
their own outlines and push out of it, all sharing one cover material mapped
in the wall's space. Keys go straight into the F-curves.

usage:
  blender -b --factory-startup -P scripts/scene.py -- \
      [--frames 1-720 | 13,49,121 | 1-20,45] [--samples 48] [--scale 100] \
      [--out build/render] [--save build/scene.blend] [--engine cycles|eevee] [--resume]
      [--look classic] [--rim 4]   (film.json "look" otherwise: references/render.md)
"""
import json
import math
import os
import sys
import time
from pathlib import Path

import bmesh
import bpy
import numpy as np
from bpy_extras import anim_utils

# the engine: the skill running this (SKILL, set by engine/run.mjs), else the one this file sits in,
# so a film's own copy (<film>/engine/scene.py, `run.mjs own -- scene.py`) finds it too
sys.path.insert(0, str(Path(os.environ.get("SKILL") or Path(__file__).resolve().parents[2]) / "engine" / "lib"))
from film import FILM, FILM_JSON  # noqa: E402  the film workspace (FILM env var)
import toyblend  # noqa: E402  the pet and sculpt kits' shapes and paint
import look as lighting  # noqa: E402  the light, shared with the look-dev
import device  # noqa: E402  which GPU Cycles renders on, shared with the look-dev
import pngpack  # noqa: E402  lossless stdlib PNG recompression when remote wrappers write level-0 IDATs

ROOT = FILM
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def arg(name, default):
    return argv[argv.index(name) + 1] if name in argv else default


DATA = json.loads((ROOT / "build/anim.json").read_text())
SAMPLES = int(arg("--samples", 48))  # with the denoiser, 48 looks the same as 128 (references/render.md)
SCALE = int(arg("--scale", 100))
OUT = ROOT / arg("--out", "build/render")
ENGINE = arg("--engine", "cycles")
SUB = DATA["sub"]
SC = DATA["scalars"]
MM = 0.001


def srgb_to_linear(c):
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]


def hexrgb(hex_):
    h = hex_.lstrip("#")
    return [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]


def rgba(hex_, k=1.0):
    r, g, b = srgb_to_linear(hexrgb(hex_))
    return (r * k, g * k, b * k, 1.0)


# the toy's colours and finishes (toy.json), plus the end card prop's (film.json cta.prop: colors, bodyColor)
TOY_SPEC = json.loads((FILM / FILM_JSON["toy"]).read_text())
# the prop's eyes take the toy's white and black when it has them (isnail's), else these
PROP = FILM_JSON["cta"].get("prop", {})
TOY = {"white": "#F3F1EC", "black": "#141416", **TOY_SPEC["colors"], **PROP.get("colors", {}), **({"snail": PROP["bodyColor"]} if "bodyColor" in PROP else {})}
FINISH = TOY_SPEC.get("finish", {})  # vinyl (default) | matte | soft | lens

# ── Scene ───────────────────────────────────────────────────────────────────
scene = bpy.context.scene
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
if ENGINE == "eevee":
    scene.render.engine = "BLENDER_EEVEE"
    scene.eevee.taa_render_samples = SAMPLES
else:
    scene.render.engine = "CYCLES"
    device.use(bpy, scene)  # OptiX, CUDA, HIP, oneAPI or Metal, whichever this computer has (engine/lib/device.py)
    scene.cycles.samples = SAMPLES
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.015
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    lighting.paths(scene)  # the bounces and caustics, the look-dev's too (engine/lib/look.py)
    # (keeping the scene between frames, use_persistent_data, was timed: 3.8 s a frame either way on an M3 Max)
scene.render.resolution_x, scene.render.resolution_y = FILM_JSON["format"].get("size", [1920, 1080])  # 16:9 or 9:16
scene.render.resolution_percentage = SCALE
scene.render.fps = DATA["fps"]
scene.frame_start = 1
scene.frame_end = DATA["frames"]
scene.render.use_motion_blur = "--no-blur" not in argv
scene.render.motion_blur_shutter = 0.5
scene.render.motion_blur_position = "CENTER"
scene.render.film_transparent = False
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA" if scene.render.film_transparent else "RGB"
scene.render.image_settings.color_depth = "8"
scene.render.image_settings.compression = 85
# the light (engine/lib/look.py: film.json "look", references/render.md "The light"), shared with the look-dev
LOOK = lighting.Look(FILM_JSON, arg, FILM)
lighting.view(scene, LOOK)
scene.view_settings.exposure = float(arg("--exposure", 0.0))
scene.render.use_persistent_data = True
lighting.world(bpy, scene, LOOK, sky=0.32)

root = bpy.data.objects.new("THREE", None)
scene.collection.objects.link(root)
root.rotation_euler = (math.pi / 2, 0, 0)
RIM = lighting.suns(bpy, scene, root, LOOK)

# ── Materials ───────────────────────────────────────────────────────────────
images = {}


def image(path, colorspace="sRGB"):
    if path not in images:
        img = bpy.data.images.load(str(ROOT / path))
        img.colorspace_settings.name = colorspace
        images[path] = img
    return images[path]


def new_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    return m, nt, nt.nodes.new("ShaderNodeOutputMaterial")


def principled(nt, base="#000000", rough=0.4, spec=0.5, coat=0.0, coat_rough=0.1):
    p = nt.nodes.new("ShaderNodeBsdfPrincipled")
    p.inputs["Base Color"].default_value = rgba(base)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Specular IOR Level"].default_value = spec
    p.inputs["Coat Weight"].default_value = coat
    p.inputs["Coat Roughness"].default_value = coat_rough
    return p


def tex_node(nt, img, extension="REPEAT"):
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = img
    t.interpolation = "Cubic"
    t.extension = extension
    return t


def value_node(nt, v=0.0):
    n = nt.nodes.new("ShaderNodeValue")
    n.outputs[0].default_value = v
    return n


keyed = []  # (scalar name, node tree, Value node, fn)
mats = {}
HALO_FLOORS = []  # (kind, node tree, node): the floors the halo behind the toy lights up
_edge = None


def edge_material():
    global _edge
    if _edge is None:
        _edge, nt, out = new_mat("slab_edge")
        p = principled(nt, "#121316", 0.32, 0.5)
        p.inputs["Metallic"].default_value = 0.3
        nt.links.new(p.outputs["BSDF"], out.inputs["Surface"])
    return _edge


def material(spec):
    key = json.dumps(spec, sort_keys=True)
    if key in mats:
        return mats[key]
    kind = spec["type"]
    m, nt, out = new_mat(kind + "_" + str(len(mats)))
    L = nt.links
    result = [m]
    if kind == "ui":
        p = principled(
            nt,
            "#030303",
            float(spec.get("rough", 0.3)),
            0.1,
            coat=float(spec.get("coat", 0.3)),
            coat_rough=float(spec.get("coatRough", 0.1)),
        )
        tex_path = spec.get("movie") or spec["image"]
        if spec.get("movie") and not (ROOT / tex_path).exists() and spec.get("movieSource") and (ROOT / spec["movieSource"]).exists():
            tex_path = spec["movieSource"]
        t = tex_node(nt, image(tex_path), "EXTEND")
        if spec.get("movie"):  # a film on the panel: it plays from frame "start", round and round (or holds last frame when cyclic is false)
            t.image.source = "MOVIE"
            t.image_user.frame_duration = spec["frames"]
            t.image_user.frame_start = spec.get("start", 1)
            t.image_user.use_cyclic = bool(spec.get("cyclic", True))
            t.image_user.use_auto_refresh = True
        L.new(t.outputs["Color"], p.inputs["Emission Color"])
        p.inputs["Emission Strength"].default_value = float(spec.get("emission", 1.0))
        L.new(p.outputs["BSDF"], out.inputs["Surface"])
        result = [m, edge_material()]
    elif kind == "sticker":
        t = tex_node(nt, image(spec["image"]), "CLIP")
        front = principled(nt, "#050505", 0.3, 0.2, coat=0.45, coat_rough=0.08)
        L.new(t.outputs["Color"], front.inputs["Emission Color"])
        front.inputs["Emission Strength"].default_value = 1.0
        back = principled(nt, "#EFEDE7", 0.6, 0.3)
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        side = nt.nodes.new("ShaderNodeMixShader")
        L.new(geo.outputs["Backfacing"], side.inputs["Fac"])
        L.new(front.outputs["BSDF"], side.inputs[1])
        L.new(back.outputs["BSDF"], side.inputs[2])
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        cut = nt.nodes.new("ShaderNodeMixShader")
        L.new(t.outputs["Alpha"], cut.inputs["Fac"])
        L.new(tr.outputs["BSDF"], cut.inputs[1])
        L.new(side.outputs["Shader"], cut.inputs[2])
        L.new(cut.outputs["Shader"], out.inputs["Surface"])
    elif kind == "toy" and spec["key"] == "paint":
        # a sculpted part: its colours and roughness are painted per vertex
        p = principled(nt, "#ffffff", 0.34, 0.5, coat=0.5, coat_rough=0.16)
        toyblend.vertex_paint(nt, p, spec.get("finish", "vinyl"))
        L.new(p.outputs["BSDF"], out.inputs["Surface"])
    elif kind == "toy" and FINISH.get(spec["key"]) in toyblend.MORE_FINISHES:
        p = principled(nt, TOY[spec["key"]], 0.34, 0.5)
        L.new(toyblend.finish(nt, p, FINISH[spec["key"]], rgba(TOY[spec["key"]])), out.inputs["Surface"])
    elif kind == "toy":
        k = spec["key"]
        fin = FINISH.get(k, "vinyl")
        lens, matte = fin == "lens", fin == "matte"
        p = principled(nt, TOY[k], 0.1 if lens else 0.55 if matte else 0.34, 0.5,
                       coat=1.0 if lens else 0.15 if matte else 0.5, coat_rough=0.03 if lens else 0.16)
        if fin == "soft":
            p.inputs["Subsurface Weight"].default_value = 0.08
            p.inputs["Subsurface Radius"].default_value = (0.004, 0.003, 0.003)
        if lens:
            p.inputs["Emission Color"].default_value = rgba(TOY[k])
            g = value_node(nt)
            mul = nt.nodes.new("ShaderNodeMath")
            mul.operation = "MULTIPLY_ADD"
            L.new(g.outputs[0], mul.inputs[0])
            mul.inputs[1].default_value = 1.6
            mul.inputs[2].default_value = 0.25
            L.new(mul.outputs[0], p.inputs["Emission Strength"])
            keyed.append(("glint", nt, g))
        if spec.get("paint"):
            toyblend.paint(nt, p, TOY, k, spec["paint"])
        L.new(p.outputs["BSDF"], out.inputs["Surface"])
    elif kind == "shine":
        e = nt.nodes.new("ShaderNodeEmission")
        e.inputs["Color"].default_value = rgba("#ffffff")
        g = value_node(nt)
        mul = nt.nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY_ADD"
        L.new(g.outputs[0], mul.inputs[0])
        mul.inputs[1].default_value = 7.0
        mul.inputs[2].default_value = 1.4
        L.new(mul.outputs[0], e.inputs["Strength"])
        keyed.append(("glint", nt, g))
        L.new(e.outputs["Emission"], out.inputs["Surface"])
    elif kind == "glass":
        if spec.get("clear") or spec.get("color"):
            col = spec.get("color", "#FFFFFF")
            p = principled(nt, col, float(spec.get("rough", 0.04)), 0.5, coat=1.0, coat_rough=0.02)
            p.inputs["Transmission Weight"].default_value = float(spec.get("transmission", 0.86))
            p.inputs["IOR"].default_value = float(spec.get("ior", 1.38))
            p.inputs["Emission Color"].default_value = rgba(col)
            p.inputs["Emission Strength"].default_value = float(spec.get("emit", 0.06))
        else:
            p = principled(nt, "#0b0c0f", 0.14, 0.6, coat=0.9, coat_rough=0.04)
            p.inputs["Metallic"].default_value = 0.2
        L.new(p.outputs["BSDF"], out.inputs["Surface"])
    elif kind == "bubble":  # translucent soap/crystal bubble: clear refractive core + luminous Fresnel rim on dark stages
        col = spec.get("color", "#FADCF0")
        p = principled(nt, col, float(spec.get("rough", 0.04)), 0.55, coat=1.0, coat_rough=0.02)
        p.inputs["Transmission Weight"].default_value = float(spec.get("transmission", 0.88))
        p.inputs["IOR"].default_value = float(spec.get("ior", 1.36))
        lw = nt.nodes.new("ShaderNodeLayerWeight")
        lw.inputs["Blend"].default_value = float(spec.get("blend", 0.35))
        rim = nt.nodes.new("ShaderNodeEmission")
        rim.inputs["Color"].default_value = rgba(spec.get("rimColor", col))
        rim.inputs["Strength"].default_value = float(spec.get("rim", 0.65))
        mx = nt.nodes.new("ShaderNodeMixShader")
        L.new(lw.outputs["Facing"], mx.inputs["Fac"])
        L.new(p.outputs["BSDF"], mx.inputs[1])
        L.new(rim.outputs["Emission"], mx.inputs[2])
        L.new(mx.outputs["Shader"], out.inputs["Surface"])
    elif kind == "screen":
        p = principled(nt, "#050506", 0.2, 0.4, coat=0.8, coat_rough=0.05)
        t = tex_node(nt, image(spec["image"]), "REPEAT")
        L.new(t.outputs["Color"], p.inputs["Emission Color"])
        p.inputs["Emission Strength"].default_value = float(spec.get("strength", 1.0))
        L.new(p.outputs["BSDF"], out.inputs["Surface"])
        g, gnt, gout = new_mat(kind + "_side_" + str(len(mats)))
        if spec.get("sides"):  # the 万 plate: glossy glass like the housing
            gp = principled(gnt, "#0b0c0f", 0.14, 0.6, coat=0.9, coat_rough=0.04)
        else:  # drum ends: matte, so they never mirror the next drum's digits
            gp = principled(gnt, "#060607", 0.85, 0.1)
        gnt.links.new(gp.outputs["BSDF"], gout.inputs["Surface"])
        result = [g, m] if spec.get("sides") else [m, g]
    elif kind == "type":  # 3D lettering and the 公众号 mark: glossy by default, satin when mounted on matte plaques
        p = principled(
            nt,
            spec["color"],
            float(spec.get("rough", 0.22)),
            0.5,
            coat=float(spec.get("coat", 0.8)),
            coat_rough=float(spec.get("coatRough", 0.05)),
        )
        p.inputs["Emission Color"].default_value = rgba(spec["color"])
        p.inputs["Emission Strength"].default_value = float(spec.get("emit", 0.0))
        if spec.get("glass") or spec.get("shine"):  # crystal lettering, as a logo's glassy facets: a hard shine (and light through it)
            p.inputs["Transmission Weight"].default_value = spec.get("glass") or 0.0
            p.inputs["Roughness"].default_value = 0.03
            p.inputs["IOR"].default_value = 1.45
            p.inputs["Coat Weight"].default_value = 1.0
            p.inputs["Coat Roughness"].default_value = 0.02
        if spec.get("metal") is not None:  # metal lettering (a trophy's chrome, a plaque's brass): its roughness
            p.inputs["Metallic"].default_value = 1.0
            p.inputs["Roughness"].default_value = spec["metal"]
        L.new(p.outputs["BSDF"], out.inputs["Surface"])
    elif kind == "paper":  # torn labels: matte paper with a little grain; `smooth: true` skips mottled bump noise on sky plaques
        if spec.get("smooth"):
            p = principled(nt, spec["color"], float(spec.get("rough", 0.72)), 0.25, coat=float(spec.get("coat", 0.03)))
            p.inputs["Emission Color"].default_value = rgba(spec["color"])
            p.inputs["Emission Strength"].default_value = float(spec.get("emit", 0.24))
            L.new(p.outputs["BSDF"], out.inputs["Surface"])
        else:
            tc = nt.nodes.new("ShaderNodeTexCoord")
            nz = nt.nodes.new("ShaderNodeTexNoise")
            nz.inputs["Scale"].default_value = 900.0
            nz.inputs["Detail"].default_value = 6.0
            L.new(tc.outputs["Object"], nz.inputs["Vector"])
            mr = nt.nodes.new("ShaderNodeMapRange")
            mr.inputs["To Min"].default_value = 0.88
            mr.inputs["To Max"].default_value = 1.04
            L.new(nz.outputs["Fac"], mr.inputs["Value"])
            tint = nt.nodes.new("ShaderNodeMix")
            tint.data_type = "RGBA"
            tint.blend_type = "MULTIPLY"
            tint.inputs["Factor"].default_value = 1.0
            tint.inputs[6].default_value = rgba(spec["color"])
            comb = nt.nodes.new("ShaderNodeCombineColor")
            for ch in ("Red", "Green", "Blue"):
                L.new(mr.outputs["Result"], comb.inputs[ch])
            L.new(comb.outputs["Color"], tint.inputs[7])
            bump = nt.nodes.new("ShaderNodeBump")
            bump.inputs["Strength"].default_value = 0.08
            L.new(nz.outputs["Fac"], bump.inputs["Height"])
            p = principled(nt, "#ffffff", 0.82, 0.3)
            L.new(tint.outputs[2], p.inputs["Base Color"])
            L.new(tint.outputs[2], p.inputs["Emission Color"])
            p.inputs["Emission Strength"].default_value = float(spec.get("emit", 0.12))
            L.new(bump.outputs["Normal"], p.inputs["Normal"])
            L.new(p.outputs["BSDF"], out.inputs["Surface"])
    elif kind in ("stage", "floor") and LOOK.stage.get("light"):  # a light stage: white paper, the toy's shadow on it
        lighting.light_floor(nt, LOOK, out)
    elif kind == "stage":  # the CTA floor: glass in the stage's tone that mirrors the line, fading out far away
        tc = nt.nodes.new("ShaderNodeTexCoord")
        grad = nt.nodes.new("ShaderNodeTexGradient")
        grad.gradient_type = "SPHERICAL"
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (0.45, 0.45, 0.45)
        L.new(tc.outputs["Object"], mp.inputs["Vector"])
        L.new(mp.outputs["Vector"], grad.inputs["Vector"])
        p = principled(
            nt,
            LOOK.stage["glass"],
            0.34,
            0.06 if ENGINE == "eevee" else 0.4,
            coat=0.02 if ENGINE == "eevee" else 0.25,
            coat_rough=0.3,
        )
        dark = nt.nodes.new("ShaderNodeBsdfDiffuse")
        dark.inputs["Color"].default_value = rgba(LOOK.stage["fade"])
        mx = nt.nodes.new("ShaderNodeMixShader")
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].color = (0, 0, 0, 1)
        ramp.color_ramp.elements[1].position = 0.55
        ramp.color_ramp.elements[1].color = (1, 1, 1, 1)
        L.new(grad.outputs["Fac"], ramp.inputs["Fac"])
        L.new(ramp.outputs["Color"], mx.inputs["Fac"])
        L.new(dark.outputs["BSDF"], mx.inputs[1])
        L.new(p.outputs["BSDF"], mx.inputs[2])
        L.new(mx.outputs["Shader"], out.inputs["Surface"])
        HALO_FLOORS.append(("stage", nt, out))
    elif kind == "glow":
        e = nt.nodes.new("ShaderNodeEmission")
        e.inputs["Color"].default_value = rgba(spec["color"])
        e.inputs["Strength"].default_value = float(spec.get("strength", spec.get("emit", 1.0)))
        L.new(e.outputs["Emission"], out.inputs["Surface"])
    elif kind == "cover":
        tc = nt.nodes.new("ShaderNodeTexCoord")
        tc.object = objs["wall"]
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (1 / WALL_W, 1 / WALL_H, 1)
        mp.inputs["Location"].default_value = (0.5, 0, 0)
        L.new(tc.outputs["Object"], mp.inputs["Vector"])
        ta = tex_node(nt, image("assets/cover-wall.png"), "EXTEND")
        tb = tex_node(nt, image("assets/cover-full.png"), "EXTEND")
        L.new(mp.outputs["Vector"], ta.inputs["Vector"])
        L.new(mp.outputs["Vector"], tb.inputs["Vector"])
        mixv = value_node(nt, 1.0)
        keyed.append(("coverMix", nt, mixv))
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type = "RGBA"
        L.new(mixv.outputs[0], mx.inputs["Factor"])
        L.new(ta.outputs["Color"], mx.inputs[6])
        L.new(tb.outputs["Color"], mx.inputs[7])
        col = mx.outputs[2]
        # sides of the pushed-out pieces: the same paper, in shade
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        L.new(tc.outputs["Normal"], sep.inputs["Vector"])
        ab = nt.nodes.new("ShaderNodeMath")
        ab.operation = "ABSOLUTE"
        L.new(sep.outputs["Z"], ab.inputs[0])
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs["From Min"].default_value = 0.35
        mr.inputs["From Max"].default_value = 0.85
        mr.inputs["To Min"].default_value = 0.5
        L.new(ab.outputs[0], mr.inputs["Value"])
        shade = nt.nodes.new("ShaderNodeMix")
        shade.data_type = "RGBA"
        shade.blend_type = "MULTIPLY"
        shade.inputs["Factor"].default_value = 1.0
        L.new(col, shade.inputs[6])
        comb = nt.nodes.new("ShaderNodeCombineColor")
        for ch in ("Red", "Green", "Blue"):
            L.new(mr.outputs["Result"], comb.inputs[ch])
        L.new(comb.outputs["Color"], shade.inputs[7])
        flat = value_node(nt, 0.0)
        keyed.append(("coverFlat", nt, flat))
        # lit paper → the flat picture: base fades out, emission takes over
        lit = nt.nodes.new("ShaderNodeMix")
        lit.data_type = "RGBA"
        L.new(flat.outputs[0], lit.inputs["Factor"])
        L.new(shade.outputs[2], lit.inputs[6])
        lit.inputs[7].default_value = (0, 0, 0, 1)
        p = principled(nt, "#ffffff", 0.72, 0.3, coat=0.06, coat_rough=0.3)
        L.new(lit.outputs[2], p.inputs["Base Color"])
        L.new(shade.outputs[2], p.inputs["Emission Color"])
        em = nt.nodes.new("ShaderNodeMath")
        em.operation = "MULTIPLY_ADD"
        L.new(flat.outputs[0], em.inputs[0])
        em.inputs[1].default_value = 0.7
        em.inputs[2].default_value = 0.3
        L.new(em.outputs[0], p.inputs["Emission Strength"])
        L.new(p.outputs["BSDF"], out.inputs["Surface"])
        result = [m, edge_material()]
    elif kind == "beam":  # light seen in the air or on the floor (a stage spot's cone, its pool): glows by the
        # picture's alpha, clear elsewhere
        tx = tex_node(nt, image(spec["image"]), "CLIP")
        e = nt.nodes.new("ShaderNodeEmission")
        e.inputs["Color"].default_value = rgba(spec.get("color", "#FFFFFF"))
        e.inputs["Strength"].default_value = spec.get("strength", 1.0)
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        mix = nt.nodes.new("ShaderNodeMixShader")
        L.new(tx.outputs["Alpha"], mix.inputs["Fac"])
        L.new(tr.outputs["BSDF"], mix.inputs[1])
        L.new(e.outputs["Emission"], mix.inputs[2])
        L.new(mix.outputs["Shader"], out.inputs["Surface"])
    elif kind == "card2d":  # the 2D mascot sticker: the cover's own shading, cut out by alpha
        tx = tex_node(nt, image(spec["image"]), "CLIP")
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        flat = value_node(nt, 0.0)
        keyed.append(("coverFlat", nt, flat))
        lit = nt.nodes.new("ShaderNodeMix")
        lit.data_type = "RGBA"
        L.new(flat.outputs[0], lit.inputs["Factor"])
        L.new(tx.outputs["Color"], lit.inputs[6])
        lit.inputs[7].default_value = (0, 0, 0, 1)
        p = principled(nt, "#ffffff", 0.72, 0.3, coat=0.06, coat_rough=0.3)
        L.new(lit.outputs[2], p.inputs["Base Color"])
        L.new(tx.outputs["Color"], p.inputs["Emission Color"])
        em = nt.nodes.new("ShaderNodeMath")
        em.operation = "MULTIPLY_ADD"
        L.new(flat.outputs[0], em.inputs[0])
        em.inputs[1].default_value = 0.7
        em.inputs[2].default_value = 0.3
        L.new(em.outputs[0], p.inputs["Emission Strength"])
        back = principled(nt, "#EFEDE7", 0.6, 0.3)
        side = nt.nodes.new("ShaderNodeMixShader")
        L.new(geo.outputs["Backfacing"], side.inputs["Fac"])
        L.new(p.outputs["BSDF"], side.inputs[1])
        L.new(back.outputs["BSDF"], side.inputs[2])
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        cut = nt.nodes.new("ShaderNodeMixShader")
        L.new(tx.outputs["Alpha"], cut.inputs["Fac"])
        L.new(tr.outputs["BSDF"], cut.inputs[1])
        L.new(side.outputs["Shader"], cut.inputs[2])
        L.new(cut.outputs["Shader"], out.inputs["Surface"])
    elif kind == "cover2":  # the pinned cover: one picture, mapped in wall2's space
        tc = nt.nodes.new("ShaderNodeTexCoord")
        tc.object = objs["wall2"]
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (1 / spec["w"], 1 / spec["h"], 1)
        mp.inputs["Location"].default_value = (0.5, 0, 0)
        L.new(tc.outputs["Object"], mp.inputs["Vector"])
        tx = tex_node(nt, image(FILM_JSON["posts"]["pinned"]["cover"]), "EXTEND")
        L.new(mp.outputs["Vector"], tx.inputs["Vector"])
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        L.new(tc.outputs["Normal"], sep.inputs["Vector"])
        ab = nt.nodes.new("ShaderNodeMath")
        ab.operation = "ABSOLUTE"
        L.new(sep.outputs["Z"], ab.inputs[0])
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs["From Min"].default_value = 0.35
        mr.inputs["From Max"].default_value = 0.85
        mr.inputs["To Min"].default_value = 0.5
        L.new(ab.outputs[0], mr.inputs["Value"])
        comb = nt.nodes.new("ShaderNodeCombineColor")
        for ch in ("Red", "Green", "Blue"):
            L.new(mr.outputs["Result"], comb.inputs[ch])
        shade = nt.nodes.new("ShaderNodeMix")
        shade.data_type = "RGBA"
        shade.blend_type = "MULTIPLY"
        shade.inputs["Factor"].default_value = 1.0
        L.new(tx.outputs["Color"], shade.inputs[6])
        L.new(comb.outputs["Color"], shade.inputs[7])
        p = principled(nt, "#ffffff", 0.72, 0.3, coat=0.06, coat_rough=0.3)
        L.new(shade.outputs[2], p.inputs["Base Color"])
        L.new(shade.outputs[2], p.inputs["Emission Color"])
        p.inputs["Emission Strength"].default_value = 0.3
        L.new(p.outputs["BSDF"], out.inputs["Surface"])
        result = [m, edge_material()]
    elif kind == "flake":
        info = nt.nodes.new("ShaderNodeObjectInfo")
        p = principled(nt, "#ffffff", 0.45, 0.5, coat=0.3)
        L.new(info.outputs["Color"], p.inputs["Base Color"])
        L.new(info.outputs["Color"], p.inputs["Emission Color"])
        p.inputs["Emission Strength"].default_value = 0.2
        L.new(p.outputs["BSDF"], out.inputs["Surface"])
    elif kind == "spark":
        info = nt.nodes.new("ShaderNodeObjectInfo")
        e = nt.nodes.new("ShaderNodeEmission")
        L.new(info.outputs["Color"], e.inputs["Color"])
        e.inputs["Strength"].default_value = spec["strength"]
        L.new(e.outputs["Emission"], out.inputs["Surface"])
    elif kind == "floor":
        e = nt.nodes.new("ShaderNodeEmission")
        tc = nt.nodes.new("ShaderNodeTexCoord")
        grad = nt.nodes.new("ShaderNodeTexGradient")
        grad.gradient_type = "SPHERICAL"
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (0.4, 0.4, 0.4)
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        cr = ramp.color_ramp
        cr.elements[0].color = rgba(LOOK.stage["floorEdge"])
        cr.elements[1].color = rgba(LOOK.stage["floorMid"])
        cr.elements.new(0.55).color = rgba(LOOK.stage["floorRing"])
        L.new(tc.outputs["Object"], mp.inputs["Vector"])
        L.new(mp.outputs["Vector"], grad.inputs["Vector"])
        L.new(grad.outputs["Fac"], ramp.inputs["Fac"])
        L.new(ramp.outputs["Color"], e.inputs["Color"])
        L.new(e.outputs["Emission"], out.inputs["Surface"])
        HALO_FLOORS.append(("floor", nt, e))
    elif kind == "blob":
        p = principled(nt, "#000000", 0.6, 0.0)
        tc = nt.nodes.new("ShaderNodeTexCoord")
        grad = nt.nodes.new("ShaderNodeTexGradient")
        grad.gradient_type = "SPHERICAL"
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Location"].default_value = (-1, -1, 0)
        mp.inputs["Scale"].default_value = (2, 2, 1)
        L.new(tc.outputs["UV"], mp.inputs["Vector"])
        L.new(mp.outputs["Vector"], grad.inputs["Vector"])
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].color = (0, 0, 0, 1)
        ramp.color_ramp.elements[1].position = 0.9
        ramp.color_ramp.elements[1].color = (0.8, 0.8, 0.8, 1)
        L.new(grad.outputs["Fac"], ramp.inputs["Fac"])
        k = nt.nodes.new("ShaderNodeMath")
        k.operation = "MULTIPLY"
        L.new(ramp.outputs["Color"], k.inputs[0])
        L.new(k.outputs["Value"], p.inputs["Alpha"])
        L.new(p.outputs["BSDF"], out.inputs["Surface"])
        keyed.append(("blob", nt, k))
    else:
        raise ValueError(kind)
    if spec.get("sampled") is False:
        # a glow that only shows itself (a lit facet on the toy, a line of light, a picture card beside it): not
        # sampled as a light, or Cycles spends the toy's light samples on it and the toy, a few mm behind it, comes
        # out dark and blotched on some frames
        for mm in result:
            mm.cycles.emission_sampling = "NONE"
    mats[key] = result
    return result


# ── Geometry ────────────────────────────────────────────────────────────────
def mesh_from(name, verts, faces, uvs=None, mat_index=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    if uvs is not None:
        layer = me.uv_layers.new(name="UVMap")
        for poly in me.polygons:
            for li in poly.loop_indices:
                vi = me.loops[li].vertex_index
                layer.data[li].uv = uvs[vi] if not callable(uvs) else uvs(poly, vi)
    if mat_index:
        for i, poly in enumerate(me.polygons):
            poly.material_index = mat_index(i, poly)
    me.update()
    return me


def box_faces():
    return [(0, 4, 6, 2), (1, 3, 7, 5), (0, 1, 5, 4), (2, 6, 7, 3), (0, 2, 3, 1), (4, 5, 7, 6)]


def box_verts(x0, x1, y0, y1, z0, z1):
    return [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]


def round_box_mesh(name, size, radius):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= size[0]
        v.co.y *= size[1]
        v.co.z *= size[2]
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(radius, min(size) / 2 - 1e-5), segments=5, profile=0.5, affect="EDGES")
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    me.set_sharp_from_angle(angle=math.radians(30))
    return me


def sphere_mesh(name, r=(1, 1, 1), u=40, v=24):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=1.0)
    for vt in bm.verts:
        vt.co.x *= r[0]
        vt.co.y *= r[1]
        vt.co.z *= r[2]
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    return me


def arc_mesh(name, R, r, arc):
    n, m = 24, 12
    verts, faces = [], []
    for i in range(n + 1):
        th = arc * i / n
        for j in range(m):
            ph = 2 * math.pi * j / m
            verts.append(((R + r * math.cos(ph)) * math.cos(th), (R + r * math.cos(ph)) * math.sin(th), r * math.sin(ph)))
    for i in range(n):
        for j in range(m):
            a, b = i * m + j, i * m + (j + 1) % m
            faces.append((a, b, b + m, a + m))
    me = mesh_from(name, verts, faces)
    me.shade_smooth()
    return me


def octa_mesh(name, r):
    verts = [(r, 0, 0), (-r, 0, 0), (0, r, 0), (0, -r, 0), (0, 0, r), (0, 0, -r)]
    faces = [(0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)]
    return mesh_from(name, verts, faces)


def drum_mesh(name, r, w, n=72):
    # axis along x; angle a from the front (+z) towards the top (+y); v grows as a falls
    verts, faces, uv = [], [], {}
    for j in range(n + 1):
        a = math.pi / 10 - j * 2 * math.pi / n
        for i, x in enumerate((-w / 2, w / 2)):
            verts.append((x, r * math.sin(a), r * math.cos(a)))
            uv[len(verts) - 1] = (i, j / n)
    for j in range(n):
        a, b = 2 * j, 2 * (j + 1)
        faces.append((a, a + 1, b + 1, b))
    caps = []
    for i, x in enumerate((-w / 2, w / 2)):
        c0 = len(verts)
        for j in range(n):
            a = 2 * math.pi * j / n
            verts.append((x * 1.0, r * 0.999 * math.sin(a), r * 0.999 * math.cos(a)))
            uv[len(verts) - 1] = (0, 0)
        ring = list(range(c0, c0 + n))
        caps.append(tuple(ring if i else ring[::-1]))
    faces += caps
    me = mesh_from(name, verts, faces, uvs=lambda poly, vi: uv[vi], mat_index=lambda i, p: 1 if len(p.vertices) > 4 else 0)
    for p in me.polygons:
        p.use_smooth = len(p.vertices) == 4
    # make sure the side faces point outwards
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    return me


def wall_slab_mesh(name, w, h, d):
    verts = box_verts(-w / 2, w / 2, 0, h, -d, 0)
    faces = box_faces()
    front = 5  # (4, 5, 7, 6): z = 0
    me = mesh_from(name, verts, faces, mat_index=lambda i, p: 0 if i == front else 1)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    return me


mesh_cache = {}


def build_geo(o):
    g = o["geo"]
    t = g["type"]
    if t in ("octa",) or (t in ("box", "ellipsoid") and o["mat"]["type"] == "flake"):
        key = (t, json.dumps(g, sort_keys=True), json.dumps(o["mat"], sort_keys=True))
        if key not in mesh_cache:
            me = octa_mesh(o["name"], g["r"]) if t == "octa" else sphere_mesh(o["name"], g["r"], 16, 10) if t == "ellipsoid" else round_box_mesh(o["name"], g["size"], 0.0002)
            for mat in material(o["mat"]):
                me.materials.append(mat)
            mesh_cache[key] = me
        return mesh_cache[key]
    if t == "roundBox":
        me = round_box_mesh(o["name"], g["size"], g["radius"])
    elif t == "ellipsoid":
        me = sphere_mesh(o["name"], g["r"])
    elif t == "arc":
        me = arc_mesh(o["name"], g["radius"], g["tube"], g["arc"])
    elif t in ("blob", "tube", "prism", "loop", "plate", "mesh"):
        me = toyblend.part_mesh(o["name"], g, FILM)
    elif t == "uiBox":
        x0, y0, w, h = g["rect"]
        ux, uy, uw, uh = g["uvRect"]
        W, H = g["img"]["w"], g["img"]["h"]
        th = g["thickness"]
        verts = box_verts(x0 * MM, (x0 + w) * MM, -th, 0, y0 * MM, (y0 + h) * MM)
        uvs = [((ux + (v[0] / MM - x0)) / W, 1 - (uy + (v[2] / MM - y0)) / H) for v in verts]
        me = mesh_from(o["name"], verts, box_faces(), uvs, mat_index=lambda i, p: 0 if i == 3 else 1)
    elif t == "plane":
        w, h = g["w"], g["h"]
        if g.get("flat"):
            u0, v0, u1, v1 = g["uvB"]
            verts = [(-w / 2, 0, h / 2), (w / 2, 0, h / 2), (w / 2, 0, -h / 2), (-w / 2, 0, -h / 2)]
            uvs = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
        else:
            verts = [(-w / 2, -h / 2, 0), (w / 2, -h / 2, 0), (w / 2, h / 2, 0), (-w / 2, h / 2, 0)]
            uvs = [(0, 0), (1, 0), (1, 1), (0, 1)]
        me = mesh_from(o["name"], verts, [(0, 1, 2, 3)], uvs)
    elif t == "box":
        sx, sy, sz = g["size"]
        verts = box_verts(-sx / 2, sx / 2, -sy / 2, sy / 2, -sz / 2, sz / 2)
        if g.get("frontImage"):
            uvs = [((v[0] + sx / 2) / sx, (v[1] + sy / 2) / sy) for v in verts]
            me = mesh_from(o["name"], verts, box_faces(), uvs, mat_index=lambda i, p: 1 if i == 5 else 0)
        else:
            me = mesh_from(o["name"], verts, box_faces())
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
    elif t == "drum":
        me = drum_mesh(o["name"], g["r"], g["w"])
    elif t == "wallSlab":
        me = wall_slab_mesh(o["name"], g["w"], g["h"], g["d"])
    else:
        raise ValueError(t)
    for mat in material(o["mat"]) if o.get("mat") else []:
        me.materials.append(mat)
    return me


def ring_curve(name, rings, g):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "2D"
    cu.fill_mode = "BOTH"
    cu.extrude = g["depth"] / 2
    cu.bevel_depth = g.get("bevel", 0.0005)
    cu.bevel_resolution = 2
    cu.resolution_u = 1
    for ring in rings:
        sp = cu.splines.new("POLY")
        sp.points.add(len(ring) - 1)
        for p, (x, y) in zip(sp.points, ring):
            p.co = (x, y, 0, 1)
        sp.use_cyclic_u = True
    return cu


def inside(pt, ring):
    """Ray casting: whether pt is inside the closed ring."""
    x, y = pt
    c = False
    for i in range(len(ring)):
        (x0, y0), (x1, y1) = ring[i - 1], ring[i]
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            c = not c
    return c


def islands(rings):
    """The rings grouped into islands: an outer ring (inside an even number of others) and the holes right inside
    it. Blender's fill decides the holes of all a curve's rings at once, and two islands side by side can fool it
    into taking one for a hole of the other: 优's 亻 touches its 尤 at a point, and most of 亻 went unfilled. A
    ring is inside another when most of its points are. When a font supplies signed outer/hole contours (positive AND
    negative shoelace areas, as in PingFang SC's 默 where positive 丶/丿 strokes sit inside 黑's box), same-sign
    strokes stay independent solid islands instead of XOR-cutting slits out of the enclosing frame."""
    sareas = [0.5 * sum(r[i - 1][0] * r[i][1] - r[i][0] * r[i - 1][1] for i in range(len(r))) for r in rings]
    area = lambda idx: abs(sareas[idx])  # noqa: E731
    has_signed_holes = any(a > 1e-9 for a in sareas) and any(a < -1e-9 for a in sareas)
    outer_sign = (1 if sareas[max(range(len(rings)), key=area)] >= 0 else -1) if rings else 1
    box = [(min(x for x, _ in r), min(y for _, y in r), max(x for x, _ in r), max(y for _, y in r)) for r in rings]
    def within(i, j):  # (two dozen of its points are enough to tell)
        a, b = box[i], box[j]
        if a[0] < b[0] or a[1] < b[1] or a[2] > b[2] or a[3] > b[3]:
            return False
        pts = rings[i][:: max(1, len(rings[i]) // 24)]
        return sum(inside(p, rings[j]) for p in pts) > len(pts) / 2
    holders = [[j for j in range(len(rings)) if j != i and within(i, j)] for i in range(len(rings))]
    if has_signed_holes:
        groups = {i: [rings[i]] for i in range(len(rings)) if sareas[i] * outer_sign >= 0}
        for i, h in enumerate(holders):
            if sareas[i] * outer_sign < 0:
                outer_h = [j for j in h if j in groups]
                own = min(outer_h, key=area, default=None)
                (groups[own] if own is not None else groups.setdefault(i, [])).append(rings[i])
        return list(groups.values())
    groups = {i: [rings[i]] for i, h in enumerate(holders) if len(h) % 2 == 0}
    for i, h in enumerate(holders):
        if len(h) % 2:
            own = min((j for j in h if j in groups), key=area, default=None)
            (groups[own] if own is not None else groups.setdefault(i, [])).append(rings[i])
    return list(groups.values())


def bevel_spiked(rings, me, bevel):
    """True when Blender's 2D curve bevel shot a miter spike past the glyph's outline (a near-180° hairpin corner
    in a CJK font can send a vertex metres across the frame with no bevel miter limit)."""
    if bevel <= 0 or not rings or not me.vertices:
        return False
    xs = [p[0] for r in rings for p in r]
    ys = [p[1] for r in rings for p in r]
    if not xs:
        return False
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    pad = max(bevel * 4.0, 0.002)
    for v in me.vertices:
        if v.co.x < x0 - pad or v.co.x > x1 + pad or v.co.y < y0 - pad or v.co.y > y1 + pad:
            return True
    return False


def filled(bm, name, rings, g):
    """The rings filled and extruded (as a curve, its holes cut) into the mesh being built.
    If curve bevel shoots a miter spike outside the outline, falls back to bevel=0 for this island."""
    cu = ring_curve(name, rings, g)
    tmp = bpy.data.objects.new(cu.name, cu)
    bpy.context.scene.collection.objects.link(tmp)
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bevel = g.get("bevel", 0.0005)
    if bevel > 0 and bevel_spiked(rings, me, bevel):
        print(f"! {name}: curve bevel ({bevel:.4g}) spiked past outline; rendered flat-edged", flush=True)
        bpy.data.meshes.remove(me)
        cu.bevel_depth = 0.0
        me = bpy.data.meshes.new_from_object(tmp.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bm.from_mesh(me)
    bpy.data.objects.remove(tmp)
    bpy.data.curves.remove(cu)
    bpy.data.meshes.remove(me)


def grown_plate(name, g):
    """A letter's edge: the letter grown evenly by g["grow"] all round, round at its corners (the letter filled, a
    slab along every edge of its outline, a round post at every corner), a flat plate g["depth"] thick. Where two
    letters' plates meet they lie in one plane: one even band round the line, no seam and no dome."""
    r, d = g["grow"], g["depth"]
    bm = bmesh.new()
    for k, rings in enumerate(islands(g["rings"])):
        filled(bm, f"{name}.{k}", rings, {**g, "bevel": 0})
    disc = [(math.cos(2 * math.pi * i / 12) * r, math.sin(2 * math.pi * i / 12) * r) for i in range(12)]

    def prism(pts):
        top = [bm.verts.new((x, y, d / 2)) for x, y in pts]
        bot = [bm.verts.new((x, y, -d / 2)) for x, y in pts]
        bm.faces.new(top)
        bm.faces.new(bot[::-1])
        for i in range(len(pts)):
            j = (i + 1) % len(pts)
            bm.faces.new((bot[i], bot[j], top[j], top[i]))
    for ring in g["rings"]:
        pts = []
        for p in ring:  # a corner every third of the reach is enough: the posts overlap
            if not pts or math.hypot(p[0] - pts[-1][0], p[1] - pts[-1][1]) > r * 0.35:
                pts.append(p)
        for i, (x1, y1) in enumerate(pts):
            prism([(x1 + cx, y1 + cy) for cx, cy in disc])
            x0, y0 = pts[i - 1]
            L = math.hypot(x1 - x0, y1 - y0)
            if L > 1e-9:
                nx, ny = -(y1 - y0) / L * r, (x1 - x0) / L * r
                prism([(x0 - nx, y0 - ny), (x1 - nx, y1 - ny), (x1 + nx, y1 + ny), (x0 + nx, y0 + ny)])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    data = bpy.data.meshes.new(name)
    bm.to_mesh(data)
    bm.free()
    return data


def curve_piece(o):
    """Lettering or a cover piece: its outline rings filled, extruded and bevelled. One island is a curve as
    ever; several are each filled on their own and joined into one mesh. A letter's edge (geo.grow) is a flat
    plate, the letter grown all round (grown_plate)."""
    g = o["geo"]
    if g.get("grow"):
        data = grown_plate(o["name"], g)
        for mat in material(o["mat"]):
            data.materials.append(mat)
        return data
    parts = islands(g["rings"])
    side = (o.get("mat") or {}).get("side")  # its sides and bevel in a colour of their own (a glass face, a blue edge)
    if len(parts) <= 1 and not side:
        data = ring_curve(o["name"], g["rings"], g)
        bevel = g.get("bevel", 0.0005)
        if bevel > 0:
            tmp = bpy.data.objects.new(o["name"] + ".chk", data)
            bpy.context.scene.collection.objects.link(tmp)
            me = bpy.data.meshes.new_from_object(tmp.evaluated_get(bpy.context.evaluated_depsgraph_get()))
            spiked = bevel_spiked(g["rings"], me, bevel)
            bpy.data.objects.remove(tmp)
            bpy.data.meshes.remove(me)
            if spiked:
                print(f"! {o['name']}: curve bevel ({bevel:.4g}) spiked past outline; rendered flat-edged", flush=True)
                data.bevel_depth = 0.0
    else:
        bm = bmesh.new()
        for k, rings in enumerate(parts):
            filled(bm, f"{o['name']}.{k}", rings, g)
        data = bpy.data.meshes.new(o["name"])
        bm.to_mesh(data)
        bm.free()
    for mat in material(o["mat"]):
        data.materials.append(mat)
    if side:
        data.materials.append(material({"type": "type", "color": side, "emit": 0})[0])
        edge = len(data.materials) - 1
        for f in data.polygons:  # all but the faces that look straight out (front and back) take the edge
            if abs(f.normal.z) < 0.9:
                f.material_index = edge
    return data


# ── Keys straight into the F-curves ─────────────────────────────────────────
_bags = {}


def channelbag(idblock):
    if idblock.as_pointer() in _bags:
        return _bags[idblock.as_pointer()]
    idblock.animation_data_create()
    act = bpy.data.actions.new(idblock.name + "_act")
    idblock.animation_data.action = act
    slot = idblock.animation_data.action_slot
    if slot is None:
        slot = act.slots.new(id_type=idblock.id_type, name=idblock.name)
        idblock.animation_data.action_slot = slot
    _bags[idblock.as_pointer()] = anim_utils.action_ensure_channelbag_for_slot(act, slot)
    return _bags[idblock.as_pointer()]


LINEAR = bpy.types.Keyframe.bl_rna.properties["interpolation"].enum_items["LINEAR"].value


CONSTANT = bpy.types.Keyframe.bl_rna.properties["interpolation"].enum_items["CONSTANT"].value


def curve(cb, path, index, frames, values, interp=LINEAR):
    fc = cb.fcurves.new(path, index=index)
    n = len(frames)
    fc.keyframe_points.add(n)
    co = np.empty(2 * n, dtype=np.float32)
    co[0::2] = frames
    co[1::2] = values
    fc.keyframe_points.foreach_set("co", co)
    fc.keyframe_points.foreach_set("interpolation", np.full(n, interp, dtype=np.int32))
    fc.update()


def set_trs(ob, tr):
    ob.location = tr[0:3]
    ob.rotation_quaternion = (tr[6], tr[3], tr[4], tr[5])
    ob.scale = tr[7:10]


# ── Objects ─────────────────────────────────────────────────────────────────
WALL_W = WALL_H = None
for o in DATA["objects"]:
    if o["geo"] and o["geo"]["type"] == "wallSlab":
        WALL_W, WALL_H = o["geo"]["w"], o["geo"]["h"]
objs = {"root": root}
t0 = time.time()
for o in DATA["objects"]:
    name = o["name"]
    if o.get("camera"):
        cam = bpy.data.cameras.new("Camera")
        cam.sensor_fit = "VERTICAL"
        cam.sensor_height = 24
        cam.clip_start = 0.005
        cam.clip_end = 40
        cam.dof.use_dof = True
        cam.dof.aperture_blades = 7
        ob = bpy.data.objects.new("Camera", cam)
        scene.camera = ob
    elif o.get("light"):
        ld = bpy.data.lights.new(name, "POINT")
        ld.shadow_soft_size = 0.02
        ld.energy = 0
        ob = bpy.data.objects.new(name, ld)
        ob.visible_glossy = False
    elif o["geo"] is None:
        ob = bpy.data.objects.new(name, None)
    elif o["geo"]["type"] == "curve":
        ob = bpy.data.objects.new(name, curve_piece(o))
    else:
        ob = bpy.data.objects.new(name, build_geo(o))
    scene.collection.objects.link(ob)
    ob.parent = objs[o["parent"]]
    ob.rotation_mode = "QUATERNION"
    set_trs(ob, o["tr"])
    objs[name] = ob
    if name.startswith(("strip_", "blob")):
        ob.visible_shadow = name.startswith("strip_")
    if (o.get("mat") or {}).get("shadow") is False:
        ob.visible_shadow = False
print(f"objects built in {time.time() - t0:.1f}s", flush=True)

t0 = time.time()
STEP = {o["name"] for o in DATA["objects"] if o.get("step")}  # digits that swap: no in-between
for name, keys in DATA["tracks"].items():
    ob = objs[name]
    k = np.asarray(keys, dtype=np.float64)
    frames = 1 + k[:, 0] / SUB
    set_trs(ob, k[0, 1:])
    cb = channelbag(ob)
    it = CONSTANT if name in STEP else LINEAR
    for i in range(3):
        curve(cb, "location", i, frames, k[:, 1 + i], it)
    for i, c in enumerate((7, 4, 5, 6)):  # w x y z
        curve(cb, "rotation_quaternion", i, frames, k[:, c], it)
    for i in range(3):
        curve(cb, "scale", i, frames, k[:, 8 + i], it)
    if name in DATA["colors"]:
        ck = np.asarray(DATA["colors"][name], dtype=np.float64)
        cf = 1 + ck[:, 0]
        lin = np.where(ck[:, 1:4] <= 0.04045, ck[:, 1:4] / 12.92, ((ck[:, 1:4] + 0.055) / 1.055) ** 2.4)
        for i in range(3):
            curve(cb, "color", i, cf, lin[:, i])
        curve(cb, "color", 3, cf, ck[:, 4])
print(f"object keys in {time.time() - t0:.1f}s", flush=True)

# the rim follows the camera (not in the classic look): it comes from behind the toy as the camera sees it,
# and from above, so it outlines the head and shoulders in every shot, whichever way the camera turns
if not LOOK.classic and "camera" in DATA["tracks"]:
    k = np.asarray(DATA["tracks"]["camera"], dtype=np.float64)
    x, y, z, w = k[:, 4:8].T
    away = -np.stack([2 * (x * z + w * y), 2 * (y * z - w * x), 1 - 2 * (x * x + y * y)], axis=1)  # the camera's -z
    rots, prev = [], None
    for d in away:
        r = lighting.rim_behind(d)
        if prev is not None and r.dot(prev) < 0:
            r.negate()  # the shorter way between keys
        rots.append(r)
        prev = r
    RIM.rotation_mode = "QUATERNION"
    cb = channelbag(RIM)
    for i in range(4):  # w x y z
        curve(cb, "rotation_quaternion", i, 1 + k[:, 0] / SUB, np.array([r[i] for r in rots]))

cam = objs["camera"].data
cb = channelbag(cam)
fr = 1 + np.arange(DATA["samples"]) / SUB
curve(cb, "lens", 0, fr, 12 / np.tan(np.radians(np.asarray(SC["fov"])) / 2))
curve(cb, "dof.focus_distance", 0, fr, np.asarray(SC["focus"]))
curve(cb, "dof.aperture_fstop", 0, fr, np.asarray(SC["fstop"]))

ff = 1 + np.arange(DATA["frames"])
for name, nt, node in keyed:
    sock = node.outputs[0] if node.bl_idname == "ShaderNodeValue" else node.inputs[1]
    path = f'nodes["{node.name}"].outputs[0].default_value' if node.bl_idname == "ShaderNodeValue" else f'nodes["{node.name}"].inputs[1].default_value'
    curve(channelbag(nt), path, 0, ff, np.asarray(SC[name]))
ld = objs["fx"].data
cb = channelbag(ld)
curve(cb, "energy", 0, ff, np.asarray(SC["fx_energy"]))
cols = np.asarray(SC["fx_color"])
for i in range(3):
    curve(cb, "color", i, ff, cols[:, i])

# ── the halo behind the toy: a dark toy on a mid stage (engine/lib/colors.py halo_for) ──
# A soft round pool of light on whatever lies behind the toy as the camera sees it: the sky and the floors
# brighten round the toy's place in the frame, as big as the toy is there, so its dark reads against a lighter
# ground while the stage elsewhere, the lettering and the covers keep their own tones. It lights nothing (camera
# rays only). film.json look.halo: { "color", "size": its radius in the toy's heights, "floor": how much of it the
# floors take }, or false; --halo-color, --halo-size, --halo-floor try one on a few frames.
HALO = dict(LOOK.halo or {})
for key in ("color", "size", "floor"):
    if f"--halo-{key}" in argv:
        HALO[key] = arg(f"--halo-{key}", None)
if HALO and not LOOK.stage.get("light"):
    W_, H_ = FILM_JSON["format"]["size"]
    ASPECT = W_ / H_
    TOY_H = float(json.loads((ROOT / FILM_JSON.get("toy", "toy.json")).read_text()).get("height", 0.12))
    hf = 1 + np.arange(DATA["frames"])

    def at_frames(name):
        k = np.asarray(DATA["tracks"][name], dtype=np.float64)
        return np.stack([np.interp(hf, 1 + k[:, 0] / SUB, k[:, i]) for i in range(1, 11)], axis=1)

    def qrot(q, v):  # q (n, 4) as x y z w
        q = q / np.linalg.norm(q, axis=1, keepdims=True)
        u, w = q[:, :3], q[:, 3:4]
        v = np.broadcast_to(np.asarray(v, dtype=np.float64), u.shape)
        t = 2 * np.cross(u, v)
        return v + w * t + np.cross(u, t)

    cam, hero = at_frames("camera"), at_frames("hero")
    s = hero[:, 8]
    rel = hero[:, :3] + qrot(hero[:, 3:7], [0, TOY_H / 2, 0]) * s[:, None] - cam[:, :3]
    cx, cy, cz = (np.sum(rel * qrot(cam[:, 3:7], v), axis=1) for v in ([1, 0, 0], [0, 1, 0], [0, 0, -1]))
    th = np.tan(np.radians(np.interp((hf - 1) * SUB, np.arange(len(SC["fov"])), np.asarray(SC["fov"]))) / 2)
    cz1 = np.maximum(cz, 1e-4)
    HX, HY = 0.5 + cx / (cz1 * th * ASPECT) / 2, 0.5 + cy / (cz1 * th) / 2
    HR = np.clip(float(HALO.get("size", 1.8)) * TOY_H * s / (cz1 * th * 2), 0.1, 0.5)
    HK = np.convolve(((s > 0.01) & (cz > 0)).astype(float), np.ones(5) / 5, mode="same")  # in and out over a few frames

    def sock(sockets, ident):
        return next(x for x in sockets if x.identifier == ident)

    def halo_mask(nt):
        """0 → 1 round the toy in the frame (keyed per frame)."""
        N, Lk = nt.nodes, nt.links
        vals = {}
        for name, arr in (("halo_x", HX), ("halo_y", HY), ("halo_r", HR), ("halo_k", HK)):
            v = N.new("ShaderNodeValue")
            v.name = name
            curve(channelbag(nt), f'nodes["{v.name}"].outputs[0].default_value', 0, hf, arr)
            vals[name] = v.outputs[0]

        def op(kind, a, b=0.0):
            m = N.new("ShaderNodeMath")
            m.operation = kind
            for i, x in enumerate((a, b)):
                if isinstance(x, (int, float)):
                    m.inputs[i].default_value = x
                else:
                    Lk.new(x, m.inputs[i])
            return m.outputs[0]

        tc, sep = N.new("ShaderNodeTexCoord"), N.new("ShaderNodeSeparateXYZ")
        Lk.new(tc.outputs["Window"], sep.inputs["Vector"])
        dx = op("MULTIPLY", op("SUBTRACT", sep.outputs["X"], vals["halo_x"]), ASPECT)
        dy = op("SUBTRACT", sep.outputs["Y"], vals["halo_y"])
        d = op("SQRT", op("ADD", op("MULTIPLY", dx, dx), op("MULTIPLY", dy, dy)))
        mr = N.new("ShaderNodeMapRange")
        mr.interpolation_type = "SMOOTHERSTEP"
        mr.clamp = True
        Lk.new(d, mr.inputs["Value"])
        Lk.new(vals["halo_r"], mr.inputs["From Max"])
        mr.inputs["To Min"].default_value, mr.inputs["To Max"].default_value = 1.0, 0.0
        return op("MULTIPLY", mr.outputs["Result"], vals["halo_k"])

    def mix_in(nt, f, a, color):
        """a colour socket (or a colour) mixed towards `color` by f."""
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type = "RGBA"
        nt.links.new(f, sock(mx.inputs, "Factor_Float"))
        if isinstance(a, tuple):
            sock(mx.inputs, "A_Color").default_value = a
        else:
            nt.links.new(a, sock(mx.inputs, "A_Color"))
        sock(mx.inputs, "B_Color").default_value = rgba(color)
        return sock(mx.outputs, "Result_Color")

    import colors
    HC = HALO.get("color") or colors.halo_of(LOOK.stage["sky"])
    wnt = scene.world.node_tree
    wmix = next(n for n in wnt.nodes if n.bl_idname == "ShaderNodeMixShader" and n.inputs[0].is_linked
                and n.inputs[0].links[0].from_socket.name == "Is Camera Ray")
    bg = wmix.inputs[2].links[0].from_node  # what the camera sees of the sky
    wnt.links.new(mix_in(wnt, halo_mask(wnt), tuple(bg.inputs["Color"].default_value), HC), bg.inputs["Color"])
    for kind, nt, node in HALO_FLOORS:
        f = halo_mask(nt)
        if kind == "floor":  # an emission floor: its colour mixed towards the halo's
            src = node.inputs["Color"].links[0].from_socket
            nt.links.new(mix_in(nt, f, src, HC), node.inputs["Color"])
            continue
        # the glass floor: the halo added as light only the camera sees, so it lights nothing
        lp = nt.nodes.new("ShaderNodeLightPath")
        k = nt.nodes.new("ShaderNodeMath")
        k.operation = "MULTIPLY"
        nt.links.new(f, k.inputs[0])
        nt.links.new(lp.outputs["Is Camera Ray"], k.inputs[1])
        k2 = nt.nodes.new("ShaderNodeMath")
        k2.operation = "MULTIPLY"
        nt.links.new(k.outputs[0], k2.inputs[0])
        k2.inputs[1].default_value = float(HALO.get("floor", 0.5))
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Color"].default_value = rgba(HC)
        nt.links.new(k2.outputs[0], em.inputs["Strength"])
        add = nt.nodes.new("ShaderNodeAddShader")
        nt.links.new(node.inputs["Surface"].links[0].from_socket, add.inputs[0])
        nt.links.new(em.outputs["Emission"], add.inputs[1])
        nt.links.new(add.outputs["Shader"], node.inputs["Surface"])
    print(f"halo behind the toy: {HC}, {len(HALO_FLOORS)} floors", flush=True)

# look-dev: --hide name_,cta_ leaves those objects out of the render (background plates)
for prefix in arg("--hide", "").split(","):
    if prefix:
        for name, ob in objs.items():
            if name.startswith(prefix):
                ob.hide_render = True
# the rim light falls on the toy alone (and what look.rimOn names: a dark prop, say)
if not LOOK.classic:
    n = lighting.rim_on(bpy, RIM, [ob for name, ob in objs.items() if any(name == p or name.startswith(p + "_") for p in LOOK.rim_on)], LOOK)
    print(f"rim light on {n} objects ({', '.join(LOOK.rim_on)})", flush=True)
print(f"built: {len(objs)} objects, {len(DATA['tracks'])} animated", flush=True)
if "--save" in argv:
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / arg("--save", "build/scene.blend")))

# ── Render ──────────────────────────────────────────────────────────────────
spec = arg("--frames", None)
if spec:
    OUT.mkdir(parents=True, exist_ok=True)
    # "1-720", "13,49,121" or both: "1-20,45,60-64"
    frames = []
    for part in spec.split(","):
        a, _, b = part.partition("-")
        frames += list(range(int(a), int(b or a) + 1))
    # --resume: fresh intact frames rendered after build/anim.json stay (crash recovery); truncated or stale frames re-render
    anim_mtime = (ROOT / "build/anim.json").stat().st_mtime if (ROOT / "build/anim.json").exists() else 0.0
    hero_mtime = (ROOT / "build/hero.json").stat().st_mtime if (ROOT / "build/hero.json").exists() else 0.0
    base_mtime = max(anim_mtime, hero_mtime)
    want_w = max(1, (scene.render.resolution_x * scene.render.resolution_percentage) // 100)
    want_h = max(1, (scene.render.resolution_y * scene.render.resolution_percentage) // 100)

    def _png_intact(p):
        try:
            st = p.stat()
            if st.st_size < 57:
                return False
            with open(p, "rb") as fh:
                head = fh.read(24)
                if len(head) < 24 or head[:8] != b"\x89PNG\r\n\x1a\n" or head[12:16] != b"IHDR":
                    return False
                w = int.from_bytes(head[16:20], "big")
                h = int.from_bytes(head[20:24], "big")
                if w != want_w or h != want_h:
                    return False
                fh.seek(max(0, st.st_size - 32))
                return b"\x00\x00\x00\x00IEND\xaeB`\x82" in fh.read(32)
        except OSError:
            return False

    if "--resume" in argv:
        corrupt = []
        for f in frames:
            p = OUT / f"{f:04d}.png"
            if p.exists() and not _png_intact(p):
                p.unlink(missing_ok=True)
                corrupt.append(f)
        if corrupt:
            print(f"invalidating {len(corrupt)} truncated/mismatched frame(s) in {OUT.name}/", flush=True)

    def _is_fresh(f_idx):
        p = OUT / f"{f_idx:04d}.png"
        return p.exists() and p.stat().st_mtime >= base_mtime - 0.05

    stale = [f for f in frames if "--resume" in argv and (OUT / f"{f:04d}.png").exists() and not _is_fresh(f)]
    if stale:
        print(f"invalidating {len(stale)} stale frame(s) in {OUT.name}/ older than build/anim.json", flush=True)
    todo = [f for f in frames if not ("--resume" in argv and _is_fresh(f))]
    if len(todo) < len(frames):
        print(f"resuming: {len(frames) - len(todo)} fresh frame(s) already in {OUT.name}/", flush=True)
    # the time left goes by the last frames' pace, so a stop (the computer slept: a closed lid or Sleep, which
    # caffeinate does not hold off) neither counts in it nor passes unsaid
    recent = []
    for n, f in enumerate(todo, 1):
        t0 = time.time()
        scene.frame_set(f)
        out_png = OUT / f"{f:04d}.png"
        scene.render.filepath = str(out_png)
        bpy.ops.render.render(write_still=True)
        pngpack.recompress_png_inplace(out_png)
        took = time.time() - t0
        usual = sorted(recent)[len(recent) // 2] if len(recent) >= 3 else None
        if usual and took > max(5 * usual, usual + 120):
            print(f"frame {f} took {took / 60:.0f} min against about {usual:.0f}s a frame: the render stopped on the way "
                  "(the computer slept?); keep the lid open and the power in", flush=True)
        else:
            recent = (recent + [took])[-8:]
        left = sum(recent) / len(recent) * (len(todo) - n)
        print(f"rendered frame {f} in {took:.1f}s ({n}/{len(todo)}, about {left / 60:.0f} min to go)", flush=True)
