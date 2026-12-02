"""The creator's own colours, and how the film's colours stand on the stage.

Colours come from their own pictures, never from memory. The pictures are:
- the profile picture (counted three times);
- the photos the toy was made from (twice);
- the page's banner and the covers (once each).

Left alone, a film settles on "near-black and one warm accent". These are
the colours to choose from instead: the confetti (film.json pop), a beat's
lettering ("color"), the toy's paint.

Beside them, the film's colours against the dark stage (WCAG contrast):
- the toy's, by how much of it each covers;
- every colour of lettering;
- the confetti.
Each one that will not read is marked (engine/lib/colors.py).

usage: FILM=<film folder> python3 engine/scripts/palette.py   (after run.mjs anim)
       → build/palette.json, build/palette-check.jpg
"""
import json
import os
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

# the engine: the skill running this (SKILL, set by engine/run.mjs), else the one this file sits in
sys.path.insert(0, str(Path(os.environ.get("SKILL") or Path(__file__).resolve().parents[2]) / "engine" / "lib"))
from film import FILM, FILM_JSON  # noqa: E402
import colors  # noqa: E402

F = FILM_JSON
A = FILM / "assets"
pics = []
if (A / "avatar.png").exists():
    pics.append(("profile picture", A / "avatar.png", 3))
pics += [("photo", FILM / p, 2) for p in F.get("toyFrom", []) if (FILM / p).exists()]
pics += [("banner", p, 1) for p in sorted(A.glob("banner*.*")) if p.suffix.lower() in (".jpg", ".jpeg", ".png")]
pinned = (F.get("posts") or {}).get("pinned", {}).get("cover")
if pinned and (FILM / pinned).exists():
    pics.append(("pinned cover", FILM / pinned, 1))
if (A / "retro.png").exists():
    pics.append(("second post", A / "retro.png", 1))
if not pics:
    raise SystemExit("no pictures of the creator's yet (assets/avatar.png, banner, covers): run the research step first")

rows, accents = colors.creator_colours([(label, str(p), w) for label, p, w in pics])
fc = colors.film_colours(FILM) if (FILM / "build/anim.json").exists() else None
# colours set against theirs, for the stage and a beat's set (a carpet, ropes, a plinth): a sheet of four to show
try:
    toy_main = [r["hex"] for r in colors.toy_colours(FILM) if r["share"] >= 0.1][:4]
except Exception:  # no toy yet: their own colours stand for it
    toy_main = []
against = colors.set_against(rows, toy_main)
bad = colors.problems(fc) if fc else []
mono_mismatch = (fc or {}).get("monochromeMismatch") or colors.monochrome_avatar_mismatch(FILM)
prop_mismatch = (fc or {}).get("proportionMismatch") or colors.toy_proportion_mismatch(FILM)
STAGE = colors.stage_for(FILM)[1]["sky"]  # the film's own stage: dark, or mid slate for a dark toy
out = {"stage": STAGE, "pictures": [str(p.relative_to(FILM)) for _, p, _ in pics],
       "creator": [{**r, "contrast": round(colors.contrast(r["hex"], STAGE), 2)} for r in rows],
       "accents": [r["hex"] for r in accents], "against": against, "film": fc,
       "monochromeMismatch": mono_mismatch,
       "proportionMismatch": prop_mismatch,
       "problems": [{"kind": k, **r} for k, r in bad]}
