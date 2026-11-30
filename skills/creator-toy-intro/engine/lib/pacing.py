"""Pacing, from the film's own numbers before anything renders (build/anim.json,
timeline.json, reads.json): where nothing new happens for more than two bars,
where the toy hops about with nothing else going on, whether a hit comes in the
first 3 s, and whether every line the viewer reads stays long enough to read.

Something new is a sound cue, a cut, or a thing other than the toy that starts
to move or comes into view after resting. The toy moving is not news on its own
(a user, of a cut: "公仔跳左幾下，其實唔使"), nor is what drifts all the time.
A line still being read excuses a quiet stretch.

The rules are other people's measurements: huashu-motion's rhythm notes (a hook
in the first 3 s; never two bars without something new) and lemo-opuscar's read
check (Chinese at 4.5 characters a second, plus 1.5 s to find the line); a Latin
word or a number reads at three a second.
"""
import json
import re
from pathlib import Path

import numpy as np

TOY = "hero"  # the toy's objects: hero and hero_<part>
HOP = {"boing", "pomf"}  # a hop's sounds
HITS = {"pop", "lock", "slam", "tower"}  # the cues that are hits
REST = 0.4  # s still before a start counts as new
DRIFT = 0.7  # moving in more of the film than this: background


def need(text):
    """Seconds to read a line: 4.5 Chinese characters a second, three Latin words or numbers a second, and 1.5 s to find it."""
    cjk = len(re.findall(r"[぀-ヿ㐀-鿿豈-﫿가-힯]", text))
    words = len(re.findall(r"[A-Za-z0-9@#]+(?:[,.'%+][A-Za-z0-9]+)*%?", text))
    return cjk / 4.5 + words / 3 + 1.5


def motion(anim):
    """When things other than the toy start to move or come into view: [(t, name)], and the cuts' times.
    A track keeps only the samples where something changes (linear keys between them); a key a hair
    before a whole sample marks a cut."""
    S, rate = anim["samples"], anim["fps"] * anim["sub"]
    idx = np.arange(S)
    starts, cuts = [], set()
    for name, keys in anim["tracks"].items():
        if not keys:
            continue
        k = np.array(sorted(keys, key=lambda x: x[0]), dtype=float)
        if k.ndim != 2 or k.shape[1] < 2:
            continue
        whole = np.abs(k[:, 0] - np.round(k[:, 0])) < 1e-6
        if name == "camera":
            cuts.update(round((i + 0.02) / rate, 3) for i in k[~whole, 0])
        if name == "camera" or name == TOY or name.startswith(TOY + "_") or len(k) < 2:
            continue
        v = np.stack([np.interp(idx, k[:, 0], k[:, j]) for j in range(1, k.shape[1])], axis=1)
        moving = np.abs(np.diff(v, axis=0)).max(axis=1) > 2e-4  # sample s → s+1
        if moving.mean() > DRIFT:
            continue
        r = int(REST * rate)
        for s in np.flatnonzero(moving & ~np.r_[False, moving[:-1]]):
            if not moving[max(0, s - r):s].any():
                starts.append((round(s / rate, 3), name))
    return sorted(starts), sorted(cuts)


def track(anim, name):
    """An object's transform at every sample: (S, 10) position, quaternion (x, y, z, w), scale."""
    S = anim["samples"]
    raw = anim["tracks"].get(name) or []
    if not raw:
        o = next((x for x in anim.get("objects") or [] if x.get("name") == name), None)
        tr = (o or {}).get("tr") or [0, -2, 0, 0, 0, 0, 1, 0, 0, 0]
        return np.tile(np.array(tr, dtype=float), (S, 1))
    k = np.array(sorted(raw, key=lambda x: x[0]), dtype=float)
    return np.stack([np.interp(np.arange(S), k[:, 0], k[:, j]) for j in range(1, k.shape[1])], axis=1)


def rotate_inv(q, v):
    """v (S, 3) by the inverse of the quaternions q (S, 4: x, y, z, w)."""
    u, w = -q[:, :3], q[:, 3:4]
    t = 2 * np.cross(u, v)
    return v + w * t + np.cross(u, t)


SMALL = 0.08  # the toy under this share of the frame's height reads as a speck
SHRUNK = 0.22  # custom beat median toy height under this looks shrunk beside the paper storyboard frames (~30–45%)
LONG = 1.5  # s: a stretch that long counts


