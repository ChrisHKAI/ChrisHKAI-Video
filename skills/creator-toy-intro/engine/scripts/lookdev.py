"""Look-dev turnaround of the toy: builds it from build/hero.json (any kit:
rounded parts, the pet kit's blobs and tubes with painted markings, the
sculpt kit's meshes) and renders a few posed views in Cycles on the studio
floor. The views scale with the toy's height. It is lit the way the film is
lit (engine/lib/look.py, film.json "look"), so the toy the user signs off
here is the toy the film shows.

usage:
  blender -b --factory-startup -P scripts/lookdev.py -- [--samples 64] [--out build/lookdev] [--look classic] [--rim 4]
      [--parts: only whether the toy is in one piece, build/toy-parts.json]
"""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from film import FILM, FILM_JSON  # noqa: E402  the film workspace (FILM env var)
import toyblend  # noqa: E402  the pet and sculpt kits' shapes and paint
import look as lighting  # noqa: E402  the film's light (film.json "look"), so the toy is lit as the film lights it
import device  # noqa: E402  which GPU Cycles renders on, as the film picks it
import toyparts  # noqa: E402  whether the toy is in one piece

ROOT = FILM
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def arg(name, default):
    return argv[argv.index(name) + 1] if name in argv else default


HERO = json.loads((ROOT / "build/hero.json").read_text())
HT = HERO.get("height", 0.113)  # the toy's height (m): every view is framed by it
OUT = ROOT / arg("--out", "build/lookdev")
OUT.mkdir(parents=True, exist_ok=True)


def srgb_to_linear(c):
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]


def rgba(hex_, k=1.0):
    h = hex_.lstrip("#")
    r, g, b = srgb_to_linear([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])
    return (r * k, g * k, b * k, 1.0)


scene = bpy.context.scene
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
scene.render.engine = "CYCLES"
device.use(bpy, scene)
scene.cycles.samples = int(arg("--samples", 64))
scene.cycles.use_denoising = True
lighting.paths(scene)  # the film's bounces and caustics: what shows through a lens here shows in the film
scene.render.resolution_x = 960
scene.render.resolution_y = 540
LOOK = lighting.Look(FILM_JSON, arg, FILM)
lighting.view(scene, LOOK)
scene.render.image_settings.file_format = "PNG"
# the film's light; the classic one keeps the look-dev's own lighter backdrop and suns
lighting.world(bpy, scene, LOOK, sky=0.35, camera="#14161b" if LOOK.classic else None)

root = bpy.data.objects.new("THREE", None)
scene.collection.objects.link(root)
root.rotation_euler = (math.pi / 2, 0, 0)
RIM = lighting.suns(bpy, scene, root, LOOK, key=2.6, fill=0.6, glossy=True)

mats = {}


def material(key, paint=None, name=None, finish=None):
    """Vinyl in the colour key's finish (toy.json "finish"); painted parts get their own."""
    tag = name or key
    if tag in mats:
        return mats[tag]
    m = bpy.data.materials.new(tag)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    if key == "shine":
        e = nt.nodes.new("ShaderNodeEmission")
        e.inputs["Color"].default_value = rgba("#ffffff")
        e.inputs["Strength"].default_value = 1.6
        nt.links.new(e.outputs["Emission"], out.inputs["Surface"])
    else:
        p = nt.nodes.new("ShaderNodeBsdfPrincipled")
        fin = HERO.get("finish", {}).get(key, "vinyl")
        if fin in toyblend.MORE_FINISHES and key != "paint":
            nt.links.new(toyblend.finish(nt, p, fin, rgba(HERO["colors"][key])), out.inputs["Surface"])
            mats[tag] = m
            return m
        rough, coat, coat_rough = toyblend.FINISH.get(fin, toyblend.FINISH["vinyl"])
        p.inputs["Roughness"].default_value = rough
        p.inputs["Coat Weight"].default_value = coat
        p.inputs["Coat Roughness"].default_value = coat_rough
        if key == "paint":
            toyblend.vertex_paint(nt, p, finish or "vinyl")
        else:
            p.inputs["Base Color"].default_value = rgba(HERO["colors"][key])
        if fin == "soft":
            p.inputs["Subsurface Weight"].default_value = 0.08
            p.inputs["Subsurface Radius"].default_value = (0.004, 0.003, 0.003)
        if fin == "lens":
            p.inputs["Emission Color"].default_value = rgba(HERO["colors"][key])
            p.inputs["Emission Strength"].default_value = 0.25
        if paint:
            toyblend.paint(nt, p, HERO["colors"], key, paint)
        nt.links.new(p.outputs["BSDF"], out.inputs["Surface"])
    mats[tag] = m
    return m


