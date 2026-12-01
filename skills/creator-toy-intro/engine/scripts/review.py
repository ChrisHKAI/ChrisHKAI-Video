"""The independent review's brief (references/review.md): build/review.md, all a
fresh reviewer gets. It holds the creator and the platform, the film's parts,
contact sheets of the film (a frame every half second, each with its time), the
sound cues, the lines to read and how long each needs, the pace check's results
and the rubric with the form to answer in.

The sheets come from the animatic (step 4), or with --final from the finished
film (step 5). With neither, they come from the preview frames.

usage: FILM=<film folder> python3 engine/scripts/review.py [--final] [--stage <dir>]
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

# the engine: the skill running this (SKILL, set by engine/run.mjs), else the one this file sits in
sys.path.insert(0, str(Path(os.environ.get("SKILL") or Path(__file__).resolve().parents[2]) / "engine" / "lib"))
from film import FILM, FILM_JSON, SKILL, TEMPLATE  # noqa: E402
from publish import PLATFORMS, platforms  # noqa: E402
import pacing  # noqa: E402

F = FILM_JSON
B = FILM / "build"
OUT = B / "review"
TL = json.loads((B / "timeline.json").read_text())
DUR, FPS = TL["DURATION"], TL["FPS"]
W_, H_ = F["format"]["size"]
EVERY = 0.5  # a frame every half second, 20 to a sheet (10 s)
COLS, ROWS = (4, 5) if W_ >= H_ else (5, 4)
TH = (480, round(480 * H_ / W_)) if W_ >= H_ else (round(360 * W_ / H_), 360)


def label(im, text):
    d = ImageDraw.Draw(im)
    try:
        font = ImageFont.load_default(size=max(14, im.height // 12))
    except TypeError:  # an older Pillow: its one small font
        font = ImageFont.load_default()
    x0, y0, x1, y1 = d.textbbox((6, 4), text, font=font)
    d.rectangle((x0 - 4, y0 - 3, x1 + 4, y1 + 3), fill=(0, 0, 0))
    d.text((6, 4), text, fill=(255, 220, 60), font=font)
    return im


def sheets(shots):
    """Contact sheets from [(time, picture path)]: COLS × ROWS to a sheet, each frame labelled with its time."""
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("sheet-*.jpg"):
        old.unlink()
    paths, per = [], COLS * ROWS
    for k in range(0, len(shots), per):
        part = shots[k:k + per]
        sheet = Image.new("RGB", (COLS * TH[0], ((len(part) + COLS - 1) // COLS) * TH[1]), (12, 13, 16))
        for i, (t, p) in enumerate(part):
            im = label(Image.open(p).convert("RGB").resize(TH, Image.LANCZOS), f"{t:.1f} s")
            sheet.paste(im, ((i % COLS) * TH[0], (i // COLS) * TH[1]))
        path = OUT / f"sheet-{k // per + 1:02d}.jpg"
        sheet.save(path, quality=88)
        paths.append((path, part[0][0], part[-1][0]))
    return paths


def from_video(video):
    tmp = Path(tempfile.mkdtemp())
    subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-vf", f"fps={1 / EVERY}", str(tmp / "%04d.png")], check=True)
    return tmp, [(i * EVERY, p) for i, p in enumerate(sorted(tmp.glob("*.png")))]


stage_dir = None
if "--stage" in sys.argv:
    s_idx = sys.argv.index("--stage")
    if s_idx + 1 >= len(sys.argv) or sys.argv[s_idx + 1].startswith("--"):
        raise SystemExit("usage: python3 engine/scripts/review.py [--final] [--stage <dir>]")
    stage_dir = Path(sys.argv[s_idx + 1]).resolve()

final = FILM / F.get("output", "out/film.mp4")
animatic = B / "storyboard/animatic.mp4"
video_tmp = None
if "--final" in sys.argv:
    if not final.exists():
        raise SystemExit(f"no {final.relative_to(FILM)} yet: finish the film first (or leave out --final)")
    video_tmp, shots = from_video(final)
    source = f"the finished film ({final.name})"
    blind_source = "the finished film"
    source_mtime = final.stat().st_mtime
elif animatic.exists():
    video_tmp, shots = from_video(animatic)
    source = "the animatic (EEVEE, a third of the size: the light and materials are close to the final, not the same)"
    blind_source = source
    source_mtime = animatic.stat().st_mtime
else:
    previs = sorted((B / "previs").glob("*.png"))
    if not previs:
        raise SystemExit("nothing to look at yet: render the preview frames or the animatic first (references/storyboard.md)")
    source = "the preview frames (Cycles, half size; only these moments)"
    blind_source = source
    shots = [((int(p.stem) - 1) / FPS, p) for p in previs]
    source_mtime = max(p.stat().st_mtime for p in previs)
try:
    made = sheets(shots)
finally:
    if video_tmp is not None:
        shutil.rmtree(video_tmp, ignore_errors=True)

# the film's parts: its segments, or the template's own parts on the story's events, their {names} filled as on the page
class Fill(dict):
    def __missing__(self, k):
        return "{" + k + "}"


prof, cta, counter = F.get("profile", {}), F.get("cta", {}), F.get("counter")
toy = json.loads((FILM / F["toy"]).read_text()) if F.get("toy") and (FILM / F["toy"]).exists() else {}
FILL = Fill(name=prof.get("name", ""), handle="@" + prof.get("handle", ""), slogan="".join(p["text"] for p in cta.get("slogan", [])),
            counter=f"{counter.get('display') or str(counter['value']) + counter['unit']} {counter['label']}" if counter else "",
            prop=cta.get("prop", {}).get("kind", "the end card's prop"),
            signature={"glasses": "pushes his glasses"}.get((toy.get("signature") or {}).get("move"), "a wave"),
            proof1=F.get("posts", {}).get("pinned", {}).get("title", ""), proof2=F.get("posts", {}).get("retro", {}).get("title", ""))
en = lambda d: (d.get("en", "") if isinstance(d, dict) else d or "").format_map(FILL)  # noqa: E731
parts = []
# the template's own parts, on the story's clock (a story segment plays a stretch of it: the end card, the number)
TPARTS = json.loads((TEMPLATE / "storyboard.json").read_text())["parts"] if (TEMPLATE / "storyboard.json").exists() else []
ST = TL.get("STORY") if isinstance(TL.get("STORY"), dict) else {}
ev, SDUR = ST.get("EV") or TL.get("EV", {}), ST.get("DURATION", DUR)
at = lambda v, end=DUR: v if isinstance(v, (int, float)) else (end if v == "end" else (ev[v][0] if isinstance(ev[v], list) else ev[v]))  # noqa: E731
if TL.get("SEGMENTS"):
    for s in TL["SEGMENTS"]:
        if s["kind"] == "beat":
            sb = s.get("storyboard", {}).get("part", {})
            what = en(sb.get("what", "")) or s.get("why", "")
            parts.append(f"{s['f0']:.1f}–{s['f1']:.1f} s: beat \"{Path(s['beat']).stem}\"" + (f": {what}" if what else ""))
        else:
            # the template's parts this stretch of the story plays, by name and what happens in them
            inside = [p for p in TPARTS if at(p["from"], SDUR) < s["s1"] - 0.05 and at(p["to"], SDUR) > s["s0"] + 0.05]
            said = "; ".join(f"{en(p['label'])}: {en(p['what'])}" for p in inside) or "the story"
            parts.append(f"{s['f0']:.1f}–{s['f1']:.1f} s: {said}")
else:
    for p in TPARTS:
        parts.append(f"{at(p['from']):.1f}–{at(p['to']):.1f} s: {en(p['label'])}: {en(p['what'])}")

P = pacing.check(FILM)
pace = [f"- first hit: {P['hook']} s" + ("" if P["hook"] is not None and P["hook"] <= 3 else " (not within 3 s)")]
pace += [f"- quiet: {a}–{z} s, {z - a:.1f} s with nothing new" for a, z in P["dead"]] or [f"- no quiet stretch longer than two bars ({2 * P['bar']:g} s)"]
pace += [f"- the toy alone: {a}–{z} s, {n} hops and nothing else new" for a, z, n in P["alone"]]
if P["reads"] is None:
    reads = ["(the template does not say: read what you can from the sheets)"]
else:
    reads = [f"- \"{r['text']}\" {r['at'][0]:g}–{r['at'][1]:g} s: shown {r['shown']:g} s, needs {r['need']:g} s"
             + ("" if r["ok"] else " (to the end: the last frame stays)" if r["toEnd"] else " (too short)") for r in P["reads"]]
cues = ", ".join(f"{c['t']:.2f} {c['kind']}" for c in sorted(TL["cues"], key=lambda c: c["t"]))
rubric = (SKILL / "references/review.md").read_text().split("<!-- rubric -->")[1].split("<!-- /rubric -->")[0].strip()
where = ", ".join(PLATFORMS[p]["name"] for p in platforms([])) or "X"

# the stage it plays on (engine/lib/colors.py stage_for): dark, or lighter for a dark toy, or the film's own colour
import colors  # noqa: E402
_sn, _st = colors.stage_for(FILM)
STAGE = {"dark": "a dark stage", "mid": "a mid slate stage", "grey": "a grey stage"}.get(_sn, f"a stage of {_st.get('sky', _sn)}")
if colors.halo_for(FILM):
    STAGE += " (a soft halo behind the toy)"

direction = F.get("story", {}).get("direction")
narrative = ("\n## Intended story (compare against the actual frames)\n\n```json\n"
             + json.dumps(direction, ensure_ascii=False, indent=2) + "\n```\n"
             if direction else "")

# the films made before, in words (engine/lib/ledger.py): a reviewer cannot say "a repeat of another film" blind
import ledger  # noqa: E402
try:
    _before = ledger.stories(but=F.get("id"))
except (OSError, ValueError):
    _before = None
earlier = ("\n## The films made before (in words)\n\nIs this film one of them again, told the same way for a different creator? Compare what is\n"
           "seen, not names; if it is, name the film and the piece in your three.\n\n"
           + "\n\n".join(f"### {e['name']} ({e['date']})\n\n" + "\n".join(f"- {line}" for line in ls) for e, ls in _before) + "\n"
           if _before else "\n## The films made before\n\n" + ("None kept in words yet." if _before is not None else "The ledger could not be read.") + "\n")

# a first viewing, blind (references/review.md): the sheets and six questions, nothing of what the film means
# to say. What that viewer answers (build/review-blind.txt) comes back into the review, beside the line it meant
def make_blind_text(sheet_items):
    return f"""# A first viewing, blind

