"""Colours: how the film's own colours stand against the stage (WCAG contrast),
and the creator's colours from their own pictures (OKLab k-means).

Against the dark stage: lettering wants 3:1 or more; a colour that covers much
of the toy under 1.6:1 melts into the stage (a user, of a black prop on the
black stage, and of white digits on a white post: the stage decides what reads).
"""
import json
import math
import re
from pathlib import Path

import numpy as np

STAGE = "#0b0c10"  # what the camera sees behind everything on the dark stage (engine/scripts/scene.py's world)
# The stage the film plays on takes the other side of the toy (stage_for): the dark one the first films used,
# or a mid tone a dark toy (a black hoodie, navy hair) stands out on while white lettering still reads (3:1):
# a blue slate, or a neutral grey when the toy's own dark is blue (navy on slate is blue on blue).
# sky: what the camera sees past the floor; floor: the stage under the page (its edge, the ring, the middle);
# glass and fade: the end card's and the beats' glass floor and where it fades; lookdev: the turnaround's floor.
STAGES = {
    "dark": {"sky": STAGE, "floorEdge": "#08090c", "floorRing": "#10131a", "floorMid": "#1a2030", "glass": "#08090c", "fade": "#000000", "lookdev": "#24272e"},
    "mid": {"sky": "#4a505d", "floorEdge": "#434956", "floorRing": "#596070", "floorMid": "#788093", "glass": "#555c6b", "fade": "#4a505d", "lookdev": "#6c7384"},
    "grey": {"sky": "#57585c", "floorEdge": "#4e4f53", "floorRing": "#626368", "floorMid": "#7f8086", "glass": "#5c5d62", "fade": "#57585c", "lookdev": "#737479"},
}
READ, MELT = 3.0, 1.6  # lettering wants READ:1; a big colour under MELT:1 melts into the stage
TWIN = 0.12  # lettering closer than this (OKLab distance) to the toy's main colour melts into the toy beside it


def rgb(hex_):
    h = hex_.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], dtype=float) / 255


def hexof(c):
    return "#" + "".join(f"{int(round(max(0, min(1, v)) * 255)):02X}" for v in c)


def linear(c):
    c = np.asarray(c, dtype=float)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def contrast(a, b):
    """WCAG contrast of two colours (hex), 1 to 21."""
    la, lb = (float(linear(rgb(x)) @ [0.2126, 0.7152, 0.0722]) for x in (a, b))
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def oklab(c):
    """sRGB (n, 3) in 0–1 → OKLab (n, 3)."""
    lin = linear(c)
    lms = lin @ np.array([[0.4122214708, 0.2119034982, 0.0883024619],
                          [0.5363325363, 0.6806995451, 0.2817188376],
                          [0.0514459929, 0.1073969566, 0.6299787005]])
    lms = np.cbrt(lms)
    return lms @ np.array([[0.2104542553, 1.9779984951, 0.0259040371],
                           [0.7936177850, -2.4285922050, 0.7827717662],
                           [-0.0040720468, 0.4505937099, -0.8086757660]])


def part_area(p):
    """About how much of the toy's surface a part covers (m²): boxes by their size, round parts by their radii,
    tubes by their length."""
    if "size" in p:
        x, y, z = (list(p["size"]) + [0, 0, 0])[:3]
        return 2 * (x * y + y * z + z * x)
    if "r" in p and isinstance(p["r"], list):
        a, b, c = (list(p["r"]) + p["r"][-1:] * 3)[:3]
        q = 1.6075
        return 4 * np.pi * (((a * b) ** q + (a * c) ** q + (b * c) ** q) / 3) ** (1 / q)
    if p.get("shape") == "tube" and p.get("pts"):
        pts, r = np.array(p["pts"], float), float(np.mean(p.get("radii", [0.002])))
        return float(np.linalg.norm(np.diff(pts, axis=0), axis=1).sum()) * 2 * np.pi * r
    return 0.0