def round_box_mesh(name, size, radius):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= size[0]
        v.co.y *= size[1]
        v.co.z *= size[2]
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(radius, min(size) / 2 - 1e-5), segments=6, profile=0.5, affect="EDGES")
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    me.set_sharp_from_angle(angle=math.radians(30))
    return me


def sphere_mesh(name, r):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=40, v_segments=24, radius=1.0)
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
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.shade_smooth()
    return me


PART_OBS = {}  # part name → its object


def build_hero(name):
    hero = bpy.data.objects.new(name, None)
    scene.collection.objects.link(hero)
    hero.parent = root
    joints = {}
    for j, spec in HERO["joints"].items():
        ob = bpy.data.objects.new(f"{name}_{j}", None)
        scene.collection.objects.link(ob)
        joints[j] = (ob, spec)
    for j, (ob, spec) in joints.items():
        parent = joints[spec["parent"]][0] if spec["parent"] else hero
        ob.parent = parent
        pp = Vector(joints[spec["parent"]][1]["p"]) if spec["parent"] else Vector((0, 0, 0))
        ob.location = Vector(spec["p"]) - pp + Vector(spec.get("t", (0, 0, 0)))
        if spec.get("s"):
            ob.scale = (spec["s"],) * 3
    for p in HERO["parts"]:
        if p["shape"] == "roundBox":
            me = round_box_mesh(p["name"], p["size"], p["radius"])
        elif p["shape"] == "ellipsoid":
            me = sphere_mesh(p["name"], p["r"])
        elif p["shape"] == "arc":
            me = arc_mesh(p["name"], p["radius"], p["tube"], p["arc"])
        else:
            g = {"type": p["shape"], **{k: v for k, v in p.items() if k not in ("name", "shape", "pos", "rot", "q", "mat", "group", "paint", "finish")}}
            me = toyblend.part_mesh(p["name"], g, ROOT)
        tag = f"{p['mat']}_{p['name']}" if p.get("paint") else f"paint_{p.get('finish', 'vinyl')}" if p["mat"] == "paint" else None
        me.materials.append(material(p["mat"], p.get("paint"), tag, p.get("finish")))
        ob = bpy.data.objects.new(f"{name}_{p['name']}", me)
        scene.collection.objects.link(ob)
        PART_OBS[p["name"]] = ob  # (a part named as its joint is "mascot_head.001" in Blender)
        jo, spec = joints[p["group"]]
        ob.parent = jo
        ob.location = Vector(p["pos"]) - Vector(spec["p"])
        if p.get("q"):
            ob.rotation_mode = "QUATERNION"
            ob.rotation_quaternion = (p["q"][3], p["q"][0], p["q"][1], p["q"][2])
        else:
            ob.rotation_euler = Euler(p.get("rot", [0, 0, 0]), "XYZ")
    return hero, {j: ob for j, (ob, _) in joints.items()}


