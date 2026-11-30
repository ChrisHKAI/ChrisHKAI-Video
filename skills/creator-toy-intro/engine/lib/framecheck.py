"""Post-render GPU shader / vertex-attribute blackout detector.

On long Cycles sequences (especially macOS Metal with concurrent MOVIE textures and high-poly
sculpted `.npz` meshes), a transient GPU buffer drop can cause `ShaderNodeAttribute("paint")`
on `finish="vinyl"` parts to evaluate as `(0, 0, 0)` for a stretch of frames while PNG headers
and IEND chunks stay structurally valid (e.g. frames 584, 594-631 of a 900-frame film).

This module projects two landmarks on the visible `hero` (`torso` at 0.36H and `crown` at 0.88H)
into 2D image coordinates across rendered frames, skips cut boundaries and frames occluded by a
closer `uiBox` card, and flags frames where BOTH landmarks suddenly collapse below 16% of the
film's own median hero brightness.
"""
import json
import math
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image

from pacing import motion, rotate_inv, track


def format_ranges(frames):
    runs, start, prev = [], None, None
    for f in sorted(set(int(x) for x in frames)):
        if start is None:
            start = prev = f
        elif f == prev + 1:
            prev = f
        else:
            runs.append((start, prev))
            start = prev = f
    if start is not None:
        runs.append((start, prev))
    return ",".join(f"{a}" if a == b else f"{a}-{b}" for a, b in runs)