def toy_colours(film, against=None):
    """The toy's colours on the stage (`against`: its sky; the film's own by default), by how much of it each
    covers (largest first)."""
    film = Path(film)
    F = json.loads((film / "film.json").read_text())
    toy_file = F.get("toy", "toy.json")
    toy = json.loads((film / toy_file).read_text()) if (film / toy_file).exists() else {}
    palette = dict(toy.get("colors", {}))
    area = {}
    for p in toy.get("parts", []):
        if p.get("shape") == "mesh" and (film / p.get("file", "")).is_file():
            # a sculpted part: its painted vertices (linear), averaged over its faces' area
            m = np.load(film / p["file"])
            v, f, col = m["verts"], m["faces"], m["color"]
            a = 0.5 * np.linalg.norm(np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]), axis=1)
            lin = (col[f].mean(axis=1) * a[:, None]).sum(axis=0) / max(a.sum(), 1e-12)
            palette[p["name"]] = hexof(np.where(lin <= 0.0031308, lin * 12.92, 1.055 * np.power(np.maximum(lin, 0), 1 / 2.4) - 0.055))
            area[p["name"]] = float(a.sum())
            continue
        key = p.get("mat")
        if key in palette:
            area[key] = area.get(key, 0) + part_area(p)
    total = sum(area.values()) or 1
    against = against or stage_for(film)[1]["sky"]
    return sorted(({"key": k, "hex": palette[k], "share": a / total, "contrast": contrast(palette[k], against)} for k, a in area.items()), key=lambda r: -r["share"])