floor_me = bpy.data.meshes.new("floor")
floor_me.from_pydata([(-2, 0, -2), (2, 0, -2), (2, 0, 2), (-2, 0, 2)], [], [(0, 3, 2, 1)])
floor = bpy.data.objects.new("floor", floor_me)
scene.collection.objects.link(floor)
floor.parent = root
fm = bpy.data.materials.new("floor")
fm.use_nodes = True
fp = fm.node_tree.nodes["Principled BSDF"]
fp.inputs["Base Color"].default_value = rgba(LOOK.stage["lookdev"])  # the film's stage: dark, or mid for a dark toy
fp.inputs["Roughness"].default_value = 0.45
if LOOK.stage.get("light"):  # a light stage (a white like the logo's paper): the floor runs into it, no horizon
    fm.node_tree.nodes.remove(fp)
    lighting.light_floor(fm.node_tree, LOOK, fm.node_tree.nodes["Material Output"], distance=0.09)
    # and the toy's soft shadow on it, as the film lays one under the toy (scene.py "blob")
    blob_me = bpy.data.meshes.new("blob")
    blob_me.from_pydata([(-1, 0, -1), (1, 0, -1), (1, 0, 1), (-1, 0, 1)], [], [(0, 3, 2, 1)])
    uv = blob_me.uv_layers.new(name="UVMap")
    for lp, (u, v) in zip(blob_me.loops, [(0, 0), (0, 1), (1, 1), (1, 0)]):
        uv.data[lp.index].uv = (u, v)
    blob = bpy.data.objects.new("blob", blob_me)
    scene.collection.objects.link(blob)
    blob.parent = root
    blob.location = (0, 0.0006, 0)
    blob.scale = (0.62 * HERO.get("height", 0.113), 1, 0.3 * HERO.get("height", 0.113))
    bmat = bpy.data.materials.new("blob")
    bmat.use_nodes = True
    bt = bmat.node_tree
    bp = bt.nodes["Principled BSDF"]
    bp.inputs["Base Color"].default_value = (0, 0, 0, 1)
    tc, mp, grad, ramp = (bt.nodes.new(n) for n in ("ShaderNodeTexCoord", "ShaderNodeMapping", "ShaderNodeTexGradient", "ShaderNodeValToRGB"))
    grad.gradient_type = "SPHERICAL"
    mp.inputs["Location"].default_value = (-1, -1, 0)
    mp.inputs["Scale"].default_value = (2, 2, 1)
    ramp.color_ramp.elements[0].color = (0, 0, 0, 1)
    ramp.color_ramp.elements[1].position = 0.9
    ramp.color_ramp.elements[1].color = (0.58, 0.58, 0.58, 1)
    bt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
    bt.links.new(mp.outputs["Vector"], grad.inputs["Vector"])
    bt.links.new(grad.outputs["Fac"], ramp.inputs["Fac"])
    bt.links.new(ramp.outputs["Color"], bp.inputs["Alpha"])
    blob_me.materials.append(bmat)
floor_me.materials.append(fm)

hero, J = build_hero("mascot")
lighting.rim_on(bpy, RIM, [ob for ob in scene.objects if ob.name.startswith("mascot")], LOOK)

cam_data = bpy.data.cameras.new("Camera")
cam_data.sensor_fit = "VERTICAL"
cam_data.sensor_height = 24
cam_data.lens = 12 / math.tan(math.radians(26) / 2)
cam_data.clip_start = 0.005
cam_data.dof.use_dof = True
cam_data.dof.aperture_fstop = 5.6
cam = bpy.data.objects.new("Camera", cam_data)
scene.collection.objects.link(cam)
cam.parent = root
scene.camera = cam


def look(target, az, el, dist):
    t = Vector(target)
    a, e = math.radians(az), math.radians(el)
    pos = t + Vector((dist * math.sin(a) * math.cos(e), dist * math.sin(e), dist * math.cos(a) * math.cos(e)))
    z = (pos - t).normalized()
    x = Vector((0, 1, 0)).cross(z).normalized()
    y = z.cross(x)
    cam.matrix_basis = Matrix((x, y, z)).transposed().to_4x4()
    cam.location = pos
    cam_data.dof.focus_distance = dist
    if not LOOK.classic:
        # the rim from behind the toy as this view sees it, and above, as in the film; a view from behind
        # keeps it on the toy's back instead, so the back of the head and the hood read
        RIM.rotation_mode = "QUATERNION"
        RIM.rotation_quaternion = lighting.rim_behind(t - pos) if abs(az) < 120 else Vector(lighting.RIM_DIR).normalized().to_track_quat("Z", "Y")


