"""The film's pacing, before anything renders (engine/lib/pacing.py): quiet
stretches of more than two bars, the toy hopping about with nothing else new,
the first hit, and how long each line the viewer reads stays against how long
it takes to read. The storyboard page shows the same in the user's language.

usage: FILM=<film folder> python3 engine/scripts/pace.py   (after run.mjs anim)
"""
import os
import sys
from pathlib import Path

# the engine: the skill running this (SKILL, set by engine/run.mjs), else the one this file sits in
sys.path.insert(0, str(Path(os.environ.get("SKILL") or Path(__file__).resolve().parents[2]) / "engine" / "lib"))
from film import FILM  # noqa: E402
import pacing  # noqa: E402

p = pacing.check(FILM)
dur, bar = p["duration"], p["bar"]
print(f"{dur:g} s, a bar {bar:g} s; cuts: {len(p['cuts'])}, things starting to move: {p['starts']}")
print(f"  {'✓' if p['hook'] is not None and p['hook'] <= 3 else '!'} first hit at {p['hook']} s (within 3 s)")
print(f"  {'✓' if p['mid'] is not None else '!'} a hit in the middle (30–45 %): {p['mid']} s")
if not p["dead"]:
    print(f"  ✓ something new at least every two bars ({2 * bar:g} s)")
for a, z in p["dead"]:
    print(f"  ! {a}–{z} s: {z - a:.1f} s with nothing new (two bars: {2 * bar:g} s): add a move, or cut it shorter")
for a, z in p.get("cueGaps", []):
    print(f"  ! {a}–{z} s: {z - a:.1f} s with no sound effects: add beat cues so moves land by ear too")
for a, z in p.get("staticHolds", []):
    print(f"  ! {a}–{z} s: {z - a:.1f} s visual hold with no new card, reveal or counter change (SFX alone will not carry it): stagger card arrivals, add a mid-beat turn/wipe, or trim a bar")
for a, z in p.get("postLockHolds", []):
    print(f"  ! {a}–{z} s: {z - a:.1f} s idle hold after the counter locks with no new card reveal before the cut: land the counter ~1.2–1.8 s before the cut, or trim a bar")
for a, z in p.get("postRevealHolds", []):
    print(f"  ! {a}–{z} s: {z - a:.1f} s static hold after the last card/plaque reveal with no camera push-in: stagger arrivals later, add a mid-beat push-in/turn, or trim a bar")
for t_cue, k_cue in p.get("phantomCues", []):
    print(f"  ! {t_cue:g} s: unmotivated \"{k_cue}\" cue fires during a visually static hold: pair every accent SFX with a real pop, hop or gesture (or drop the filler cue)")
for a, z, n in p["alone"]:
    print(f"  ! {a}–{z} s: only the toy hopping ({n} hops), nothing else new: does it need them?")
for a, z, k in p["small"]:
    print(f"  ! {a}–{z} s: the toy is a speck, {k * 100:.0f}% of the frame's height ({pacing.SMALL * 100:.0f}% at least): bring the camera in, or the toy forward")
for a, z, k in p.get("shrunk", []):
    print(f"  ! {a}–{z} s: the toy averages only {k * 100:.0f}% of the frame's height (paper frames aim for 30–45%): pull camera dist closer, or set \"wide\": true if the wall is the hero")
for a, z, k in p.get("ctaShrunk", []):
    print(f"  ! {a}–{z} s: end-card toy is only {k * 100:.0f}% of the frame's height (paper frames aim for 28–40%): pull film.json story.camera2.dist closer so the ending does not shrink")
for u in p.get("unread", []):
    print(f"  ! {u['at'][0]:g}–{u['at'][1]:g} s: lettering on screen ({', '.join(u['names'])}), but its beat's reads say {u['said']:g} s of it: say how long it really stays")
for a, z in p["off"]:
    print(f"  ! {a}–{z} s: the toy is out of the frame while it is in the scene: is that meant?")
if p["reads"] is None:
    print("  ! the template does not say what the viewer reads (build/reads.json): reading time not checked")
else:
    for r in p["reads"]:
        mark = "✓" if r["ok"] else ("·" if r["toEnd"] else "!")
        tail = "" if r["ok"] else (" (to the end: the last frame stays)" if r["toEnd"] else f": {r['need'] - r['shown']:.1f} s more")
        print(f"  {mark} \"{r['text']}\" {r['at'][0]:g}–{r['at'][1]:g} s: shown {r['shown']:g} s, reads in {r['need']:g} s{tail}")