def toy_on_screen(film, anim):
    """How big the toy stands in the frame at every sample: (share of the frame's height, on screen), from the
    camera's and the toy's tracks (Three.js space: the camera looks down its -z, fov is vertical degrees)."""
    F = json.loads((Path(film) / "film.json").read_text())
    toy = json.loads((Path(film) / F.get("toy", "toy.json")).read_text())
    if "camera" not in anim["tracks"] or TOY not in anim["tracks"]:
        return None
    cam, hero = track(anim, "camera"), track(anim, TOY)
    fov = np.array(anim["scalars"].get("fov") or [35.0], dtype=float)
    fov = np.interp(np.arange(len(cam)), np.linspace(0, len(cam) - 1, len(fov)), fov) if len(fov) > 1 else np.full(len(cam), fov[0])
    w, h = F["format"]["size"]
    c = np.array(toy.get("center", [0, toy.get("height", 0.1) / 2, 0]), dtype=float)
    centre = hero[:, :3] + c * hero[:, 7:10]
    v = rotate_inv(cam[:, 3:7], centre - cam[:, :3])
    depth = -v[:, 2]
    half = np.tan(np.radians(fov) / 2)
    share = np.where(depth > 1e-3, toy.get("height", 0.1) * hero[:, 8] / np.maximum(depth, 1e-3) / (2 * half), 0)
    x, y = v[:, 0] / np.maximum(depth, 1e-3) / (half * w / h), v[:, 1] / np.maximum(depth, 1e-3) / half
    shown = (hero[:, 8] > 1e-2) & (depth > 1e-3)
    return share, shown & (np.abs(x) < 1) & (np.abs(y) < 1), shown


def worlds(anim):
    """world(name): (S, 10) as track(), its parents' transforms put on it (the root only turns the world z-up)."""
    tr, S = anim.get("tracks") or {}, anim["samples"]
    objs = {o["name"]: o for o in anim["objects"]}
    memo = {}

    def world(n):
        if n not in memo:
            o = objs.get(n) or {}
            own = track(anim, n) if n in tr else np.tile(np.array(o.get("tr") or [0, 0, 0, 0, 0, 0, 1, 1, 1, 1], float), (S, 1))
            if o.get("parent") in objs:
                P = world(o["parent"])
                own = np.concatenate([P[:, :3] + rotate(P[:, 3:7], own[:, :3] * P[:, 7:10]), qmul(P[:, 3:7], own[:, 3:7]), own[:, 7:10] * P[:, 7:10]], axis=1)
            memo[n] = own
        return memo[n]
    return world


def _extent(geo):
    """A paper's half size in its own axes (x, y, z) and its face's middle, or None for a shape not known here."""
    t = geo.get("type")
    if t in ("box", "roundBox"):
        return np.array(geo["size"], float) / 2, np.zeros(3)
    if t == "plane":
        w, h = geo["w"], geo["h"]
        return (np.array([w / 2, 1e-3, h / 2]) if geo.get("flat") else np.array([w / 2, h / 2, 1e-3])), np.zeros(3)
    if t == "curve" and geo.get("rings"):
        pts = np.array([q[:2] for r in geo["rings"] for q in r], float)
        lo, hi = pts.min(axis=0), pts.max(axis=0)
        d = float(geo.get("depth", 0.002))
        return np.array([*(hi - lo) / 2, d / 2]), np.array([*(hi + lo) / 2, d / 2])
    return None


def on_paper(anim, names, papers, near=0.03):
    """{letter: the paper it is printed on or stands against, or None (the stage behind it)}: of the papers shown with
    it, the one whose face it lies over and nearest to, at the samples where the letter is at its size; a letter's
    paper is the one it is on most of the time it is shown. papers: {name: geo}."""
    world = worlds(anim)
    ext = {n: e for n, g in papers.items() if (e := _extent(g)) is not None}
    out = {}
    for n in names:
        L = world(n)
        on = np.abs(L[:, 7:10]).max(axis=1) > 1e-3
        if not on.any():
            continue
        best = np.full(len(L), np.inf)
        pick = np.array([None] * len(L), dtype=object)
        for p, (half, mid) in ext.items():
            P = world(p)
            sz = np.abs(P[:, 7:10])
            shown = sz.max(axis=1) > 1e-3
            loc = rotate_inv(P[:, 3:7], L[:, :3] - P[:, :3]) / np.maximum(sz, 1e-6) - mid
            # over its face on its two wide axes (a little past the edge: a letter's origin is its baseline's end);
            # its thin axis is how far off the face the letter is
            thin = int(np.argmin(half))
            wide = [i for i in range(3) if i != thin]
            over = np.all(np.abs(loc[:, wide]) <= half[wide] * 1.08 + 0.004, axis=1)
            off = np.abs(loc[:, thin]) * sz[:, thin] - half[thin] * sz[:, thin]
            ok = on & shown & over & (off < near)
            closer = ok & (off < best)
            best[closer], pick[closer] = off[closer], p
        got = [x for x in pick[on]]
        top = max(set(got), key=got.count) if got else None
        out[n] = top
    return out