def film_colours(film):
    """The film's colours as the viewer meets them on the stage: the toy's (by how much of it each covers),
    the lettering's (from build/anim.json's type materials) and the confetti's (film.json pop)."""
    film = Path(film)
    F = json.loads((film / "film.json").read_text())
    anim = json.loads((film / "build/anim.json").read_text())
    STAGE = stage_for(film)[1]["sky"]
    toy_rows = toy_colours(film, STAGE)
    group = lambda name: name.split("_")[0]  # noqa: E731
    # lettering printed on a paper (label0_l0 on label0_sheet, a calendar's day on its page, a line in a speech
    # bubble) is read against that paper: the one whose face it lies over and nearest to while it is shown, of the
    # papers laid on top (a label's sheet before its white rim); the rest against the stage
    from pacing import letters, seen, on_paper  # noqa: E402  what says it is lettering (a print's ridges and a logo are not)
    paper_of = {o["name"]: o for o in anim["objects"] if (o.get("mat") or {}).get("type") == "paper" and isinstance((o.get("mat") or {}).get("color"), str)}
    lying = on_paper(anim, [o["name"] for o in letters(anim)], {n: o.get("geo") or {} for n, o in paper_of.items()})
    # lettering the camera never sees (a template's own end card a film of its own beats never plays, its digits
    # sunk under the floor with its page) is not read
    w, h = F["format"]["size"]
    looked = seen(anim, [o["name"] for o in anim["objects"]], w / h)
    shown = lambda name: name in looked  # noqa: E731
    text, edges, beat_of = {}, {}, {}
    for o in letters(anim):
        m = o.get("mat") or {}
        # (an edge behind a letter, "outline": true, is not lettering of its own: the face is read by it)
        if m.get("type") == "type" and not m.get("outline") and isinstance(m.get("color"), str) and (o.get("geo") or {}).get("type") == "curve" and shown(o["name"]):
            # a beat may say what its lettering stands on ("on": a carpet, a sign) and the edge round it ("edge");
            # a letter printed on a paper of its group (the end card's labels) is read on that paper
            under = lying.get(o["name"])
            back = m.get("on") or (paper_of[under]["mat"]["color"] if under else None)
            key = (m["color"].upper(), (back or STAGE).upper())
            text.setdefault(key, []).append(o["name"])
            if o["name"].startswith("beat"):
                beat_of.setdefault(key, set()).add(group(o["name"]))
            if isinstance(m.get("edge"), str):
                edges[key] = m["edge"].upper()

    def row(h, b, n):
        r = {"hex": h, "on": b, "objects": len(n), "names": n[:4], "contrast": contrast(h, b)}
        e = edges.get((h, b))
        if e and r["contrast"] < READ:  # an edged letter reads by its edge on the ground and its face on the edge
            r["edge"], r["contrast"] = e, min(contrast(e, b), contrast(h, e))
        return r
    text_rows = sorted((row(h, b, n) for (h, b), n in text.items()), key=lambda r: r["contrast"])
    # lettering on the stage beside the toy, in the toy's own colour (a gold line by a lemon): the two read as one.
    # The face is what is read. An edge in another colour sets a face of the toy's colour apart from it; a face of
    # another colour stands apart by itself, whatever its edge (yellow words with a black edge by a black toy)
    lab = lambda h: oklab(np.array([rgb(h)]))[0]  # noqa: E731
    apart = lambda a, b: float(np.linalg.norm(lab(a) - lab(b))) >= TWIN  # noqa: E731
    main = [r for r in toy_rows if r["share"] >= 0.25]
    for r in text_rows:
        if r["on"] == STAGE.upper():
            edge = edges.get((r["hex"], r["on"]))
            near = [m for m in main if not apart(r["hex"], m["hex"]) and not (edge and apart(edge, m["hex"]))]
            if near:
                r["twin"] = near[0]["hex"].upper()
    # lettering in front of, or beside, what glows in its own beat in the same colour (cyan words by a cyan-lit
    # print): the light that glows there (a lit or emissive part that is not lettering) is what it melts into
    glows = {}
    said = {o["name"] for o in letters(anim)}
    for o in anim["objects"]:
        m = o.get("mat") or {}
        if o["name"] in said or m.get("outline") or not isinstance(m.get("color"), str) or not o["name"].startswith("beat") or not shown(o["name"]):
            continue
        if m.get("type") == "glow" or (m.get("type") == "type" and (m.get("emit") or 0) >= 0.8):
            glows.setdefault(group(o["name"]), {}).setdefault(m["color"].upper(), 0)
            glows[group(o["name"])][m["color"].upper()] += 1
    for r in text_rows:
        if r["on"] != STAGE.upper():
            continue
        meets = edges.get((r["hex"], r["on"])) or r["hex"]
        for b in sorted(beat_of.get((r["hex"], r["on"]), ())):
            near = [h for h in glows.get(b, {}) if float(np.linalg.norm(lab(meets) - lab(h))) < TWIN]
            if near:
                r["glow"] = near[0]
                break
    conf = [c for c in (F.get("pop") or {}).get("confetti", []) if isinstance(c, str)]
    conf_rows = [{"hex": c.upper(), "contrast": contrast(c, STAGE)} for c in conf]
    card_rows = []
    if not stage_for(film)[1].get("light"):
        from PIL import Image
        seen_cards = set()
        obj_names = {x["name"] for x in anim["objects"]}
        frame_colors = {
            x["name"]: (x.get("mat") or {}).get("color")
            for x in anim["objects"]
            if x["name"].endswith("_frame") and isinstance((x.get("mat") or {}).get("color"), str)
        }
        for o in anim["objects"]:
            name = o["name"]
            if not name.startswith("beat") or re.match(r"^beat\d+_(p_|back$|avatar$|cyc|bg|rail|pool|floor)", name) or not shown(name):
                continue
            if (o.get("geo") or {}).get("type") != "uiBox":
                continue
            img_rel = (o.get("mat") or {}).get("image")
            if not isinstance(img_rel, str) or (name, img_rel) in seen_cards or not (film / img_rel).is_file():
                continue
            seen_cards.add((name, img_rel))
            try:
                im_full = Image.open(film / img_rel).convert("RGBA")
                frame_name = (name[:-4] + "_frame") if name.endswith("_pic") else (name + "_frame")
                has_frame = frame_name in obj_names
                frame_hex = frame_colors.get(frame_name)
                p_issues = plaque_border_issues(im_full, has_frame=has_frame) if img_rel.replace("\\", "/").lstrip("./").startswith("build/") else {"cramped": False, "doubleBorder": False}
                im = im_full.copy()
                im.thumbnail((160, 160))
                a = np.asarray(im, dtype=float) / 255
                opaque = a[..., 3] > 0.5
                if not opaque.any():
                    continue
                mean_hex = hexof(a[..., :3][opaque].mean(axis=0))
                h_px, w_px = a.shape[:2]
                bw, bh = max(2, round(w_px * 0.04)), max(2, round(h_px * 0.04))
                ring = np.zeros((h_px, w_px), dtype=bool)
                ring[:bh, :] = ring[-bh:, :] = ring[:, :bw] = ring[:, -bw:] = True
                ring &= opaque
                b_hex = hexof(a[..., :3][ring].mean(axis=0)) if ring.any() else mean_hex
                c_mean, c_border = round(contrast(mean_hex, STAGE), 2), round(contrast(b_hex, STAGE), 2)
                if isinstance(frame_hex, str) and frame_hex.startswith("#") and len(frame_hex) == 7 and contrast(frame_hex, STAGE) > c_border:
                    b_hex = frame_hex.upper()
                    c_border = round(contrast(b_hex, STAGE), 2)
                lum_px = 0.2126 * a[..., 0][opaque] + 0.7152 * a[..., 1][opaque] + 0.0722 * a[..., 2][opaque]
                white_share = round(float((lum_px >= 0.90).mean()), 3)
                em_strength = float((o.get("mat") or {}).get("emission", 1.0))
                card_rows.append({"name": name, "image": img_rel, "hex": mean_hex, "borderHex": b_hex,
                                  "contrast": c_mean, "borderContrast": c_border,
                                  "whiteShare": white_share, "emission": em_strength,
                                  "melts": bool(c_mean < MELT and c_border < 2.2),
                                  "glares": bool(white_share >= 0.55 and em_strength >= 0.92),
                                  "cramped": p_issues["cramped"],
                                  "doubleBorder": p_issues["doubleBorder"]})
            except Exception:
                continue
    mono_mismatch = monochrome_avatar_mismatch(film)
    return {"stage": STAGE, "toy": toy_rows, "text": text_rows, "confetti": conf_rows, "cards": card_rows, "monochromeMismatch": mono_mismatch}


