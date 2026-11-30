# The end card's prop

The end card says what the creator wants people to come for. Its prop
carries that: an object made from what they promote, tied to who they are,
that arrives on the beat, carries the toy and moves while the closing line
appears. isnail promotes his 公众号 (WeChat account) and is called 蜗牛
(snail): his 公众号 mark drops in, becomes a snail's shell, the toy rides it,
and the snail crawls out the line 公众号变现 找蜗牛.

The idea comes from the user in step 2 (film.json `cta.prop.idea`, picked
with the closing line). You build it here, as code, for this creator.

## Its timing (the isnail-30 end card)

| time (s) | what happens | events |
| --- | --- | --- |
| 24.38 | the cut to the end card's stage | `cut` |
| 24.39–24.70 | the prop arrives (isnail's mark drops in spinning) | `logo` |
| 24.70–25.10 | it becomes itself (the snail grows under the mark, eyes pop) | `snail`, `eyes` |
| 24.83–25.15 | the toy falls onto it and lands (`ride` is the landing, 25.15) | `ride` |
| 25.25–25.75 | the toy's signature move, riding it | `push2` |
| 25.90–27.90 | it travels along the floor path while the line slaps down letter by letter | `glide`, `letters` |
| 28.00 | the toy points at the camera; name and handle slap up | `final`, `name` |

An event is one time (a number: `E.ride`, `E.cut`, `E.final`) or a span
(`[start, end]`: `E.logo`, `E.snail`, `E.glide`), as the template's
`story.json` `events` has it; read it the same way (`E.ride[1]` is
undefined, and the prop stops moving: export-anim stops on it and names
the object).

## Ready-made, to fill in

When no idea of the creator's own comes up, or to show one quickly, the
built-in plinth takes the creator's colours and mark: film.json
`cta.prop`: `{ "kind": "plinth", "shape": "round" | "square" | "star",
"colors": { "plinth": "#…", "plinthTop": "#…" }, "logo": true }` (their mark
from `build/logo.json`, cut by the `@shape` recipe, on its front; a star
lies flat and the toy rides it). It drops in spinning on the cut, the toy
lands on it and it glides along the line. A prop that says who they are
(the snail) is still better: write it.

## Writing it

A prop is a module in the film's workspace, set in film.json
`cta.prop.module` (e.g. `"recipes/prop.js"`), that exports
`makeProp(ctx)` returning:

- `declare(add)`: its objects, each `add({ name, geo, mat, anim: true })`.
  `geo` is any shape the toy kits have (`references/toy.md`), or a `curve`
  extruded from outline rings (a logo or a product's silhouette:
  `@shape` cuts one from a picture into `build/logo.json`); `mat` is
  `{ type: "toy", key: <colour name> }` with the colours in film.json
  `cta.prop.colors`, `{ type: "type", color, emit }` for a lit mark, or
  `{ type: "bubble", color }` for translucent refractive soap/crystal bubbles
  with a luminous rim on dark stages (note bare `{ type: "glass" }` without
  `color`/`clear` is the dark counter housing).
- `sample(put, t)`: every object's transform at film time t,
  `put(name, trs(position, quaternion, scale))`, in the end card's stage
  (`ctx.cta(x, y, z)` turns stage metres into the world). Hidden before it
  arrives: scale `ctx.lib.HIDDEN`. Note that `prism` extrudes along local `Z`
  by default, or upright along `+Y` when `axis: "y"` is set (`{ type: "prism",
  axis: "y", sides: 8, r: 0.03, depth: 0.12 }`—prefer `axis: "y"` with
  `ctx.lib.qAxis([0, 1, 0], yaw)` for upright mugs, columns, spires and pedestals
  rather than `qEuler(-Math.PI / 2, yaw, 0)`, which tilts vertical cylinders
  sideways; or wrap flat floor medallions in `ctx.lib.qFlat(yaw)`). For miniature
  screens mounted on a prop laptop or phone, pass `{ decor: true }` to
  `ctx.lib.picture(file, w, { decor: true })` (which also exposes `.declare` and
  `.put`) so showcase-card slice/block checks skip the miniature screen while
  `coplanarCards` still guards against lid Z-fighting. Pass `group: "<name>"` on
  `add({ name, group, … })` when parts of one compound prop do not share a single
  `<prefix>_` token.
  Similarly, `tube` caps both endpoints with full spheres of `radii[0]` / `radii[-1]`
  along all 3 axes (`±Z` included): when building a flattened 3D icon such as a GPS
  map pin (`*_cone` + `*_head` + `*_core`), keep the cone's top radius thinner than
  the white `*_core` disc's `Z` half-depth so the spherical cap never swallows the
  center hole (`buriedCompoundCores` warns in `check` / `clearance`).
- `topAt(t)`: where the toy's feet stand on it (world, metres). When adding a
  celebratory bounce or hop at `E.final`, apply the vertical offset inside
  `topAt(t)` rather than `baseRoot(t)` so only the toy hops while a grounded
  plinth/stage base stays planted on the floor (`floatingCtaBase` warns if a
  grounded base levitates mid-hold).
- `cues(add)`: its sounds, `add(time, kind, options)`, with the synth's
  kinds (`whooshDown`, `land`, `squelch`, `boing`, `glide`, `pop`,
  `slide`, `ding` (its pitch in `note`, `"E6"` by default), `coins`, `glint`…).
  The template already fires `"pomf"` at `E.ride` and `"glint"` at `E.glint2`
  (and deduplicates identical cues within 12 ms), so `prop.cues` only needs the
  prop's own entrance and transformation sounds.

`ctx` gives `film`, the story's events `E`, `cta`, the floor `path` ([x0,
x1] in stage metres, where the line appears), `readFilmJSON`, `glyph`
(the lettering, as a beat has it) and `lib` (`clamp01`, `lerp`, `seg`,
`smooth`, `easeIn`, `easeOut`, `easeInOut`, `backOut`, `TAU`, `v3`, `trs`,
`qId`, `qEuler`, `qAxis`, `qMul`, `qRot`, `qFlat`, `apply`, `mulT`, `HIDDEN`,
`picture`, `cutout`, and `line`, `declareLine`, `putLine`, `facing`, `shade`:
a line of lettering, outlined, standing by its lowest point,
references/beats.md). Use `lib.qFlat(yaw)` to lay `arc` floor rings flat in
the `XZ` plane while spinning horizontally. Words a prop carves (a
trophy's 「最佳风格 · 你的」) go in film.json `cta.prop.text`, so the glyph
step makes them. Worked example:
`templates/isnail-30/props/snail.js` (the built-in `cta.prop.kind:
"snail"`).

Its height: the end card's camera is framed for the snail, whose top (where
the toy's feet stand, `topAt`) is about 0.08 m above the stage. A prop much
taller than that is cut by the frame: keep its top near 0.08 m, or move the
end card's camera (film.json `story.camera2`—conversely, if `two-column` pulls
the camera so wide that the toy shrinks under 20% of frame height, tighten
`story.camera2.dist` so the closing frame stays as full as the paper frames;
`pace` warns on `ctaShrunk`), and keep miniature side towers,
globes or tabletop gadgets low on the desk and cleanly clear of the toy's
standing silhouette—never float hollow viewfinder frames or banner cards behind
the toy's head where bars slice across artwork (`check` warns if a custom prop
cuts across the toy's body, slices across a picture card, or overlaps its own pedestal).