def seen(anim, names, aspect):
    """Those of `names` that come into the camera's frame at their size on some sample: not shrunk away, not parked
    under the floor or behind the camera (a template's digits that sink with its page). A part goes where its parent
    takes it; without a camera, what is at its size is seen."""
    tr = anim.get("tracks") or {}
    world = worlds(anim)
    if "camera" not in tr:
        return {n for n in names if (np.abs(world(n)[:, 7:10]).max(axis=1) > 1e-3).any()}
    cam = track(anim, "camera")
    fov = np.array(anim["scalars"].get("fov") or [35.0], dtype=float)
    fov = np.interp(np.arange(len(cam)), np.linspace(0, len(cam) - 1, len(fov)), fov) if len(fov) > 1 else np.full(len(cam), fov[0])
    half = np.tan(np.radians(fov) / 2)
    out = set()
    for n in names:
        o = world(n)
        v = rotate_inv(cam[:, 3:7], o[:, :3] - cam[:, :3])
        depth = np.maximum(-v[:, 2], 1e-3)
        x, y = v[:, 0] / depth / (half * aspect), v[:, 1] / depth / half
        if ((np.abs(o[:, 7:10]).max(axis=1) > 1e-3) & (-v[:, 2] > 1e-3) & (np.abs(x) < 1.1) & (np.abs(y) < 1.1)).any():
            out.add(n)
    return out


def stretches(mask, rate, at_least=LONG):
    """[(t0, t1)] where mask holds for at least `at_least` seconds."""
    out, i, n = [], 0, len(mask)
    while i < n:
        if not mask[i]:
            i += 1
            continue
        j = i
        while j < n and mask[j]:
            j += 1
        if (j - i) / rate >= at_least:
            out.append((round(i / rate, 2), round(j / rate, 2)))
        i = j
    return out


def letters(anim, prefix=""):
    """The objects that are lettering, under a prefix: those that say so ("letter": the character, lettering.js and
    the beats), else (a beat of its own that does not) glyph curves in a type material that are not an edge."""
    objs = [o for o in anim["objects"] if o["name"].startswith(prefix)]
    said = [o for o in objs if o.get("letter")]
    if said:
        return said
    return [o for o in objs if (o.get("geo") or {}).get("type") == "curve" and (o.get("mat") or {}).get("type") == "type" and not (o.get("mat") or {}).get("outline")]


def lettering_shown(anim, segments):
    """Each beat's lettering as the viewer sees it: [(beat k, t0, t1, names)] where its letters are at their size
    (letters(): what says it is lettering, under the beat's prefix), from anim.json in film time."""
    rate = anim["fps"] * anim["sub"]
    beats = [s for s in segments or [] if s["kind"] == "beat"]
    out = []
    for k, seg in enumerate(beats):
        names = [o["name"] for o in letters(anim, f"beat{k}_") if o["name"] in anim["tracks"]]
        if not names:
            continue
        size = np.max([np.min(np.abs(track(anim, n)[:, 7:10]), axis=1) for n in names], axis=0)
        lo, hi = int(seg["f0"] * rate), int(seg["f1"] * rate)
        on = np.zeros(len(size), bool)
        on[lo:hi] = size[lo:hi] > 0.5 * max(float(size[lo:hi].max(initial=0)), 1e-6)
        for a, z in stretches(on, rate, 0.5):
            out.append((k, a, z, names))
    return out


def _merge_spans(spans):
    """Merge overlapping [t0, t1] spans so two concurrent reads lines never double-count coverage."""
    pts = sorted((float(a), float(b)) for a, b in spans if b > a)
    if not pts:
        return []
    merged = [list(pts[0])]
    for a, b in pts[1:]:
        if a <= merged[-1][1] + 1e-6:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    return merged