def monochrome_avatar_mismatch(film):
    """Detect when a creator's confirmed character drawing/avatar is black-and-white / monochrome greyscale
    (`p95` OKLab chroma < 0.032), yet >= 5% of the built 3D toy was given chromatic colour (`chroma >= 0.048`)
    without `film.json` `"colorizeToy": true` (a user, of a colourised line-art chibi: '點解公仔唔係黑白色既？')."""
    film = Path(film)
    try:
        F = json.loads((film / "film.json").read_text())
    except Exception:
        return None
    if F.get("colorizeToy") is True:
        return None
    toy_from = [p for p in (F.get("toyFrom") or []) if isinstance(p, str) and (film / p).is_file()]
    av_rel = (F.get("profile") or {}).get("avatar")
    ref_rel = av_rel if (isinstance(av_rel, str) and (film / av_rel).is_file() and (not toy_from or av_rel in toy_from)) else (toy_from[0] if toy_from else None)
    if not ref_rel:
        return None
    try:
        from PIL import Image
        im = Image.open(film / ref_rel).convert("RGBA")
        im.thumbnail((256, 256))
        arr = np.asarray(im, dtype=float) / 255.0
        px = arr[..., :3][arr[..., 3] > 0.5]
        if len(px) < 16:
            return None
        lab = oklab(px)
        av_chroma = float(np.percentile(np.hypot(lab[:, 1], lab[:, 2]), 95))
    except Exception:
        return None
    if av_chroma >= 0.032:
        return None

    toy_path = film / F.get("toy", "toy.json")
    if not toy_path.is_file():
        return None
    try:
        toy = json.loads(toy_path.read_text())
    except Exception:
        return None
    palette = dict(toy.get("colors") or {})
    total_area = 0.0
    colored_area = 0.0
    worst = None  # (chroma * area, part_name, hex, chroma)

    def _srgb_from_lin(lin_arr):
        lin_c = np.clip(lin_arr, 0.0, 1.0)
        return np.where(lin_c <= 0.0031308, lin_c * 12.92, 1.055 * np.power(lin_c, 1.0 / 2.4) - 0.055)

    for p in toy.get("parts") or []:
        pname = p.get("name", "part")
        if p.get("shape") == "mesh" and isinstance(p.get("file"), str) and (film / p["file"]).is_file():
            try:
                m = np.load(film / p["file"])
                v, f, col = m["verts"], m["faces"], m["color"][:, :3]
                tri_a = 0.5 * np.linalg.norm(np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]), axis=1)
                p_area = float(tri_a.sum())
                if p_area <= 1e-12:
                    continue
                total_area += p_area
                tri_lin = col[f].mean(axis=1)
                tri_srgb = _srgb_from_lin(tri_lin)
                tri_lab = oklab(tri_srgb)
                tri_ch = np.hypot(tri_lab[:, 1], tri_lab[:, 2])
                c_mask = tri_ch >= 0.048
                if c_mask.any():
                    c_area = float(tri_a[c_mask].sum())
                    colored_area += c_area
                    mean_srgb = np.average(tri_srgb[c_mask], axis=0, weights=tri_a[c_mask])
                    mean_ch = float(np.average(tri_ch[c_mask], weights=tri_a[c_mask]))
                    score = mean_ch * c_area
                    if worst is None or score > worst[0]:
                        worst = (score, pname, hexof(mean_srgb), mean_ch)
            except Exception:
                continue
            continue

        pa = part_area(p)
        if pa <= 1e-12:
            continue
        total_area += pa
        base_hex = palette.get(p.get("mat"))
        part_colored = 0.0
        if isinstance(base_hex, str) and base_hex.startswith("#") and len(base_hex) == 7:
            blab = oklab(np.array([rgb(base_hex)]))[0]
            bch = float(math.hypot(blab[1], blab[2]))
            if bch >= 0.048:
                part_colored = pa
                if worst is None or bch * pa > worst[0]:
                    worst = (bch * pa, pname, base_hex.upper(), bch)
        for layer in p.get("paint") or []:
            lhex = palette.get((layer or {}).get("mat"))
            if isinstance(lhex, str) and lhex.startswith("#") and len(lhex) == 7:
                llab = oklab(np.array([rgb(lhex)]))[0]
                lch = float(math.hypot(llab[1], llab[2]))
                if lch >= 0.048:
                    la = max(part_colored, 0.25 * pa)
                    part_colored = la
                    if worst is None or lch * la > worst[0]:
                        worst = (lch * la, pname, lhex.upper(), lch)
        colored_area += part_colored

    if total_area <= 1e-12:
        return None
    share = colored_area / total_area
    if share < 0.05 or worst is None:
        return None
    return {
        "avatar": ref_rel,
        "avatarChroma": round(av_chroma, 4),
        "coloredShare": round(share, 3),
        "part": worst[1],
        "hex": worst[2],
    }


