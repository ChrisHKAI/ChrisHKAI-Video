// A line of 3D lettering for a beat or a prop (references/beats.md, "Lettering"): its letters laid out from the
// glyphs in the face the film chose (film.json "type"), each with an edge when it needs one, standing by its lowest
// point, never sunk into the floor by a descender.
//
//   const ln = kit.line(glyph, "66 种风格", 0.06);
//   declare: kit.declareLine(add, "count", ln, { color: "#F7F4EC", outline: "#141216" });
//   sample:  kit.putLine(put, "count", ln, (it) => at(it.x, ln.stand, 0), kit.facing(camera(g).pos, at(0, 0, 0)), (it) => 1, { outline: true });
//
// What keeps any face readable, whatever the film chose (the look is the film's own: colour, edge, finish):
// - its depth follows its size (0.08 em), never a fixed few millimetres that makes a small line a deep block;
// - its sides take a deeper shade of its face, so the top of each stroke, seen from above, does not thicken it;
// - its edge is a flat plate grown round each letter (geo.grow: the letter widened evenly, round at the corners),
//   one even band round the line where the letters' plates meet, never a domed copy that shows a dark crown;
// - it faces the camera while it is read (kit.facing), so the camera never looks down on the tops of its letters;
// - it does not glow: the finish's bloom fills a glowing letter's counters.
// The edge is not lettering of its own: its material says "outline", and the colour check reads the face by it.
// Every letter says it is one ("letter": the character), so the checks never take a print or a logo for words.
import { apply, trs, qMul, qEuler } from "./quat.js";

const blank = (c) => /\s/.test(c ?? "");
const midDot = (c) => c === "·" || c === "・" || c === "•";
const cjk = (c) => Boolean(c) && c.codePointAt(0) >= 0x2e80;
const cjkWord = (c) => cjk(c) && !midDot(c);
const asciiToken = (c) => Boolean(c) && !blank(c) && !midDot(c) && c.codePointAt(0) < 0x2e80;
const cjkUnit = (c) => Boolean(c) && /^[万亿萬億年岁歲篇条條个個次倍天秒分時时周月季代后後版期集級级位名款家站步層层]$/.test(c);
const lowest = (geo) => Math.min(0, ...geo.rings.flatMap((r) => r.map((p) => p[1])));
const highest = (geo) => Math.max(0, ...geo.rings.flatMap((r) => r.map((p) => p[1])));
export const DEPTH = 0.08; // em
export const TRACK = { cjk: 0.08, latin: 0.03 }; // em between letters: a CJK face's letters fill their whole em

// a deeper shade of a colour, the same hue: a letter's sides
export function shade(hex, k = 0.5) {
  const h = hex.replace("#", "");
  return "#" + [0, 2, 4].map((i) => Math.round(parseInt(h.slice(i, i + 2), 16) * k).toString(16).padStart(2, "0")).join("").toUpperCase();
}

// unwraps a camera sample (`camera(g)` / `{ pos }` / `{ tr: { p } }`) or bare `[x, y, z]` eye point and throws early on non-finite input
export function eyePoint(eye) {
  const p = Array.isArray(eye) ? eye : (eye?.pos ?? eye?.tr?.p);
  if (!Array.isArray(p) || p.length < 3 || !p.slice(0, 3).every(Number.isFinite)) {
    throw new Error(`camera eye position must be [x, y, z] or a camera sample { pos } (got ${JSON.stringify(eye)})`);
  }
  return p;
}

// the turn that faces a line standing at `at` to the camera at `eye` (its +z towards it: turned, then leant back).
// If the caller accidentally swapped `(atPos, cameraSample)` where `at` is a `{ pos }` / `{ tr: { p } }` camera object,
// unwrap and swap automatically so the object still faces the camera instead of turning 180° away or producing NaN.
export function facing(eye, at) {
  const atIsCamObj = at && typeof at === "object" && !Array.isArray(at) && (Array.isArray(at.pos) || Array.isArray(at.tr?.p));
  const eyeIsBareVec = Array.isArray(eye);
  const [camArg, posArg] = atIsCamObj && eyeIsBareVec ? [at, eye] : [eye, at];
  const e = eyePoint(camArg);
  const a = eyePoint(posArg);
  const d = [e[0] - a[0], e[1] - a[1], e[2] - a[2]];
  return qMul(qEuler(0, Math.atan2(d[0], d[2]), 0), qEuler(-Math.atan2(d[1], Math.hypot(d[0], d[2])), 0, 0));
}