def unread_lettering(anim, segments, reads):
    """Lettering a beat shows that its reads do not cover. Groups letters per line (`kit.declareLine` / `kit.readout`)
    and, when a `reads` interval overlaps a staggered typing line (whose `reads` start at `LOCK` once its last letter
    lands, per `beats/phrase.js`), measures coverage against the settled window where all letters of the line are up."""
    import re
    rate = anim["fps"] * anim["sub"]
    beats = [s for s in segments or [] if s["kind"] == "beat"]
    out = []
    for k, seg in enumerate(beats):
        objs = [o for o in letters(anim, f"beat{k}_") if o["name"] in anim["tracks"]]
        if not objs:
            continue
        groups = {}
        for o in objs:
            key = f"beat{k}_readout" if o.get("step") else (f"beat{k}_{o['line']}" if o.get("line") else re.sub(r"\d+$", "", o["name"]))
            groups.setdefault(key, []).append(o)
        lo_seg, hi_seg = int(seg["f0"] * rate), int(seg["f1"] * rate)
        seen_spans = {}
        for grp in groups.values():
            names = [o["name"] for o in grp]
            per_letter = [np.min(np.abs(track(anim, n)[:, 7:10]), axis=1) for n in names]
            any_sz = np.max(per_letter, axis=0)
            on = np.zeros(len(any_sz), bool)
            peak = max(float(any_sz[lo_seg:hi_seg].max(initial=0)), 1e-6)
            on[lo_seg:hi_seg] = any_sz[lo_seg:hi_seg] > 0.5 * peak
            is_step = any(o.get("step") for o in grp)
            all_on = None
            if not is_step and len(per_letter) > 1:
                all_on = np.ones(len(any_sz), bool)
                for s_arr in per_letter:
                    l_peak = max(float(s_arr[lo_seg:hi_seg].max(initial=0)), 1e-6)
                    all_on &= s_arr > 0.5 * l_peak
            for a, z in stretches(on, rate, 0.5):
                raw_cover = _merge_spans([(max(a, r["at"][0]), min(z, r["at"][1])) for r in reads or [] if r["at"][1] > a and r["at"][0] < z])
                if not raw_cover:
                    key_span = (a, z)
                    entry = seen_spans.setdefault(key_span, {"beat": k, "at": [a, z], "said": 0.0, "names": []})
                    for n in names:
                        if len(entry["names"]) < 3 and n not in entry["names"]:
                            entry["names"].append(n)
                    continue
                sa, sz = a, z
                if all_on is not None:
                    i0, i1 = int(a * rate), min(int(z * rate), len(all_on))
                    sub = all_on[i0:i1]
                    if int(sub.sum()) >= max(1, int(0.4 * rate)):
                        sa = round((i0 + int(np.argmax(sub))) / rate, 2)
                        sz = round((i0 + len(sub) - int(np.argmax(sub[::-1]))) / rate, 2)
                settled_cover = _merge_spans([(max(sa, r["at"][0]), min(sz, r["at"][1])) for r in reads or [] if r["at"][1] > sa and r["at"][0] < sz])
                said = sum(t1 - t0 for t0, t1 in settled_cover)
                if sz - sa - said > 0.5:
                    key_span = (sa, sz)
                    entry = seen_spans.setdefault(key_span, {"beat": k, "at": [sa, sz], "said": round(said, 2), "names": []})
                    for n in names:
                        if len(entry["names"]) < 3 and n not in entry["names"]:
                            entry["names"].append(n)
        out.extend(seen_spans.values())
    return out


SLANT = 15  # degrees: a line read turned further than this from the camera shows the tops or sides of its letters


def qmul(a, b):
    """The quaternions a then b, row by row (S, 4: x, y, z, w)."""
    ax, ay, az, aw = a.T
    bx, by, bz, bw = b.T
    return np.stack([aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
                     aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz], axis=1)


def rotate(q, v):
    """v (S, 3) by the quaternions q (S, 4: x, y, z, w)."""
    u, w = q[:, :3], q[:, 3:4]
    t = 2 * np.cross(u, v)
    return v + w * t + np.cross(u, t)


def slanted(anim, segments):
    """Where a beat's lettering stands turned from the camera while it is on: [{beat, at, deg, names}], the letters'
    median angle between the way they face (+z) and the way to the camera, over a stretch of half a second or more.
    Only letters visible at each sample (scale > 1e-3) count, so a hidden earlier/later line in the same beat never
    skews the angle of the line currently on screen."""
    if "camera" not in anim["tracks"]:
        return []
    rate = anim["fps"] * anim["sub"]
    cam = track(anim, "camera")
    out = []
    for k, a, z, names in lettering_shown(anim, segments):
        lo, hi = int(a * rate), min(int(z * rate), len(cam))
        if hi - lo < 2:
            continue
        degs, vis_names = [], []
        for n in names:
            tr = track(anim, n)[lo:hi]
            vis = np.min(np.abs(tr[:, 7:10]), axis=1) > 1e-3
            if not vis.any():
                continue
            face = rotate(tr[:, 3:7], np.tile([0.0, 0.0, 1.0], (len(tr), 1)))
            to = cam[lo:hi, :3] - tr[:, :3]
            to /= np.maximum(np.linalg.norm(to, axis=1, keepdims=True), 1e-9)
            ang = np.degrees(np.arccos(np.clip(np.sum(face * to, axis=1), -1, 1)))
            degs.append(np.where(vis, ang, np.nan))
            vis_names.append((n, float(np.nanmedian(np.where(vis, ang, np.nan)))))
        if not degs:
            continue
        mat = np.array(degs)
        per_sample = np.array([float(np.nanmedian(col)) for col in mat.T if np.isfinite(col).any()])
        if not len(per_sample):
            continue
        deg = float(np.median(per_sample))
        if deg > SLANT:
            bad = [n for n, d in vis_names if d > SLANT] or [n for n, _ in vis_names]
            out.append({"beat": k, "at": [a, z], "deg": round(deg), "names": bad[:3]})
    return out