def plaque_border_issues(im, has_frame=False):
    """Inspect a wide generated 2D plaque texture (`w >= 3 * h`) for two common hand-drawn PIL layout defects:
    - `doubleBorder`: a 4-sided high-contrast 2D border rectangle drawn inside a plaque already wrapped in a 3D bezel;
    - `cramped`: glyph/icon ink in the central text band (`34%..66%` height) touching within `2.2%` of the left/right
      edge or colliding directly with a drawn inner side border."""
    w, h = im.size
    if w < 180 or h < 36 or w < 3.0 * h:
        return {"cramped": False, "doubleBorder": False}
    arr = np.asarray(im.convert("RGBA"), dtype=np.float32) / 255.0
    if float((arr[..., 3] > 0.5).mean()) < 0.75:
        return {"cramped": False, "doubleBorder": False}
    rgb_arr = arr[..., :3]
    # Estimate interior background from upper/lower quiet strips (18%..28% and 72%..82% height, 10%..90% width)
    y_q1, y_q2 = slice(max(1, int(h * 0.16)), max(2, int(h * 0.27))), slice(min(h - 2, int(h * 0.73)), min(h - 1, int(h * 0.84)))
    x_in = slice(int(w * 0.08), int(w * 0.92))
    quiet = np.concatenate([rgb_arr[y_q1, x_in].reshape(-1, 3), rgb_arr[y_q2, x_in].reshape(-1, 3)], axis=0)
    bg = np.median(quiet, axis=0) if len(quiet) else np.median(rgb_arr.reshape(-1, 3), axis=0)
    diff = np.linalg.norm(rgb_arr - bg, axis=-1)
    fg = diff > 0.24

    top_band = fg[:max(2, int(h * 0.13)), int(w * 0.12):int(w * 0.88)]
    bot_band = fg[min(h - 2, int(h * 0.87)):, int(w * 0.12):int(w * 0.88)]
    left_band = fg[int(h * 0.22):int(h * 0.78), :max(2, int(w * 0.035))]
    right_band = fg[int(h * 0.22):int(h * 0.78), min(w - 2, int(w * 0.965)):]
    has_top = bool(top_band.size and top_band.any(axis=0).mean() >= 0.78)
    has_bot = bool(bot_band.size and bot_band.any(axis=0).mean() >= 0.78)
    has_left = bool(left_band.size and left_band.any(axis=1).mean() >= 0.70)
    has_right = bool(right_band.size and right_band.any(axis=1).mean() >= 0.70)
    has_2d_box = has_top and has_bot and has_left and has_right
    double_border = bool(has_frame and has_2d_box)

    mid = fg[int(h * 0.34):int(h * 0.66), :]
    if not mid.size:
        return {"cramped": False, "doubleBorder": double_border}
    col_ink = mid.mean(axis=0) >= 0.12
    # Mask out a clean thin vertical border stroke (`<= 1.2%` wide) ONLY when separated from interior text by a dark gap
    margin_px = max(4, int(round(w * 0.024)))
    if has_2d_box:
        # Find where the left/right border stroke ends and check if text touches right up against or across it
        lx = int(w * 0.035)
        rx = w - int(w * 0.035)
        # In a cramped plaque (`stw ~ w`), ink bridges continuously across or sits within 6 px of the border stroke
        left_gap_clear = not fg[int(h * 0.36):int(h * 0.64), lx:min(w, lx + max(6, int(w * 0.015)))].any()
        right_gap_clear = not fg[int(h * 0.36):int(h * 0.64), max(0, rx - max(6, int(w * 0.015))):rx].any()
        outer_bleed = bool(fg[int(h * 0.36):int(h * 0.64), :2].any() or fg[int(h * 0.36):int(h * 0.64), -2:].any())
        cramped = bool(not left_gap_clear or not right_gap_clear or outer_bleed)
    else:
        cramped = bool(col_ink[:margin_px].any() or col_ink[-margin_px:].any())
    return {"cramped": cramped, "doubleBorder": double_border}