You have not been told what this film is meant to say: that is the point. It is a short film that introduces
someone. Look at these sheets in order ({blind_source}, a frame every {EVERY:g} s, each labelled with its time), and at
nothing else: anything more you read about the film spoils the viewing. Answer as the viewer you are, from what
you saw: what you understood, not what you guess was meant. "Nowhere", "nothing" and "I could not tell" are
answers, and "I was lost at 14 s" is worth more than praise.

""" + "\n".join(f"- `{p_}` ({a:.1f}–{z:.1f} s)" for p_, a, z in sheet_items) + f"""

Then answer, in {F.get('language', 'zh-Hans')}:
1. In one sentence, as you would tell a friend: who is this? (「就是那个……的人」)
2. What would you come to them for?
3. Which one picture do you remember? Give its time.
4. Where did you smile, or feel something? Give the time; "nowhere" is an answer.
5. Where did your attention drift? Give the time.
6. Cover every word on screen: which stretches still say something, and which say nothing?

Save the answers as build/review-blind.txt, six lines.
"""


(B / "review-blind.md").write_text(make_blind_text(made))
blind_path = B / "review-blind.txt"
blind_said = blind_path.read_text().strip() if blind_path.exists() else None
blind_stale = bool(blind_said) and blind_path.stat().st_mtime + 1.0 < source_mtime
retold = (direction or {}).get("retold")
_paper = [f for f in (direction or {}).get("frames") or [] if isinstance(f, dict) and f.get("picture") and (B.parent / f["picture"]).is_file()]


def make_rubric_text(sheet_items, paper_paths):
    planted = ""
    if retold or blind_said:
        blind_hdr = (
            "A viewer told nothing, who saw an EARLIER cut before this render (stale — re-run build/review-blind.md for this cut), answered:"
            if blind_stale else
            "A viewer told nothing, who saw only the sheets, answered:"
        )
        planted = "\n## The line it means to plant, and what a blind viewer said\n\n" \
            + (f"It means a viewer to say: {retold}\n\n" if retold else "It names no line a viewer would retell (story.direction.retold).\n\n") \
            + (f"{blind_hdr}\n\n```\n{blind_said}\n```\n" if blind_said
               else "No blind viewing yet: give build/review-blind.md to a viewer who is told nothing (before this brief), and save the answer as build/review-blind.txt.\n")
    if _paper:
        planted += "\n## The story on paper\n\nThe story was chosen from these frames, drawn before anything was built. Open each and hold the film's sheets\n" \
            "beside it: is the film as full, the toy as big, their material as large? Name each one the film shrank.\n\n" \
            + "\n".join(f"- `{pp}`" + (f" ({f['at'][0]:g}–{f['at'][1]:g} s)" if isinstance(f.get("at"), list) and len(f["at"]) == 2 else "")
                         + (" · the image to remember" if f.get("key") else "") + (f": {f['seen']}" if f.get("seen") else "")
                         for f, pp in zip(_paper, paper_paths)) + "\n"
    return f"""# Review: {prof.get('name', F.get('id', 'the film'))}'s intro film