def visual_holds(anim, segments, bar, reads=None):
    """Custom beat stretches (> max(2.25 * bar, 4.5) s) where foreground showcase cards, plaques and 3D lettering sit
    visually unchanged—even when background SFX cues (`glint`, `push`) or tiny hover bobbing hide the lull from `dead`."""
    rate = anim["fps"] * anim["sub"]
    S = anim["samples"]
    idx = np.arange(S)
    max_hold = max(2.25 * bar, 4.5)
    tr_map = anim.get("tracks") or {}
    skip_re = re.compile(r"^beat\d+_(?:bg|cyc|floor|flake|spark|bit|glow|confetti|burst|beam|strip|route|lane|carpet|runway)")
    beats = [s for s in segments or [] if s.get("kind") == "beat"]
    cam_v = track(anim, "camera") if "camera" in tr_map and len(tr_map["camera"]) >= 2 else None
    out = []
    for k, seg in enumerate(beats):
        f0, f1 = float(seg["f0"]), float(seg["f1"])
        if f1 - f0 <= max_hold + 0.5:
            continue
        lo, hi = max(0, int(round(f0 * rate))), min(S, int(round(f1 * rate)))
        if hi - lo < 4:
            continue
        pref = f"beat{k}_"
        story_objs = []
        for o in anim.get("objects") or []:
            nm = o["name"]
            if not nm.startswith(pref) or nm not in tr_map or len(tr_map[nm]) < 2 or skip_re.match(nm):
                continue
            geo_t = (o.get("geo") or {}).get("type")
            mat_t = (o.get("mat") or {}).get("type")
            if o.get("letter") or nm.endswith("_plate") or geo_t == "uiBox" or mat_t in ("ui", "sticker", "card2d"):
                story_objs.append(nm)
        if not story_objs:
            continue
        ev_ts = [f0]
        r_win = max(1, int(0.30 * rate))
        for nm in story_objs:
            keys = np.array(sorted(tr_map[nm], key=lambda x: x[0]), dtype=float)
            v = np.stack([np.interp(idx[lo:hi], keys[:, 0], keys[:, j]) for j in range(1, keys.shape[1])], axis=1)
            dv = np.abs(np.diff(v, axis=0))
            pos_move = np.linalg.norm(dv[:, :3], axis=1) > (0.08 / rate)  # > 80 mm/s real card slide/flip (ignores hover)
            sc_move = dv[:, 7:10].max(axis=1) > 0.02  # card/letter pop-in, hide or readout digit step
            sig = pos_move | sc_move
            if sig.mean() > DRIFT:
                continue
            for s_rel in np.flatnonzero(sig & ~np.r_[False, sig[:-1]]):
                if not sig[max(0, s_rel - r_win):s_rel].any():
                    ev_ts.append(round((lo + s_rel) / rate, 2))
            for s_end in np.flatnonzero(~sig & np.r_[False, sig[:-1]]):
                ev_ts.append(round((lo + s_end) / rate, 2))
        if cam_v is not None:
            cv = cam_v[lo:hi]
            cam_move = np.linalg.norm(np.diff(cv[:, :3], axis=0), axis=1) > (0.18 / rate)
            if cam_move.mean() <= DRIFT:
                for s_rel in np.flatnonzero(cam_move & ~np.r_[False, cam_move[:-1]]):
                    ev_ts.append(round((lo + s_rel) / rate, 2))
        end_guard = max(f0, f1 - 0.35)
        ev_ts.append(round(end_guard, 2))
        ordered = sorted(set(t for t in ev_ts if f0 <= t <= end_guard + 1e-6))
        for a, z in zip(ordered, ordered[1:]):
            if z - a <= max_hold + 1e-6:
                continue
            held = [r for r in reads or [] if r["at"][0] <= a + 0.25 and r["at"][1] >= z - 0.25 and z - a <= need(r["text"]) + 0.5]
            if not held:
                out.append((round(a, 2), round(z, 2)))
    return out


def post_lock_holds(anim, tl, max_tail=2.35):
    """Custom beat tails (> max_tail s) after a rolling 3D counter (`step: true` digits + `lock` cue) locks where no
    new showcase card or banner arrives before the segment cut—the exact 'counter stops at 15.0 s and freezes for 2.5 s'
    lull viewers feel even when total beat length is under 4.5 s."""
    rate = anim["fps"] * anim["sub"]
    S = anim["samples"]
    idx = np.arange(S)
    tr_map = anim.get("tracks") or {}
    cues = tl.get("cues") or []
    beats = [s for s in tl.get("SEGMENTS") or [] if s.get("kind") == "beat"]
    out = []
    for k, seg in enumerate(beats):
        f0, f1 = float(seg["f0"]), float(seg["f1"])
        pref = f"beat{k}_"
        step_objs = [o["name"] for o in anim.get("objects") or [] if o["name"].startswith(pref) and o.get("step") and tr_map.get(o["name"])]
        if not step_objs:
            continue
        locks = sorted(float(c["t"]) for c in cues if c.get("kind") == "lock" and f0 + 0.5 <= float(c["t"]) <= f1 - 0.1)
        if not locks:
            continue
        lock_t = locks[-1]
        tail = f1 - lock_t
        if tail <= max_tail + 1e-6:
            continue
        lo = min(S - 1, max(0, int(round((lock_t + 0.30) * rate))))
        hi = min(S, max(lo + 1, int(round((f1 - 0.35) * rate))))
        if hi - lo < 4:
            continue
        later_reveal = False
        for o in anim.get("objects") or []:
            nm = o["name"]
            if not nm.startswith(pref) or o.get("step") or not tr_map.get(nm):
                continue
            geo_t = (o.get("geo") or {}).get("type")
            mat_t = (o.get("mat") or {}).get("type")
            if not (nm.endswith("_plate") or geo_t == "uiBox" or mat_t in ("ui", "sticker", "card2d")):
                continue
            keys = np.array(sorted(tr_map[nm], key=lambda x: x[0]), dtype=float)
            if keys.ndim != 2 or len(keys) < 2:
                continue
            sc = np.min(np.abs(np.stack([np.interp(idx, keys[:, 0], keys[:, j]) for j in (8, 9, 10)], axis=1)), axis=1)
            peak = float(sc[int(f0 * rate):min(S, int(f1 * rate))].max(initial=0))
            if peak < 1e-2:
                continue
            was_off = sc[max(0, lo - 2)] < 0.25 * peak
            came_on = (sc[lo:hi] > 0.65 * peak).any()
            if was_off and came_on:
                later_reveal = True
                break
        if not later_reveal:
            out.append((round(lock_t, 2), round(f1, 2)))
    return out