def from_oklab(lab):
    """OKLab (n, 3) → sRGB (n, 3) in 0–1 (clipped)."""
    lab = np.atleast_2d(np.asarray(lab, dtype=float))
    lms = lab @ np.array([[1.0, 1.0, 1.0],
                          [0.3963377774, -0.1055613458, -0.0894841775],
                          [0.2158037573, -0.0638541728, -1.2914855480]])
    lin = (lms ** 3) @ np.array([[4.0767416621, -1.2684380046, -0.0041960863],
                                 [-3.3077115913, 2.6097574011, -0.7034186147],
                                 [0.2309699292, -0.3413193965, 1.7076147010]])
    lin = np.clip(lin, 0, 1)
    return np.where(lin <= 0.0031308, lin * 12.92, 1.055 * np.power(lin, 1 / 2.4) - 0.055)


def lift(hex_, target=MELT + 0.2, against=STAGE):
    """The same colour made lighter, its hue and chroma kept (OKLab lightness raised), just enough to stand at
    `target`:1 on the stage: a navy stays a navy, only one the eye can find."""
    lab = oklab(np.array([rgb(hex_)]))[0]
    if contrast(hex_, against) >= target:
        return hex_.upper()
    lo, hi = lab[0], 1.0
    for _ in range(30):
        mid = (lo + hi) / 2
        h = hexof(from_oklab([[mid, lab[1], lab[2]]])[0])
        lo, hi = (mid, hi) if contrast(h, against) < target else (lo, mid)
    return hexof(from_oklab([[hi, lab[1], lab[2]]])[0]).upper()


def darkness(film, against=STAGE):
    """How much of the toy melts into a stage (`against`: its sky): the share of its surface in colours under
    MELT:1 (0–1)."""
    try:
        return float(sum(r["share"] for r in toy_colours(film, against) if r["contrast"] < MELT))
    except Exception:  # no toy yet, or one these colours cannot read
        return 0.0


def delivered():
    """The ids of the films this machine has delivered (engine/lib/ledger.py's ledger)."""
    import os
    p = Path(os.environ.get("CHRISHKAI_VIDEO_HOME") or Path.home() / ".chrishkai-video") / "ledger.json"
    try:
        return {e.get("id") for e in json.loads(p.read_text())}
    except Exception:
        return set()


def stage_of(hex_):
    """A stage in one colour (film.json look.stage "#RRGGBB": the toy's contrast colour, when neither dark nor
    a mid tone sets the toy off, a grey logo with blue in it, say): the camera sees that colour, the floor is a
    little darker at its edge and lighter in its middle (OKLab lightness, the hue kept)."""
    lab = oklab(np.array([rgb(hex_)]))[0]
    shade = lambda d: hexof(from_oklab([[max(0.0, min(1.0, lab[0] + d)), lab[1], lab[2]]])[0])  # noqa: E731
    return {"sky": hex_.upper(), "floorEdge": shade(-0.08), "floorRing": shade(-0.03), "floorMid": shade(0.03),
            "glass": shade(-0.05), "fade": hex_.upper(), "lookdev": shade(0.02),
            # a light stage (a white like the logo's own paper): the camera sees it as it is and the floor runs into
            # it with no horizon, the toy's contact shadow on it (engine/lib/look.py light_floor)
            "light": bool(lab[0] >= 0.85)}


HALO_L = 0.73  # the halo behind a dark toy: the stage's own hue at this OKLab lightness (a black toy reads on it)


def halo_of(sky):
    """The colour of the pool of light behind the toy on a stage whose sky is `sky`: the same hue, much lighter."""
    lab = oklab(np.array([rgb(sky)]))[0]
    return hexof(from_oklab([[max(HALO_L, lab[0] + 0.15), lab[1], lab[2]]])[0])