// the characters' keys and x offsets at em (metres), centred on 0; face "display" is the creator's own (film.json
// type.display), else the film's words' face ("heavy", whatever the film chose). track: em between letters (TRACK
// by script when not given); edge: the reach of the edge it will have (em, as declareLine's), so it stands on its
// edge. ln.low is the line's lowest point (a descender's, below the baseline); a line standing on a floor sets its
// baseline at ln.stand above it
export function line(glyph, text, em, { face = "heavy", track, edge = 0, mixedGap = 0 } = {}) {
  const chars = [...String(text)];
  const key = (c) => (face === "display" && glyph.has(`display:${c}`) ? `display:${c}` : `${face === "display" ? "heavy" : face}:${c}`);
  const missing = chars.filter((c) => !blank(c) && !glyph.has(key(c)));
  if (missing.length) throw new Error(`no lettering for ${missing.join("")}: run the glyph step (run.mjs glyphs); a character only a beat or a prop shows goes in film.json "glyphs"`);
  const gap = (c) => track ?? (cjk(c) ? TRACK.cjk : TRACK.latin);
  let advs, W;
  if (mixedGap > 0) {
    // Comfort-tuned CJK + Latin/digit plaque kerning ("盤古之白"): keeps numbers + CJK units ("38.2万", "01年")
    // naturally cohesive while opening breathable cushions around embedded English/numbers ("海投500+碰壁", "大厂AI产品")
    // and symmetric air around middle dots ("·").
    const cjkGap = track ?? 0.095;
    const latGap = track ?? TRACK.latin;
    advs = chars.map((c, i) => {
      const prev = chars[i - 1], next = chars[i + 1];
      if (blank(c)) {
        if (midDot(prev) || midDot(next)) return 0.09 * em;
        if ((cjkWord(prev) && asciiToken(next)) || (asciiToken(prev) && cjkWord(next))) return mixedGap * em;
        return 0.24 * em;
      }
      let step = glyph.adv(key(c));
      if (next && !blank(next)) {
        if (midDot(c) || midDot(next)) step += 0.055;
        else if (asciiToken(c) && cjkWord(next)) step += /\d/.test(c) && cjkUnit(next) ? 0.075 : mixedGap;
        else if (cjkWord(c) && asciiToken(next)) step += mixedGap;
        else step += cjkWord(c) ? cjkGap : latGap;
      }
      return step * em;
    });
    W = advs.reduce((a, b) => a + b, 0);
  } else {
    // CJK middle dots ("·", "・") already carry generous built-in sidebearings (0.5–1.0 em); tighten adjacent spaces
    // from 0.30 em to 0.05 em so "01年 · 前大厂程序员" never splits apart across a triple-wide chasm.
    const spaceEm = (i) => (midDot(chars[i - 1]) || midDot(chars[i + 1]) ? 0.05 : 0.3);
    advs = chars.map((c, i) => (blank(c) ? spaceEm(i) : glyph.adv(key(c)) + gap(c)) * em);
    W = advs.reduce((a, b) => a + b, 0) - gap(chars[chars.length - 1] ?? "a") * em;
  }
  let x = -W / 2;
  const items = [];
  chars.forEach((c, i) => {
    if (!blank(c)) {
      const g0 = glyph.geo(key(c), em, 0, 0);
      items.push({ c, i, key: key(c), x, low: lowest(g0), high: highest(g0) });
    }
    x += advs[i];
  });
  const low = Math.min(0, ...items.map((it) => it.low));
  const high = Math.max(em * 0.72, ...items.map((it) => it.high));
  return { items, W, em, low, high, stand: -low + edge * em, edge, text: chars.join(""), geo: glyph.geo };
}

// its letters as objects, name + i (and name + "o" + i for the edge). outline: true for a dark glossy edge, or a
// colour (the logo's own grey, the creator's blue); edge: how far it reaches out round the letter, in em (the
// line's own, kit.line's edge, when it was laid out with one; else 0.05). depth in
// metres (DEPTH em when not given: give putLine the same); finish: the type material's own fields, its side
// ("side": a colour, or null for the face's own colour on its sides too; a deeper shade of the face by default)
export function declareLine(add, name, ln, { color = "#F7F4EC", emit = 0, depth, bevel, outline = false, edge, finish = {} } = {}) {
  const d = depth ?? ln.em * DEPTH, b = bevel ?? ln.em * 0.01;
  edge ??= ln.edge || 0.05;
  const rim = outline === true ? "#0B0C0F" : outline || null;
  const side = "side" in finish ? finish.side : shade(color);
  const fin = { ...finish, ...(side ? { side } : {}) };
  if (!side) delete fin.side;
  for (const it of ln.items) {
    add({ name: `${name}${it.i}`, letter: it.c, line: name, letterIndex: it.i, geo: ln.geo(it.key, ln.em, d, b), mat: { type: "type", color, emit, ...fin, ...(rim ? { edge: rim } : {}) }, anim: true });
    if (rim) add({ name: `${name}o${it.i}`, geo: { ...ln.geo(it.key, ln.em, d, 0), grow: ln.em * edge }, mat: outline === true ? { type: "glass", outline: true } : { type: "type", color: rim, emit: 0, outline: true }, anim: true });
  }
}

// places them: base(it, idx) the letter's origin in the world (its baseline's left end: add ln.stand to stand the line
// on a floor), q its turn (kit.facing(camera(g).pos, origin) in sample when the camera moves), k(it, idx) its size
// (0 hides). The edge's plate sits behind the face by half its depth, so the face stands proud of it (depth: as
// declareLine was given). Throws on NaN scale or position instead of silently hiding the line.
export function putLine(put, name, ln, base, q, k, { outline = false, depth, back } = {}) {
  const d = depth ?? ln.em * DEPTH;
  // behind, as the line faces: the offset turned with it
  const off = apply(trs([0, 0, 0], q, 1), back ?? [0, 0, -(d / 2 + 0.0004)]);
  ln.items.forEach((it, idx) => {
    const s = k(it, idx), p = base(it, idx);
    if (!Number.isFinite(s)) throw new Error(`putLine("${name}"): scale for "${it.c}" (index ${idx}) is not a finite number (${s})`);
    if (!Array.isArray(p) || p.length < 3 || !p.slice(0, 3).every(Number.isFinite)) throw new Error(`putLine("${name}"): position for "${it.c}" (index ${idx}) is not finite`);
    const size = s > 0 ? s : 1e-4;
    put(`${name}${it.i}`, trs(p, q, size));
    if (outline) put(`${name}o${it.i}`, trs([p[0] + off[0] * s, p[1] + off[1] * s, p[2] + off[2] * s], q, size));
  });
}