def post_reveal_holds(anim, tl, reads=None, max_tail=3.20):
    """Custom showcase beat tails (> max_tail s) after the LAST card/plaque/headline arrival where neither a counter
    locks nor the camera pushes in (> 14 cm) before the exit—catching 3.5 s mid-beat freezes that stay just under
    `visual_holds`'s 4.5 s full-beat ceiling."""
    rate = anim["fps"] * anim["sub"]
    S = anim["samples"]
    if S < 8:
        return []
    idx = np.arange(S)
    tr_map = anim.get("tracks") or {}
    cues = tl.get("cues") or []
    beats = [s for s in tl.get("SEGMENTS") or [] if s.get("kind") == "beat"]
    skip_re = re.compile(r"^beat\d+_(?:p_|back$|avatar$|cyc|bg|floor|bleed|wall$)")
    cam_v = None
    if "camera" in tr_map and len(tr_map["camera"]) >= 2:
        ck = np.array(sorted(tr_map["camera"], key=lambda x: x[0]), dtype=float)
        cam_v = np.stack([np.interp(idx, ck[:, 0], ck[:, j]) for j in range(1, 4)], axis=1)
    out = []
    for k, seg in enumerate(beats):
        if seg.get("wide"):
            continue
        f0, f1 = float(seg["f0"]), float(seg["f1"])
        if f1 - f0 < 5.2:
            continue
        pref = f"beat{k}_"
        story_objs = []
        for o in anim.get("objects") or []:
            nm = o["name"]
            if not nm.startswith(pref) or o.get("step") or nm not in tr_map or len(tr_map[nm]) < 2 or skip_re.match(nm):
                continue
            geo_t = (o.get("geo") or {}).get("type")
            mat_t = (o.get("mat") or {}).get("type")
            if o.get("letter") or nm.endswith("_plate") or geo_t == "uiBox" or mat_t in ("ui", "sticker", "card2d"):
                story_objs.append(nm)
        if not story_objs:
            continue
        lo, hi = max(0, int(round((f0 + 0.45) * rate))), min(S, int(round((f1 - 0.50) * rate)))
        if hi - lo < 6:
            continue
        rev_ts = []
        for nm in story_objs:
            keys = np.array(sorted(tr_map[nm], key=lambda x: x[0]), dtype=float)
            v = np.stack([np.interp(idx[lo:hi], keys[:, 0], keys[:, j]) for j in range(1, keys.shape[1])], axis=1)
            dv = np.abs(np.diff(v, axis=0))
            pos_move = np.linalg.norm(dv[:, :3], axis=1) > (0.08 / rate)
            sc_move = dv[:, 7:10].max(axis=1) > 0.02
            sig = pos_move | sc_move
            if sig.mean() > DRIFT or not sig.any():
                continue
            last_rel = int(np.flatnonzero(sig)[-1])
            rev_ts.append((lo + last_rel) / rate)
        if not rev_ts:
            continue
        last_rev = max(rev_ts)
        end_guard = f1 - 0.35
        if end_guard - last_rev <= max_tail + 1e-6:
            continue
        if any(c.get("kind") == "lock" and last_rev - 0.1 <= float(c["t"]) <= f1 for c in cues):
            continue
        if cam_v is not None:
            clo = min(S - 1, max(0, int(round((last_rev + 0.25) * rate))))
            chi = min(S, max(clo + 2, int(round(end_guard * rate))))
            cv = cam_v[clo:chi]
            if len(cv) >= 2 and (
                float(np.linalg.norm(cv[-1] - cv[0])) > 0.14
                or bool((np.linalg.norm(np.diff(cv, axis=0), axis=1) > (0.18 / rate)).any())
            ):
                continue
        reading_tail = [
            r for r in (reads or [])
            if r["at"][0] >= last_rev - 0.45 and r["at"][1] >= end_guard - 0.25 and (end_guard - last_rev) <= need(r["text"]) + 0.75
        ]
        if not reading_tail:
            out.append((round(last_rev, 2), round(f1, 2)))
    return out