def halo_for(film, ignore_delivered=False):
    """film.json look.halo as {color, size, floor}, or None. By default a film whose stage turned mid or grey for
    its dark toy has one (a dark toy still sits close to a mid stage's tone); look.halo false turns it off, a
    {color, size, floor} sets it; a delivered film keeps the look it was approved on."""
    film = Path(film)
    try:
        F = json.loads((film / "film.json").read_text())
    except Exception:
        F = {}
    h = (F.get("look") or {}).get("halo")
    if h is False:
        return None
    name, stage = stage_for(film, ignore_delivered=ignore_delivered)
    if stage.get("light"):
        return None
    if h is None:
        if name not in ("mid", "grey") or (not ignore_delivered and (F.get("step") == "done" or F.get("id") in delivered())):
            return None
        h = {}
    return {"color": h.get("color") or halo_of(stage["sky"]), "size": float(h.get("size", 1.8)), "floor": float(h.get("floor", 0.5))}


def stage_for(film, ignore_delivered=False):
    """(name, palette) of the stage this film plays on: film.json look.stage when it says ("dark", "mid",
    "grey", or a colour "#RRGGBB": stage_of); else the dark stage, unless 15% or more of the toy melts into it
    and less melts into a mid one: the slate or the grey, whichever less of it melts into (the grey, on a tie, when
    what melts is blue); a delivered film keeps the dark one it was approved on."""
    film = Path(film)
    try:
        F = json.loads((film / "film.json").read_text())
    except Exception:
        F = {}
    name = (F.get("look") or {}).get("stage")
    if isinstance(name, str) and name.startswith("#") and len(name) == 7:
        return name.upper(), stage_of(name)
    if name not in STAGES and not ignore_delivered and (F.get("step") == "done" or F.get("id") in delivered()):
        name = "dark"  # a delivered film keeps the stage it was approved on
    if name not in STAGES:
        dark = darkness(film, STAGES["dark"]["sky"])
        name = "dark"
        if dark >= 0.15:
            # the hue of what melts, by how much of the toy it covers: blue (OKLab b under 0) wants the grey
            rows = [r for r in toy_colours(film, STAGES["dark"]["sky"]) if r["contrast"] < MELT]
            b = sum(oklab(np.array([rgb(r["hex"])]))[0][2] * r["share"] for r in rows) / max(1e-9, sum(r["share"] for r in rows))
            # the one of the two where less of the toy melts (a navy shirt melts into the slate, its own hue);
            # the hue of what melts settles a tie
            first = "grey" if b < -0.015 else "mid"
            melt = {m: darkness(film, STAGES[m]["sky"]) for m in ("mid", "grey")}
            mid = min(("mid", "grey"), key=lambda m: (round(melt[m], 3), m != first))
            if melt[mid] < dark:
                name = mid
    return name, STAGES[name]


def pin_look(film):
    """Persist an auto-selected non-dark stage and halo into film.json before delivery/ledger so reopening the film
    later never reverts its approved mid/grey stage back to dark."""
    film = Path(film)
    p = film / "film.json"
    if not p.exists():
        return None
    try:
        F = json.loads(p.read_text())
    except Exception:
        return None
    look = dict(F.get("look") or {})
    if look.get("stage"):
        return None
    name, _ = stage_for(film, ignore_delivered=True)
    if name == "dark":
        return None
    look["stage"] = name
    if "halo" not in look:
        h = halo_for(film, ignore_delivered=True)
        if h is not None:
            look["halo"] = h
    F["look"] = look
    p.write_text(json.dumps(F, ensure_ascii=False, indent=2) + "\n")
    return look


def problems(fc):
    """What will not read on the stage: (kind, row) for a big toy colour that melts, lettering under READ, confetti that melts."""
    out = [("toy", r) for r in fc["toy"] if r["share"] >= 0.1 and r["contrast"] < MELT]
    out += [("text", r) for r in fc["text"] if r["contrast"] < READ]
    out += [("twin", r) for r in fc["text"] if r.get("twin")]
    out += [("glow", r) for r in fc["text"] if r.get("glow")]
    out += [("confetti", r) for r in fc["confetti"] if r["contrast"] < MELT]
    return out