## End-card layout (`cta.layout`)

By default (`"sweep"`), the prop glides left-to-right across the floor while
the slogan slaps down behind it. To avoid repeating the sweeping end card—or
when a wide/tall prop would clip the bottom or right edge mid-pan—set
`"layout": "two-column"` (or `"still"`) in `film.json` `"cta"`:
- **Landscape (16:9)**: steady, gently settling camera with the toy and full
  uncropped prop on the left (`x = -0.34`, or `film.json` `cta.path`), and the name, handle, and
  two-line slogan stacked unobstructed on the right (`x = 0.22`) arriving
  top-to-bottom (`name` → `handle` → `slogan`) right after landing (4+ s
  reading time). Always anchor custom `makeProp({
  path })` pedestals on `path[0]..path[1]` rather than hardcoding `x = 0` so
  the toy and prop never stand in front of the right-column labels
  (`ctaPropBlocksLabels` warns in `check` / `clearance`). Unpinned long
  bilingual `name` or `handle` strings automatically scale (`L.fit`) to stay
  within the right-column safe zone, while long two-line slogans
  automatically finish typing early enough to pass `pace.py` while keeping
  `E.final` independent for the camera point (`story.events.lettersEnd`
  overrides the typing window directly if needed).
- **Portrait (9:16)**: steady centered camera with stacked text above and
  uncropped toy + prop below.

## Check

Previews at 24.5, 24.9, 25.3, 26.5 and 29 s: the prop reads as what it
is, the toy stands on it (not floating, not sunk), the line is readable
beside it, and everything sits inside the safe box (`safezone`).