def pose(p):
    for j, ob in J.items():
        ob.rotation_euler = Euler(p.get(j, (0, 0, 0)), "XYZ")
    if "finger" in J:
        J["finger"].scale = (1, 1, 1) if p.get("point") else (0.6, 0.15, 0.6)


REST = {"armR": (0, 0, -0.12), "armL": (0, 0, 0.12)}
POINT = {"point": True, "armR": (-1.25, 0, -0.75), "armL": (0.1, 0, 0.35), "head": (0.06, -0.12, 0.05), "legR": (0.25, 0, 0), "legL": (-0.2, 0, 0)}
CHEER = {"armR": (0, 0, -2.4), "armL": (0, 0, 2.4), "head": (-0.08, 0, 0), "ears": (0, 0, 0.12)}
if "armR" not in J and "armL" not in J and "body" in J:
    # a toy with no arms (a fruit, a logo, a ball) points and cheers with its whole body
    POINT["body"] = (0.18, 0, -0.22)
    CHEER["body"] = (-0.14, 0, 0)
if "--poses" in argv:
    # the toy alone in the poses a story's frames need, on a clear background (references/frames.md): the pose's
    # joints from engine/lib/poses.json (and film.json "poses"), each as `pose`, `pose:view` or `pose:view:close`
    # → build/poses/<pose>[.<view>[.close]].png and poses.json (each cut-out's scale: pixels a toy height, its feet)
    book = json.loads((Path(__file__).resolve().parents[1] / "lib/poses.json").read_text())
    poses = {**book["poses"], **(FILM_JSON.get("poses") or {})}
    i = argv.index("--poses")
    raw_specs = []
    j = i + 1
    while j < len(argv) and not argv[j].startswith("--"):
        raw_specs.extend(s.strip() for s in argv[j].split(",") if s.strip())
        j += 1
    asked = raw_specs if raw_specs else list(poses)
    out = ROOT / arg("--out", "build/poses")
    out.mkdir(parents=True, exist_ok=True)
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    floor.hide_render = True
    for ob in scene.objects:
        if ob.name.startswith("blob"):
            ob.hide_render = True
    cam_data.dof.use_dof = False
    W, H = 900, 1100
    scene.render.resolution_x, scene.render.resolution_y = W, H
    scene.cycles.samples = int(arg("--samples", 40))
    meta_path = out / "poses.json"
    meta = json.loads(meta_path.read_text()) if meta_path.exists() else {}
    for spec in asked:
        name, view, frame = (spec.split(":") + [None, None])[:3]
        if name not in poses:
            raise SystemExit(f"no pose \"{name}\": engine/lib/poses.json has {', '.join(book['poses'])}; film.json \"poses\" adds a film's own")
        p = poses[name]
        view = view or p.get("view", "q-left")
        if view not in book["views"] or (frame or "full") not in book["frames"]:
            raise SystemExit(f"{spec}: a view is one of {', '.join(book['views'])}; then full or close")
        az, el = book["views"][view]
        dist, aim = book["frames"][frame or "full"]
        pose({k: (tuple(v) if isinstance(v, list) else v) for k, v in p["joints"].items()})
        look((0, aim * HT, 0), az, el, dist * HT)
        key = name if (spec == name) else spec
        file = out / (key.replace(":", ".") + ".png")
        scene.render.filepath = str(file)
        bpy.ops.render.render(write_still=True)
        per = H / (2 * dist * math.tan(math.radians(13)))  # the camera's 26° of height holds 2·dist·tan 13° toy heights
        meta[key] = {"file": file.name, "per_unit": round(per, 1), "feet": round(H / 2 + aim * per, 1), "centre": W / 2, "view": view, "frame": frame or "full"}
        meta_path.write_text(json.dumps(meta, indent=1) + "\n")
        print("posed", key, flush=True)
    raise SystemExit