def phantom_cues(anim, tl, starts=None, window=0.40):
    """Punctuated impact/reveal cues (`boing`, `ding`, `slam`, `pop`) inside custom beats that fire during a visually
    static hold—no stage object pop/slide, no counter lock, and no hero hop or gesture within ±window s."""
    rate = anim["fps"] * anim["sub"]
    S = anim["samples"]
    if S < 6:
        return []
    idx = np.arange(S)
    tr_map = anim.get("tracks") or {}
    cues = tl.get("cues") or []
    beats = [s for s in tl.get("SEGMENTS") or [] if s.get("kind") == "beat"]
    if not beats or not cues:
        return []
    if starts is None:
        starts, _ = motion(anim)
    start_ts = [float(t) for t, _ in starts] + [float(c["t"]) for c in cues if c.get("kind") == "lock"]

    hero_act = np.zeros(max(1, S - 1), dtype=bool)
    if "hero" in tr_map and len(tr_map["hero"]) >= 2:
        hk = np.array(sorted(tr_map["hero"], key=lambda x: x[0]), dtype=float)
        hv = np.stack([np.interp(idx, hk[:, 0], hk[:, j]) for j in range(1, hk.shape[1])], axis=1)
        hdv = np.abs(np.diff(hv, axis=0))
        hero_act |= (hdv[:, 1] > (0.12 / rate)) | (np.hypot(hdv[:, 0], hdv[:, 2]) > (0.22 / rate)) | (hdv[:, 7:10].max(axis=1) > 0.025)
    for nm, rows in tr_map.items():
        if not re.match(r"^hero_(?:arm|hand|forearm|wrist|paw|leg)", nm) or len(rows) < 2:
            continue
        lk = np.array(sorted(rows, key=lambda x: x[0]), dtype=float)
        lv = np.stack([np.interp(idx, lk[:, 0], lk[:, j]) for j in range(4, 8)], axis=1)
        hero_act |= np.abs(np.diff(lv, axis=0)).max(axis=1) > 0.030

    out = []
    skip_part = re.compile(r"^beat\d+_(?:spark|confetti|flake|bit)")
    win_s = max(2, int(round(window * rate)))
    for k, seg in enumerate(beats):
        f0, f1 = float(seg["f0"]), float(seg["f1"])
        pref = f"beat{k}_"
        beat_cues = [c for c in cues if c.get("kind") in ("boing", "ding", "slam", "pop") and f0 + 0.45 <= float(c["t"]) <= f1 - 0.45]
        if not beat_cues:
            continue
        obj_act = np.zeros(max(1, S - 1), dtype=bool)
        for nm, rows in tr_map.items():
            if not nm.startswith(pref) or skip_part.match(nm) or len(rows) < 2:
                continue
            ok = np.array(sorted(rows, key=lambda x: x[0]), dtype=float)
            ov = np.stack([np.interp(idx, ok[:, 0], ok[:, j]) for j in range(1, ok.shape[1])], axis=1)
            odv = np.abs(np.diff(ov, axis=0))
            sig = (np.linalg.norm(odv[:, :3], axis=1) > (0.07 / rate)) | (odv[:, 7:10].max(axis=1) > 0.02)
            if sig.mean() <= DRIFT:
                obj_act |= sig
        for c in beat_cues:
            ct = float(c["t"])
            if any(abs(ct - st) <= window for st in start_ts):
                continue
            center = int(round(ct * rate))
            a = max(0, center - win_s)
            b = min(len(hero_act), center + win_s + 1)
            if hero_act[a:b].any() or obj_act[a:b].any():
                continue
            out.append((round(ct, 2), str(c["kind"])))
    return out