(FILM / "build").mkdir(exist_ok=True)
(FILM / "build/palette.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))

# ── the sheet ───────────────────────────────────────────────────────────────
W, PAD = 1400, 24
try:
    font, small = ImageFont.load_default(size=22), ImageFont.load_default(size=17)
except TypeError:  # an older Pillow: its one small font
    font = small = ImageFont.load_default()
fc_rows = [("the toy", [(r["hex"], f"{r['key']} {r['share'] * 100:.0f}%", r["contrast"], colors.MELT if r["share"] >= 0.1 else 0) for r in fc["toy"]]),
           ("the lettering", [(r["hex"], f"x{r['objects']}" + ("" if r["on"] == STAGE.upper() else " on paper"), r["contrast"], colors.READ) for r in fc["text"]]),
           ("the confetti", [(r["hex"], "", r["contrast"], colors.MELT) for r in fc["confetti"]])] if fc else []
H = 120 + 150 + 60 + 212 + sum(60 + 120 * ((len(items) + 7) // 8) for _, items in fc_rows) + PAD
sheet = Image.new("RGB", (W, H), STAGE)
d = ImageDraw.Draw(sheet)
# its words in ink that reads on the stage: light on a dark one, dark on a light one (a white stage)
LIGHT_STAGE = colors.contrast(STAGE, "#000000") > colors.contrast(STAGE, "#FFFFFF")
INK, INK2, INK3 = ((28, 27, 25), (70, 68, 64), (110, 107, 100)) if LIGHT_STAGE else ((236, 234, 230), (200, 198, 192), (154, 151, 143))
y = PAD
d.text((PAD, y), "Their colours, from: " + ", ".join(sorted({label for label, _, _ in pics})), fill=INK, font=font)
y += 40
x = PAD
for r in rows:  # every colour by its share
    w = round((W - 2 * PAD) * r["share"])
    d.rectangle((x, y, x + w, y + 50), fill=r["hex"])
    x += w
y += 80
d.text((PAD, y), "The accents to choose from (contrast on the stage):", fill=INK, font=font)
y += 36
for i, r in enumerate(accents[:8]):
    x = PAD + i * 170
    d.rectangle((x, y, x + 150, y + 80), fill=r["hex"])
    d.text((x, y + 86), f"{r['hex']}  {colors.contrast(r['hex'], STAGE):.1f}:1", fill=INK2, font=small)
y += 150
# set against theirs: each a ground with the toy's main colours on it
d.text((PAD, y), "Set against them (a stage, a carpet, ropes, a plinth): the toy's colours on each", fill=INK, font=font)
y += 36
for i, c in enumerate(against):
    x = PAD + i * 340
    d.rectangle((x, y, x + 320, y + 110), fill=c["hex"], outline=(60, 62, 68))
    for j, t in enumerate(toy_main or [r["hex"] for r in accents[:3]]):
        d.ellipse((x + 20 + j * 62, y + 25, x + 70 + j * 62, y + 75), fill=t)
    d.text((x, y + 116), f"{c['hex']}  {c['worst']:.1f}:1 at worst", fill=INK2, font=small)
    d.text((x, y + 138), c["why"].split(": ")[0], fill=INK3, font=small)
y += 176


def mark(c, need):
    return (226, 70, 59) if need and c < need else INK3


for title, items in fc_rows:
    d.text((PAD, y), f"{title} on the stage ({STAGE})", fill=INK, font=font)
    y += 40
    for i, (h, note, c, need) in enumerate(items):
        x, yy = PAD + (i % 8) * 170, y + (i // 8) * 120
        d.rectangle((x, yy, x + 150, yy + 60), fill=h, outline=(60, 62, 68))
        d.text((x, yy + 64), f"{h} {note}", fill=INK2, font=small)
        d.text((x, yy + 84), f"{c:.1f}:1" + ("  will not read" if need and c < need else ""), fill=mark(c, need), font=small)
    y += 20 + 120 * ((len(items) + 7) // 8)
sheet.crop((0, 0, W, y + PAD)).save(FILM / "build/palette-check.jpg", quality=90)

print(f"palette → build/palette.json, build/palette-check.jpg (from {len(pics)} pictures)")
print("  set against them (worst contrast of the toy's colours on it):", "; ".join(f"{c['hex']} {c['why']} ({c['worst']:.1f}:1)" for c in against))
print("  their accents:", " ".join(f"{r['hex']} ({colors.contrast(r['hex'], STAGE):.1f}:1)" for r in accents[:6]) or "none: their pictures are greys")
if fc is None:
    print("  ! no build/anim.json yet: the film's colours not checked (run.mjs anim)")
for k, r in bad:
    if k == "toy":
        what = f"the toy's {r['key']} {r['hex']} ({r['share'] * 100:.0f}% of it)"
    elif k == "text":
        what = f"lettering in {r['hex']} on {r['on']} ({r['objects']} objects: {', '.join(r['names'])})"
    elif k == "twin":
        print(f"  ! lettering in {r['hex']} ({r['objects']} objects: {', '.join(r['names'])}) is the toy's own colour {r['twin']}: beside it, the two melt into one; another colour")
        continue
    elif k == "glow":
        print(f"  ! lettering in {r['hex']} ({r['objects']} objects: {', '.join(r['names'])}) melts into a nearby glow of {r['glow']} in the same beat: pick a contrasting colour, mount on a matte plate, or lower the prop's emit below 0.8")
        continue
    else:
        what = f"confetti {r['hex']}"
    print(f"  ! {what}: {r['contrast']:.1f}:1 on the stage, will not read")
for r in (fc or {}).get("text", []):
    if r.get("muddyOrange"):
        print(f"  ! dark lettering {r['hex']} on mid-orange plaque/paper {r['on']} ({r['objects']} objects: {', '.join(r['names'])}) shades muddy brown in 3D — prefer deep burnt orange (#C84B0E) with warm cream ink (#FFFBF5) or warm ivory (#F2EAE0) with charcoal ink (#1A1E26)")
for r in (fc or {}).get("cards", []):
    if r.get("melts"):
        print(f"  ! picture card {r['name']} ({r['image']}): {r['contrast']:.1f}:1 on the stage with a dark edge ({r['borderContrast']:.1f}:1) — wrap in a bright window frame or lift midtones so it does not vanish")
    if r.get("glares"):
        print(f"  ! picture card {r['name']} ({r['image']}): {r['whiteShare'] * 100:.0f}% stark white at emission {r['emission']:.2f} — pass {{ antiglare: true }} to kit.picture() or stagekit.antiglare() so web text does not bloom out")
    if r.get("denseSynthetic"):
        print(f"  ! synthetic info card {r['name']} ({r['image']}): {r.get('textBands', 0)} horizontal rows on a flat card — replace Python-drawn multi-bullet dashboard cards with the creator's real screenshots/artwork crops or 3D blocks (<= 6–8 chars each)")
if mono_mismatch:
    print(f"  ! monochrome reference {mono_mismatch['avatar']} is black-and-white, but {mono_mismatch['coloredShare'] * 100:.0f}% of the 3D toy was given colour (e.g. {mono_mismatch['part']} {mono_mismatch['hex']}) — keep a black-and-white character black-and-white (banner colours belong on the stage/props), or set \"colorizeToy\": true in film.json if the user asked for colour")
if prop_mismatch:
    print(f"  ! 3D toy silhouette width/height is {prop_mismatch['toyAspect']:.2f} ({prop_mismatch['widthMm']:.0f}×{prop_mismatch['heightMm']:.0f} mm) vs {prop_mismatch['avatarAspect']:.2f} in {prop_mismatch['avatar']} — match the 2D drawing's chubby/round belly proportions instead of stretching the toy tall and narrow")
if fc and not bad and not mono_mismatch and not any(r.get("melts") or r.get("glares") for r in fc.get("cards", [])):
    print("  ✓ the toy, the lettering, the picture cards and the confetti all read on the stage")