You review a short film on your own, with fresh eyes. Read this file and the
pictures it names, nothing else.

The film introduces a creator, {prof.get('name', '')} (@{prof.get('handle', '')}), to their audience on {where}.
Their profile picture becomes a 3D vinyl toy of them, which acts out their best
posts and numbers on {STAGE}, and ends on their name and a call to action.
It is {DUR:g} s long, {W_}×{H_} ({'portrait' if H_ > W_ else 'landscape'}), {FPS} fps, {TL['BPM']} BPM (a bar is {TL['BAR']:g} s).
The words on screen are in {F.get('language', 'zh-Hans')}.

## What to look at

{source}, a frame every {EVERY:g} s, each labelled with its time:

""" + "\n".join(f"- `{p}` ({a:.1f}–{z:.1f} s)" for p, a, z in sheet_items) + """

## The film's parts

""" + "\n".join(f"- {p}" for p in parts) + narrative + planted + earlier + f"""
## The sound cues (time in s, then what)

{cues}

## The lines the viewer reads

""" + "\n".join(reads) + """

## The pace check (from the film's numbers)

""" + "\n".join(pace) + f"""

{rubric}
"""


(B / "review.md").write_text(make_rubric_text(made, [(B.parent / f["picture"]).resolve() for f in _paper]))
if stage_dir is not None:
    if stage_dir.exists():
        for sub in ("blind", "rubric"):
            if (stage_dir / sub).exists():
                shutil.rmtree(stage_dir / sub)
    blind_sheets = stage_dir / "blind" / "sheets"
    rubric_sheets = stage_dir / "rubric" / "sheets"
    rubric_frames = stage_dir / "rubric" / "frames"
    blind_sheets.mkdir(parents=True, exist_ok=True)
    rubric_sheets.mkdir(parents=True, exist_ok=True)
    staged_blind_made, staged_rubric_made = [], []
    for p_, a, z in made:
        b_dst = blind_sheets / p_.name
        r_dst = rubric_sheets / p_.name
        shutil.copy2(p_, b_dst)
        shutil.copy2(p_, r_dst)
        staged_blind_made.append((b_dst, a, z))
        staged_rubric_made.append((r_dst, a, z))
    staged_paper_paths = []
    if _paper:
        rubric_frames.mkdir(parents=True, exist_ok=True)
        for idx, f in enumerate(_paper, 1):
            src_fp = (B.parent / f["picture"]).resolve()
            dst_fp = rubric_frames / f"{idx:02d}-{src_fp.name}"
            shutil.copy2(src_fp, dst_fp)
            staged_paper_paths.append(dst_fp)
    (stage_dir / "blind" / "review-blind.md").write_text(make_blind_text(staged_blind_made))
    (stage_dir / "rubric" / "review.md").write_text(make_rubric_text(staged_rubric_made, staged_paper_paths))
    print(f"staged → {stage_dir}/blind/review-blind.md and {stage_dir}/rubric/review.md")
print(f"review → build/review.md, {len(made)} sheet(s) in build/review/ from {source.split(' (')[0]}")
if not blind_said:
    print("first give build/review-blind.md to a viewer who is told nothing, and save the answer as build/review-blind.txt")
elif blind_stale:
    print("! build/review-blind.txt is older than the picture being reviewed: run a fresh blind viewing on build/review-blind.md first so stale notes from an earlier cut do not mislead the reviewer")
else:
    print("the blind viewing's answer is in the brief")
print("give build/review.md to a fresh reviewer (references/review.md); fix its three, render what they touch")