def corrupted_hero_frames(film_dir, render_dir=None):
    """Return `{"frames": [...], "ranges": "...", "median": float, "checked": int}`."""
    film_dir = Path(film_dir)
    render_dir = Path(render_dir) if render_dir is not None else (film_dir / "build/render")
    empty = {"frames": [], "ranges": "", "median": 0.0, "checked": 0}
    if not render_dir.is_dir() or not (film_dir / "build/anim.json").is_file() or not (film_dir / "film.json").is_file():
        return empty
    try:
        F = json.loads((film_dir / "film.json").read_text(encoding="utf-8"))
        toy_path = film_dir / (F.get("toy") or "toy.json")
        toy_h = float(json.loads(toy_path.read_text(encoding="utf-8")).get("height", 0.118)) if toy_path.is_file() else 0.118
        anim = json.loads((film_dir / "build/anim.json").read_text(encoding="utf-8"))
    except Exception:
        return empty

    if "camera" not in (anim.get("tracks") or {}) or "hero" not in (anim.get("tracks") or {}):
        return empty

    png_map = {}
    for p in render_dir.iterdir():
        m = re.match(r"^(\d{4,})\.png$", p.name)
        if m:
            png_map[int(m.group(1))] = p
    if len(png_map) < 6:
        return empty

    sub = int(anim.get("sub", 1) or 1)
    S = int(anim.get("samples", 0) or 0)
    fps = float(anim.get("fps", F.get("format", {}).get("fps", 30)) or 30)
    if S <= 0:
        return empty

    cam_tr = track(anim, "camera")
    hero_tr = track(anim, "hero")
    raw_fov = (anim.get("scalars") or {}).get("fov", 35.0)
    if isinstance(raw_fov, (int, float)):
        fov_arr = np.full(S, float(raw_fov))
    elif len(raw_fov) and isinstance(raw_fov[0], (int, float)):
        fov_arr = np.asarray(raw_fov, dtype=float)
    else:
        fov_arr = np.interp(np.arange(S), [k[0] for k in raw_fov], [k[1] for k in raw_fov])

    _, cuts = motion(anim)

    # Pre-collect large foreground uiBox cards so wipes passing in front of the hero never false-trigger
    card_tracks = []
    for o in anim.get("objects") or []:
        g = o.get("geo") or {}
        if g.get("type") == "uiBox" and isinstance(g.get("rect"), list) and len(g["rect"]) >= 4:
            r = g["rect"]
            cw, ch = abs(float(r[2]) - float(r[0])), abs(float(r[3]) - float(r[1]))
            if cw >= 0.06 and ch >= 0.04:
                card_tracks.append((track(anim, o["name"]), cw * 0.55, ch * 0.55))

    def _occluded_by_card(s_idx, cam_pos, cam_q, hero_depth, ndc_x, ndc_y, t_tan, aspect):
        for ctr, hw, hh in card_tracks:
            sc = min(abs(ctr[s_idx, 7]), abs(ctr[s_idx, 8]))
            if sc < 0.05:
                continue
            cp = rotate_inv(cam_q, (ctr[s_idx, :3] - cam_pos)[None, :])[0]
            c_depth = -cp[2]
            if c_depth <= 0.04 or c_depth >= hero_depth - 0.015:
                continue
            cnx = cp[0] / (c_depth * t_tan * aspect)
            cny = cp[1] / (c_depth * t_tan)
            rx = (hw * ctr[s_idx, 7]) / (c_depth * t_tan * aspect)
            ry = (hh * ctr[s_idx, 8]) / (c_depth * t_tan)
            if abs(ndc_x - cnx) <= rx and abs(ndc_y - cny) <= ry:
                return True
        return False

    measured = []  # (frame_num, best_p92)
    for f_num in sorted(png_map):
        s_idx = min(S - 1, max(0, (f_num - 1) * sub))
        t_sec = (f_num - 1) / fps
        if any(abs(t_sec - ct) < 0.11 for ct in cuts):
            continue
        h_scale = float(min(abs(hero_tr[s_idx, 7]), abs(hero_tr[s_idx, 8]), abs(hero_tr[s_idx, 9])))
        if h_scale < 0.25:
            continue
        try:
            with Image.open(png_map[f_num]) as im:
                W, H = im.size
                if W < 32 or H < 32:
                    continue
                arr = np.asarray(im.convert("RGB"), dtype=np.float32)
        except Exception:
            continue

        aspect = W / H
        t_tan = math.tan(math.radians(float(fov_arr[min(s_idx, len(fov_arr) - 1)])) / 2.0)
        cam_pos = cam_tr[s_idx, :3]
        cam_q = cam_tr[s_idx:s_idx + 1, 3:7]
        rx_px = max(3, int(round(W * 0.0095)))
        ry_px = max(3, int(round(H * 0.013)))

        vals = []
        for frac in (0.36, 0.88):
            wp = hero_tr[s_idx, :3] + np.array([0.0, frac * toy_h * hero_tr[s_idx, 8], 0.0])
            cp = rotate_inv(cam_q, (wp - cam_pos)[None, :])[0]
            depth = -cp[2]
            if depth <= 0.06:
                continue
            ndc_x = cp[0] / (depth * t_tan * aspect)
            ndc_y = cp[1] / (depth * t_tan)
            if abs(ndc_x) > 0.88 or abs(ndc_y) > 0.88:
                continue
            if _occluded_by_card(s_idx, cam_pos, cam_q, depth, ndc_x, ndc_y, t_tan, aspect):
                continue
            px = int(round((ndc_x * 0.5 + 0.5) * W))
            py = int(round((0.5 - ndc_y * 0.5) * H))
            if rx_px < px < W - rx_px and ry_px < py < H - ry_px:
                patch = arr[py - ry_px:py + ry_px, px - rx_px:px + rx_px]
                vals.append(float(np.percentile(patch, 92)))
        if len(vals) == 2:
            measured.append((f_num, max(vals)))

    if len(measured) < 6:
        return {"frames": [], "ranges": "", "median": 0.0, "checked": len(measured)}

    med = float(np.median([v for _, v in measured]))
    if med < 85.0:
        # Dark/black toys naturally sit low in sRGB; skip blackout heuristic so dark characters never false-trigger
        return {"frames": [], "ranges": "", "median": round(med, 1), "checked": len(measured)}

    thresh = max(22.0, 0.16 * med)
    bad = [f_num for f_num, val in measured if val < thresh]
    return {
        "frames": bad,
        "ranges": format_ranges(bad),
        "median": round(med, 1),
        "checked": len(measured),
    }


if __name__ == "__main__":
    fdir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.cwd()
    rdir = Path(sys.argv[2]) if len(sys.argv) > 2 else (fdir / "build/render")
    print(json.dumps(corrupted_hero_frames(fdir, rdir)))
