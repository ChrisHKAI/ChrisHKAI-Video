# Tests

Codex installer (offline; temporary skills folders only, no rendering tools):

```sh
python3 tests/install-codex.test.py
```

Checks link and copy installation from another working directory, paths with
spaces, complete engine/resource copies, repeat installation, preservation of
existing skills and broken links, dry-run behavior, and repo-local discovery.
These checks do not constitute a complete Codex-directed film test.

The ledger of delivered films (offline; a temporary home, never
`~/.chrishkai-video`):

```sh
python3 tests/ledger.test.py
```

Checks that what two films each made for themselves is not counted the same
by its name, that near colours count as one and greys as none, that old
entries' own names read as own, that every film kept says its story in words
(and a film kept before words takes the skill's), and that the story test
can read those words.

A story's frames (offline; needs Pillow and numpy, and finds the skill's own
Python when this one has none):

```sh
python3 tests/frames.test.py
```

Checks that the stage draws a frame with what is put on it (a standing
picture, a block, the toy's cut-out, lettering, a mark), that the creator's
picture stands in before the toy is built, that a rendered pose is taken with
its scale, that every pose has its joints, a view and what it says, and that
the poses for when things go wrong are moves in the film too, that a pose
not rendered yet is said (with the command that renders it) while the
creator's picture stands in, that a 9:16 film's frame is 9:16, and that the
storyboard page keeps its own helpers to the end (a name reused by one of
its checks once took the page down for every film unlike the ones before)
and shows the story's paper frames above the previews; that a box of
lettering is blurred past its strokes and the rest of the picture left, that
a mark alone (！ ？) is not lettering, how tesseract's table is read and what
of it is trusted, and, where this computer has text recognition, that a
frame read again after its words are taken off has none left. The poses themselves
are rendered in Blender from a film's own toy, in seconds:
`FILM=<film> node skills/creator-toy-intro/engine/run.mjs poses`.

The pipeline is checked against a reference film: a folder laid out like a
film workspace (`build/`, `assets/`) whose outputs are known to be right.

```bash
FILM=films/isnail node skills/creator-toy-intro/engine/run.mjs data
node tests/regress.mjs films/isnail <reference film folder>
```

`regress.mjs` passes byte-equal files and reports the first differing path of
a JSON file; `build/glyphs.json` may be a subset of the reference's.

Rendered frames:

```bash
FILM=films/isnail node skills/creator-toy-intro/engine/run.mjs render -- --frames 1,151,391,661 --samples 128 --scale 100 --out build/render-check --look classic
python3 tests/framediff.py films/isnail/build/render-check <reference frames folder> --sheet diff.jpg
```

Cycles on the GPU differs by at most a level or two between runs of the same
scene; more than that means the scene changed.
The reference frames were made before the PBR Neutral look, so they are
compared with `--look classic` (which reproduces them to within a level).

Step 2 (research) round trip: writes the research the film's own film.json
implies, opens a new workspace, builds the material table, applies the picks
and checks that the profile, posts, counter and end card come back the same.

```bash
node tests/research-roundtrip.mjs films/isnail <scratch folder>
```

Theme layouts: `node tests/make-theme-films.mjs films/isnail` makes a 9:16
test workspace per phone theme (films/test-<theme>) with test values.

Which GPU Cycles renders on (`engine/lib/device.py`), from fake device lists
(no Blender or GPU): OptiX before CUDA, HIP, oneAPI and Metal; the CPU with a
warning; a card the preferences remember from another computer is not used.

```bash
python3 tests/render-device.test.py
```

Story direction and evidence checks (offline, no Blender or paid search):

```bash
node --test tests/story-directions.test.mjs
```

Also covers a story told as a scene: the line a viewer retells, the first five
seconds, the scene and its frames on the story page (and what the page says
when a direction lacks them), one count at most, anti-resume-dump checks on
crowded post/metric directions and multi-fact `retold` lines, the two readings by someone
told nothing (the page without words gives the pictures and nothing under
them, neither page holds the line, what the reader said of the pictures
alone is the review's ninth question; the review asks three more answers),
a 9:16 film's frames three to a row, and each move for when things go wrong
against the joints of the pose its frame shows.

Covers direction selection through film.json, the existing point/proof formats,
nested number provenance, material pages in three languages, resume guidance,
and saved second-round research parsing without overwriting the first round.

The same suite also covers the preproduction story test: missing/revise/stale
reports cannot move a selected direction into modelling, action meanings are
required and shown, source/ending edits invalidate the review, and legacy point
picks still work. Ready reports in unit tests are integration fixtures, not proof
that a story is compelling.

`tests/fixtures/story-comparison.json` supplies two fictional cuts from the same
source packet for qualitative evaluation. Give each generated `story-test.md` to
a fresh reviewer without revealing an expected verdict. Compare its takeaway,
continuation, specificity and action-meaning answers; no watch-time improvement
is claimed without audience testing. This evaluation does not render video.

Optional browser layout checks (requires an existing Playwright installation and
Chrome/Chromium; does not install either):

```bash
CHROME=/path/to/chrome PLAYWRIGHT_MODULE=/path/to/playwright/index.mjs node tests/materials-browser.mjs
```

Exercises a three-direction page with alternative hooks at 390, 700 and 1200px
in all three languages, checking horizontal overflow, column changes, the final
choice prompt and full-page screenshot capture. The temporary fixture is removed
afterwards. This tests browser layout, not the CLI PNG-export path or CJK font
availability; inspect with installed Chinese fonts for final typography approval.

Whether a toy is in one piece (`engine/lib/toyparts.py`: floating, hidden,
lying on another part), in Blender on balls built for the purpose:

```bash
python3 tests/toy-parts.test.py
```

Whether the eyes behind a toy's lenses are lit and seen
(`engine/lib/toyblend.py`), in Blender, on the light paths the look-dev and
the film share: an eye behind a sculpted lens and behind a part-built
`glass` lens, from the front and from the side, against the same eye with no
lens:

```bash
python3 tests/lens.test.py
```

Prop-vs-prop and prop-vs-picture-card 3D clearance (`engine/lib/clearance.js`
and `engine/scripts/clearance.mjs`, offline; no Blender):

```bash
node --test tests/clearance.test.mjs
```

Checks hinged/moving door-through-card piercing, intersecting angled picture
cards, deep prop-into-prop embedding, settled end-card torn-paper label
overlaps, colliding 3D headline lines (`lineOverlaps`), camera-frustum
edge-crop warnings (including custom-beat props and 3D headlines), 2D
camera-space picture-card/cutout/badge occlusions (`cardScreenOverlaps`),
bottom plaques dipping into player scrub-bar controls (`plaqueInControlsZone`),
premature pre-cut toy exits (`preCutHeroGap`), foreground desk props blocking
plaques or picture cards (`propBlocksCard`), grounded CTA plinth bases lifting
off the floor mid-hold (`floatingCtaBase`), `prism` pedestal 3D clearance, foreground props
crossing in front of `hero_head` (`heroFaceOcclusions`), foreground `uiBox`
plaques cutting across the toy's standing body (`propCoversToyBody` across custom beats and custom end-card props), airborne
sky-drops/leaps streaking across active 3D headlines or readouts
(`heroStreaksOverText`), settled sideways/edge-on plaques and showcase cards (`edgeOnCards`), dense confetti bursts
lingering over 3D readouts (`confettiOverText`), custom-beat 3D headlines
projecting over the toy (including short 0.16 s+ grounded hops) or showcase
cards in 2D camera space (`lineBackdropClashes`), foreground `uiBox` cards and
multi-part 3D `curve`/`ellipsoid` prop groups cutting across the toy's standing
body (`propCoversToyBody`), zero-false-positive guards for
compound parts, angled side ribbons, and flat floor `route`/`lane`/`carpet`/`runway` strips,
`declareLine` / `fastReveal` line-name separation (`slo1` vs
`slo2`), `floatingSmallLetters` double-shadow detection, `readout.centerAt` / `readoutBadge` / `bannerLine` symmetric flush-mounted counter & shadow-free `<1 mm` micro-relief matte-paper headline badges (level by default on X-offset custom beat stages, optical vertical ink centering, tight middle-dot `·` kerning in `lettering.line` & `labels.makeLabel`, object/string `fmt` shorthands, and `readoutBadge.put` numeric `val` guard), `kit.hop` pose-return ergonomics & `toyFrom` pose validation, `skyPoint` / `raiseArms` chibi-safe overhead silhouettes & off-stage `aim.world` double-`at()` guards, `strideIn` / `strideOut`
floor-level beat transitions, `paperOf` saturated orange/crimson/cobalt cream-ink
contrast & explicit `ink` overrides, `grok-search` search-first retry prompt generation, `isRemoteBlenderWrapper` local-step Colab wrapper filtering and automatic remote-to-local render/sample fallback, `armLiftLimit`
wide-headed chibi arm clamping, `offStageHero` / `offStageObjects` missing-`at()`
and double-`at()` detection, `oversizedUiBoxes` raw-`trs()` picture-card
detection, `movieWraps` cyclic video wrap warnings, `qFlat` horizontal
floor-ring quaternions, `cutout()` / `picture({ cyclic: false, antiglare: true, decor: true, group })` (`.declare` / `.put` / `.standY`) helpers, the
`clearance.mjs` CLI exit codes / `build/clearance.json` output, `heroSelfClashes` primitive & sculpted `.npz` hand-in-head self-penetration checks, explicit `o.group` multi-part prop collision grouping, `decor: true` miniature prop-screen & translucent `glow` ring exemptions, `coplanarCards` same-group/cross-group coplanar or buried screen-face detection & `screenPicture` hinged/standing display helper, `buriedCompoundCores` swallowed pin-hole/pupil/LED detection (including `tube` spherical end-caps), `lingeringPainHeadlines` post-turn negative-banner mislabelling warnings (with positive `踩坑实测` / `避坑` / `省钱通路` exemptions), `flashCards` `<1.15 s` blink-and-miss showcase picture card warnings, `tinyShowcaseCards` shrunk multi-card thumbnail warnings, `cardCoversBackdropProp` sky-motif occlusion warnings, `prism` `radius`/`r` alias & upright `axis: "y"` support, `pedestalSideClashes` side-prop-vs-pedestal overlaps, `cardBezelMismatches` portrait-past-bezel & card-below-floor checks, `frameSlicesCard` foreground viewfinder-bar/glyph slice checks (with flat floor-mat and active wipe-bar exemptions), `ctaPropBlocksLabels` end-card toy/prop-over-label checks, `sparksOverHeroFace` eye-level spark-streak warnings, `framedPicture` & `wipePicture` auto-aspect 4-sided bezel and before/after wipe helpers, `sep: true` thousands-comma readout formatting, bilingual end-card `name`/`handle` safe-width auto-fitting, anti-glare light-paper plate clamping (`readoutBadge` / `bannerLine`), `plate`/`arc`/`card2d` clearance bounds & `0.10 s` fast face-flyover occlusion checks, `eyePoint` camera-eye unwrapping, text-only X pinned/featured post rendering (`themes/x-desktop` & `themes/x-mobile`), `ui.js`
`pageless()` opt-in/opt-out and `page.image`/`page.panels` auto-detection,
`places.js` / `timeline.js` `two-column` non-overlapping top-to-bottom default end-card layout & `cta.path` forwarding, `makeCamera` / `cameraFrom` / `story.camera2` duplicate-`t` `NaN` immunity & single-pose object shorthand, `readoutBadge` / `bannerLine` dark-plate `#FFFFFF` anti-glare ink clamping, zero-bevel (`bevel = 0`) smooth anti-glare `paper` (`mat.smooth: true`), optional `border`/`rimColor` 3D bezel, and `lettering.line` `mixedGap` CJK↔ASCII kerning, `backTurnedHero` sustained rear-silhouette warnings, `oversizedStageSlabs` wide tabletop plank warnings, `crowdedBeatFrames` dashboard-clutter warnings, `propBlocksText` foreground-prop-over-3D-lettering checks, `blinkingBeatProps` mid-beat prop disappearance checks, `coplanarTableTops` contrasting horizontal slab Z-fight checks, `check.mjs` end-card segment vs `story.events.cut` alignment checks, and
`tim-line/figure.js` `roundBox` mm→m conversion.

Engine reliability fixes (`pacing.slanted` hidden-letter filtering,
`pacing.unread_lettering` staggered-typing ramp handling, `pacing.check`
`shrunk` `<22%` custom-beat framing warnings, `diff-anim.py`
hidden-track, animated-`tr`, `FILM`-relative CLI path, `unitScale`-metadata & texture-asset `--images`/`--since`
filtering, `glyphs.harvest_js_glyphs` custom `.js` beat/prop character
collection, `fonts.chosen` `"Family:Style"` string shorthand, `reading.match` /
`reading.confidence` split-line & background-duplicate handling, `reading.baseline` `·` middle-dot CJK confidence ceiling, `silent.py`
geometric-ring OCR ghost filtering, `real.py` unknown-instrument & single-hit
variant suggestions, `finish.py` `.finish-meta.json` incremental frame, main MP4 & `-sfx.mp4`
caching/auto-refresh, `pictures.ensureCloudSafeMovie` `.mp4`/`.mov` → `.mkv` lossless remuxing for cloud GPU workers,
`stagekit.paper` `paper=`/`fill=` keyword aliases, `stagekit.antiglare`, `stagekit.plaque` 2×-supersampled single-bevel metric plaques (including `pad_y` height auto-sizing), `stagekit.has_glyph`/`missing_glyphs`/`draw_text`/`badge_check` `.notdef` tofu-box symbol fallback, `stagekit.save_if_changed` idempotent texture writes & `empty_avatar_socket`/`card_socket_coords` helpers, `colors.film_colours` / `colors.plaque_border_issues` / `palette.py` stark-white card glare, plated dark-ink contrast, accurate `glow`-clash reporting (skipping plated lettering), cramped side-margin & double-border plaque checks, `synth.add` / `compose.midi` / `compose.Real` mono+stereo buffer & string-pitch ergonomics, `glyphs.harvest_js_glyphs` `${...}` template-literal unit & `readoutBadge` digit/comma collection, `pacing.visual_holds` (`staticHolds`) SFX-masked showcase hold advisories, `pacing.post_lock_holds` (`postLockHolds`) post-counter dead-tail advisories & empty-track safety, `typesheet.py` direction-fallback & empty-film guard, `.texture-hashes.json` SHA-256 content-aware `diff-anim.py --since` filtering, `run.mjs` `score`/`audio` step aliases,
`timeline.js` two-column `28.0 s` downbeat point, `CAMERA2[0].t` alignment with `EV.cut` on `[24, "end"]`, wider torn-paper margins, dense `<75 ms` chime thinning, long-slogan typing cadence & active `glide`/post-`final`
breathing motion, `reading.baseline` mixed-script `I`/`l` look-alike ceiling,
`review.py` stale `review-blind.txt` warning when older than the reviewed video,
`scene.py` signed CJK contour islands (`默`), `mat.shadow: false` visibility, optional `type`/`screen` emission defaults, `prism` `radius` alias, EEVEE dark-stage floor glare damping, translucent `bubble` shader & `--resume` stale/truncated PNG invalidation, `finish.py` PNG IEND integrity check, `diff-anim.py` sculpted `.npz` mesh (`geo.file`) & `toy.json`/`build/hero.json` change detection, `colors.monochrome_avatar_mismatch` B&W reference guard & `toyblend.vertex_paint` neutral porcelain SSS on achromatic meshes, `framecheck.corrupted_hero_frames` GPU vertex-attribute blackout detector & `run.mjs` auto-heal re-render pass, `lookdev.py --poses` space+comma multi-pose parsing, `story-test.mjs --resign` `FILM` env argv parsing, `lettering.facing` swapped `(at, cameraSample)` auto-unwrap, `compare.py --in build/sample` `previs` fallback, `story-test.mjs --sync-from-film`, `stagekit.Stage.sprite` raw `PIL.Image`/path support & `save_if_changed` RGBA→JPEG flattening, `run.mjs` `.anim-snapshot.json` smart `--resume` surgical invalidation, preview local-GPU routing & broken-PNG auto-sweep for cloud & local workers, `isnail-30/anim.js` natural `STEADY_CTA` presenting/waving motion & rear-elevated final sparks, `compare.py --frames`,
`score.py` groove fallback, `run.mjs` `clearance`/`diff` & incremental
`previs` / `animatic -- --frames` steps,
`safezone.py` dynamic `EV.final` hold threshold, `check.mjs` active-`act2`
counter, missing pinned-cover, crunched-slogan, `paper`/`glow`/`ui`/`toy` material & non-glasses `signature` pre-Blender gating, `compose.Real.room` / `synth.room` `wet=` & positional-`sr` guard, `sdf.FlatCone` flat-hem frustums, `stagekit.splice_rows` seamless privacy-row splicing, `pacing.post_reveal_holds` / `phantom_cues` / `ctaShrunk` showcase diagnostics, `pngpack.recompress_png_inplace` lossless bloated-PNG recompression for cloud shards, `run.mjs sample -- --resume` frame preservation, `stagekit.plaque` `"dot"` / `"none"` dividers & `reading.baseline` `" | "` pipe ceiling, `review.py` `480×270` contact sheets, blind-brief handle scrubbing & `--stage` isolated subagent staging, `colors.synthetic_card_density` multi-row PPT/dashboard card detection, `colors.toy_proportion_mismatch` 2D-avatar vs 3D-toy aspect-ratio calibration, `colors.film_colours` `muddyOrange` dark-ink-on-mid-orange plaque warnings, `glyphs.harvest_js_glyphs` & `run.mjs` transitive local `.js` import harvesting, `run.mjs` `diff-anim` alias & `render -- --local` spot-check routing, `scene.py` smooth grain-free `paper` (`smooth: true`), `typesheet.py` heavy dense-ink weight annotations, `toyblend.py` `bevel: None` / zero-span UV safety, and Blender 2D curve bevel miter-spike
flattening):

```sh
python3 tests/engine-fixes.test.py
```