def creator_colours(pictures, k=10, seed=7):
    """The colours of the creator's own pictures [(label, path, weight)]: OKLab k-means over their pixels
    (transparent ones left out). Returns [{hex, share, light, chroma, hue, from}] by share, then the accents:
    the saturated ones, by share × chroma, a clear step apart."""
    from PIL import Image
    rng = np.random.default_rng(seed)
    px, wt, src = [], [], []
    for label, path, weight in pictures:
        im = Image.open(path).convert("RGBA")
        im.thumbnail((256, 256))
        a = np.asarray(im, dtype=float) / 255
        p = a[..., :3][a[..., 3] > 0.5]
        if len(p) > 6000:
            p = p[rng.choice(len(p), 6000, replace=False)]
        px.append(p)
        wt.append(np.full(len(p), weight / max(1, len(p))))
        src.append(np.full(len(p), label, dtype=object))
    px, wt, src = np.concatenate(px), np.concatenate(wt), np.concatenate(src)
    lab = oklab(px)
    centres = lab[rng.choice(len(lab), k, replace=False)]
    for _ in range(25):
        idx = np.argmin(((lab[:, None, :] - centres[None]) ** 2).sum(-1), axis=1)
        centres = np.array([np.average(lab[idx == j], axis=0, weights=wt[idx == j]) if (idx == j).any() else centres[j] for j in range(k)])
    rows = []
    for j in range(k):
        m = idx == j
        if not m.any():
            continue
        L, A, B = centres[j]
        froms = sorted(set(src[m]), key=lambda s: -wt[m][src[m] == s].sum())
        rows.append({"hex": hexof(np.average(px[m], axis=0, weights=wt[m])), "share": float(wt[m].sum() / wt.sum()),
                     "light": float(L), "chroma": float(math.hypot(A, B)), "hue": float(math.degrees(math.atan2(B, A)) % 360), "from": froms})
    rows.sort(key=lambda r: -r["share"])
    accents = []
    for r in sorted((r for r in rows if r["chroma"] >= 0.05 and 0.3 <= r["light"] <= 0.93), key=lambda r: -r["share"] * r["chroma"]):
        if all(abs((r["hue"] - a["hue"] + 180) % 360 - 180) > 25 for a in accents):
            accents.append(r)
    return rows, accents


def set_against(rows, toy=None, n=4):
    """Colours to set against the creator's own (the stage, a carpet, ropes, a plinth), never red by habit: their own
    background when it is plain (a logo's white paper); the hue opposite their main one, light, for the toy's darks
    to read on, and deep, for its lights; a deep of their own family; a neutral in their hue. rows: creator_colours'
    rows; toy: the toy's main colours (hexes; else their accents). Each [{hex, why, worst}], worst the lowest
    contrast of the toy's colours on it: a sheet to show the user, who picks."""
    toy = [t.upper() for t in (toy or [])] or [r["hex"] for r in rows if r["chroma"] >= 0.05][:3] or [rows[0]["hex"]]
    loud = [r for r in rows if r["chroma"] >= 0.04] or rows
    a = sum(math.cos(math.radians(r["hue"])) * r["share"] * r["chroma"] for r in loud)
    b = sum(math.sin(math.radians(r["hue"])) * r["share"] * r["chroma"] for r in loud)
    hue, opp = math.degrees(math.atan2(b, a)) % 360, (math.degrees(math.atan2(b, a)) + 180) % 360
    at = lambda L, c, h: hexof(from_oklab([[L, c * math.cos(math.radians(h)), c * math.sin(math.radians(h))]])[0]).upper()  # noqa: E731
    worst = lambda h, among=toy: round(min(contrast(t, h) for t in among), 2)  # noqa: E731
    light_of = lambda h: float(oklab(np.array([rgb(h)]))[0][0])  # noqa: E731
    darks, lights = [t for t in toy if light_of(t) < 0.6], [t for t in toy if light_of(t) >= 0.6]

    def best(Ls, among, chroma=0.09):  # the lightness in Ls where `among` stands best on the opposite hue
        c = lambda L: min(chroma, (1 - L) * 0.4 + 0.01)  # noqa: E731  less chroma near white: a pale tint, not a clipped cyan
        tries = [(L, worst(at(L, c(L), opp), among)) for L in Ls]
        top = max(w for _, w in tries)
        L = max(L for L, w in tries if w >= top * 0.95)
        return at(L, c(L), opp)
    out = []
    plain = next((r for r in rows if r["chroma"] < 0.03 and r["light"] > 0.88 and r["share"] >= 0.1), None)
    if plain:
        out.append({"hex": plain["hex"].upper(), "why": "their own background"})
    if darks:
        out.append({"hex": best([L / 100 for L in range(62, 97, 2)], darks), "why": "the hue opposite theirs, light: the toy's darks read on it"})
    if lights:
        out.append({"hex": best([L / 100 for L in range(14, 42, 2)], lights, 0.07), "why": "the hue opposite theirs, deep: the toy's lights read on it"})
    out.append({"hex": at(0.26, 0.06, hue), "why": "a deep of their own family"})
    out.append({"hex": at(0.55, 0.012, hue), "why": "a neutral in their hue"})
    return [{**c, "worst": worst(c["hex"])} for c in out[:n]]