if "--avatar" not in argv:
    # is it in one piece, at rest and in the poses below? (engine/lib/toyparts.py → build/toy-parts.json)
    results = []
    for name, p in (("rest", REST), ("pointing", POINT), ("cheering", CHEER)):
        pose(p)
        results.append(toyparts.check(bpy, PART_OBS, HERO, name))
    found = toyparts.write(ROOT / "build/toy-parts.json", results, HERO)
    for f in found:
        print(f"{'✗' if f['kind'] == 'floating' else '!'} toy: {f['text']}", flush=True)
    print(f"toy parts: {'in one piece' if not found else f'{len(found)} to look at'} (build/toy-parts.json)", flush=True)
    if "--parts" in argv:
        raise SystemExit  # the check alone, in seconds: no views
if "--avatar" in argv:
    # the flat profile picture: flat colours and an inked outline (inverted hull)
    scene.render.film_transparent = True
    scene.view_settings.view_transform = "Standard"  # flat colours, exactly
    scene.render.resolution_x = scene.render.resolution_y = 1024
    scene.render.use_freestyle = False
    floor.hide_render = True
    cam_data.dof.use_dof = False
    ink = bpy.data.materials.new("ink")
    ink.use_nodes = True
    nt = ink.node_tree
    nt.nodes.clear()
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = rgba("#141416")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    mx = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(geo.outputs["Backfacing"], mx.inputs["Fac"])
    nt.links.new(e.outputs["Emission"], mx.inputs[1])
    nt.links.new(tr.outputs["BSDF"], mx.inputs[2])
    nt.links.new(mx.outputs["Shader"], o.inputs["Surface"])
    for key, m in mats.items():
        nt2 = m.node_tree
        nt2.nodes.clear()
        o2 = nt2.nodes.new("ShaderNodeOutputMaterial")
        e2 = nt2.nodes.new("ShaderNodeEmission")
        base = key.split("_")[0]
        col = "#ffffff" if base == "shine" else HERO["colors"].get(base, "#ffffff")
        e2.inputs["Color"].default_value = rgba(col)
        nt2.links.new(e2.outputs["Emission"], o2.inputs["Surface"])
    for ob in list(scene.objects):
        if ob.type == "MESH" and ob.name.startswith("mascot_"):
            if any(k in ob.name for k in ("shine", "lens", "smile")):
                continue
            ob.data.materials.append(ink)
            mod = ob.modifiers.new("ink", "SOLIDIFY")
            mod.thickness = -0.0011
            mod.offset = 1
            mod.use_flip_normals = True
            mod.use_rim = False
            mod.material_offset = len(ob.data.materials) - 1
    pose({"armR": (0, 0, -0.18), "armL": (0, 0, 0.18)})
    look((0, 0.584 * HT, 0), 0, 4, 3.19 * HT)
    cam_data.lens = 12 / math.tan(math.radians(30) / 2)
    scene.render.filepath = str(OUT / "avatar-toy.png")
    bpy.ops.render.render(write_still=True)
    print("rendered avatar", flush=True)
    raise SystemExit

# framed by the toy's height (isnail's 113 mm gave the numbers these come from)
views = [
    ("front", REST, (0, 0.5 * HT, 0), 0, 8, 3.72 * HT),
    ("threequarter", POINT, (0, 0.5 * HT, 0), 35, 12, 3.54 * HT),
    ("side", REST, (0, 0.5 * HT, 0), 90, 6, 3.72 * HT),
    ("back", CHEER, (0, 0.53 * HT, 0), 150, 18, 3.9 * HT),
    ("face", REST, (0, 0.66 * HT, 0), 22, 6, 1.77 * HT),
]
for name, p, target, az, el, dist in views:
    pose(p)
    look(target, az, el, dist)
    scene.render.filepath = str(OUT / f"{name}.png")
    bpy.ops.render.render(write_still=True)
    print("rendered", name, flush=True)