def check(film):
    """Everything the page and the review report, for one film folder."""
    b = Path(film) / "build"
    tl = json.loads((b / "timeline.json").read_text())
    anim = json.loads((b / "anim.json").read_text())
    reads = json.loads((b / "reads.json").read_text()) if (b / "reads.json").exists() else None
    dur, bar = tl["DURATION"], tl["BAR"]
    starts, cuts = motion(anim)
    # everything new, in order: (t, what) with what = a cue's kind, "cut" or "start"
    news = sorted([(c["t"], c["kind"]) for c in tl["cues"]] + [(t, "cut") for t in cuts] + [(t, "start") for t, _ in starts])

    # quiet stretches: more than two bars between one new thing and the next (the film's start and end count)
    dead = []
    ts = [0.0] + [t for t, _ in news] + [dur]
    for a, z in zip(ts, ts[1:]):
        if z - a <= 2 * bar + 1e-6:
            continue
        held = [r for r in reads or [] if r["at"][0] <= a + 1e-6 and r["at"][1] >= z - 1e-6 and z - a <= need(r["text"]) + bar]
        if not held:
            dead.append((round(a, 2), round(z, 2)))

    # the toy alone: a bar or more where the only news is its hops (two or more)
    alone, i = [], 0
    while i < len(news):
        if news[i][1] not in HOP:
            i += 1
            continue
        j = i
        while j < len(news) and news[j][1] in HOP:
            j += 1
        a, z = news[i][0], news[j][0] if j < len(news) else dur
        hops = sum(1 for _, k in news[i:j] if k == "boing")
        if z - a >= bar - 1e-6 and hops >= 2:
            alone.append((round(a, 2), round(z, 2), hops))
        i = j

    hits = [c["t"] for c in tl["cues"] if c["kind"] in HITS or c.get("big")]
    # a beat's own hits (its module's music.hits, from its start): the score puts a big kick on each
    hits = sorted(hits + [s["f0"] + h for s in tl.get("SEGMENTS") or [] for h in (s.get("music") or {}).get("hits", []) if h > 0])
    mid = [t for t in hits if 0.3 * dur <= t <= 0.45 * dur]
    lines = None
    if reads is not None:
        lines = []
        for r in reads:
            t0, t1 = r["at"]
            n = need(r["text"])
            lines.append({"text": r["text"], "at": [t0, t1], "shown": round(t1 - t0, 2), "need": round(n, 2),
                          "ok": t1 - t0 >= n - 0.05, "toEnd": t1 >= dur - 0.05})
    # lettering a beat shows that its reads do not cover: the reading time is checked only on what a beat says it shows
    unread = unread_lettering(anim, tl.get("SEGMENTS"), reads)
    # the toy as a speck, or out of the frame while it is meant to be in it; not in a segment where the work is the
    # hero and the toy stands small on purpose (film.json story.segments[i].wide: a wall of their 66 pictures)
    small, shrunk, cta_shrunk, off = [], [], [], []
    seen = toy_on_screen(film, anim)
    if seen is not None:
        share, on, shown = seen
        rate = anim["fps"] * anim["sub"]
        f_segs = ((json.loads((Path(film) / "film.json").read_text()).get("story") or {}).get("segments")) or []
        wide = np.zeros(len(share), bool)
        for idx, s in enumerate(tl.get("SEGMENTS") or []):
            is_wide = bool(s.get("wide") or (idx < len(f_segs) and isinstance(f_segs[idx], dict) and f_segs[idx].get("wide")))
            if is_wide:
                wide[int(s["f0"] * rate):int(s["f1"] * rate)] = True
            elif s.get("kind") == "beat":
                lo, hi = int(s["f0"] * rate), min(len(share), int(s["f1"] * rate))
                on_seg = on[lo:hi]
                if on_seg.sum() >= int(LONG * rate):
                    med = float(np.median(share[lo:hi][on_seg]))
                    if SMALL <= med < SHRUNK:
                        shrunk.append((round(float(s["f0"]), 2), round(float(s["f1"]), 2), round(med, 3)))
        if any(o.get("name") == "cta_floor" for o in anim.get("objects") or []) and dur >= 4.0:
            clo = max(0, int((dur - 2.4) * rate))
            chi = min(len(share), int((dur - 0.15) * rate))
            if chi > clo and not wide[clo:chi].any():
                on_cta = on[clo:chi]
                if on_cta.sum() >= int(0.8 * rate):
                    med_cta = float(np.median(share[clo:chi][on_cta]))
                    if SMALL <= med_cta < 0.20:
                        cta_shrunk.append((round(clo / rate, 2), round(float(dur), 2), round(med_cta, 3)))
        small = [(a, z, round(float(np.median(share[int(a * rate):int(z * rate)])), 3)) for a, z in stretches(on & (share < SMALL) & ~wide, rate)]
        off = stretches(shown & ~on, rate, 2 * LONG)
    # sound-effect dead air: stretches > 2.25 bars (or 4.5 s) with zero SFX cues in timeline.json
    cue_ts = [0.0] + sorted(float(c["t"]) for c in tl["cues"] if 0.0 <= float(c["t"]) <= dur) + [float(dur)]
    max_cue_gap = max(2.25 * bar, 4.5)
    cue_gaps = [(round(a, 2), round(z, 2)) for a, z in zip(cue_ts, cue_ts[1:]) if z - a > max_cue_gap + 1e-6]
    static_holds = visual_holds(anim, tl.get("SEGMENTS"), bar, reads)
    lock_holds = post_lock_holds(anim, tl)
    reveal_holds = post_reveal_holds(anim, tl, reads)
    phantoms = phantom_cues(anim, tl, starts)

    return {"duration": dur, "bar": bar, "dead": dead, "cueGaps": cue_gaps, "staticHolds": static_holds, "postLockHolds": lock_holds,
            "postRevealHolds": reveal_holds, "phantomCues": phantoms, "alone": alone, "hook": hits[0] if hits else None,
            "mid": mid[0] if mid else None, "reads": lines, "unread": unread, "cuts": cuts, "starts": len(starts),
            "small": small, "shrunk": shrunk, "ctaShrunk": cta_shrunk, "off": off,
            "slant": slanted(anim, tl.get("SEGMENTS"))}
