---
name: creator-toy-intro
description: Make a self-introduction film for a creator on X (30 s by default, as long as what it says), starring the creator as a smooth 3D vinyl toy that pops out of their profile page, rendered in Blender Cycles. Use when someone asks for a self-intro or intro video, 自我介绍视频, 自我介紹短片, 个人介绍片 or a creator intro with a 3D toy.
---

# creator-toy-intro

**Running in Codex:** first read [references/codex.md](references/codex.md)
for skill paths, tools, previews and long-running commands. The film workflow
below is shared with Claude Code; the engine does not require Claude.

A self-introduction film for a creator, made from their own material: their
profile page, the posts and numbers they are known for, their own words.
They star in it as a smooth 3D vinyl toy with the body their picture has (a
person, an animal, or an object: a lemon stays a lemon), which pops out of
their profile picture and acts out their story, then rides a prop that says
what they want people to come for while their line slaps up on torn paper.
Everything is code: the toy is built from a part list or sculpted, the page
is HTML, the score is synthesized, Blender renders.

**This skill is a floor, not a fence.** It holds what earlier films learned:
tools, worked examples, checks. Whatever a film needs that it lacks (an
animation for this creator's material, a move for this toy, a number written
another way, a prop), build it in the film's own code (a beat, a prop, a
recipe: `references/beats.md`, `props.md`), say so to the user in a line,
and note it so it can come back into the skill. Never make a film worse to
fit the skill: a template piece that does not fit the material is left out,
not forced. What stays fixed, whatever is built:
- numbers are sourced (where and when read): current counts are fresh,
  historical milestones retain their event dates and original values;
- the profile picture is the creator's own, never redrawn;
- the user picks the toy's picture, the story and the ending, and signs off
  the storyboard; nothing renders for hours before they have seen previews.

**The bar: a film a jury would shortlist.** Make every film as if it were
going to the awards where a 30 s piece made for someone competes: Annie's
Best Sponsored Production, Annecy's Commissioned Films, D&AD's animation and
film craft (the Oscar for an animated short asks the same of a story). Their
juries ask, and so does every step here:
- one idea, said in a sentence;
- a stranger feels something: at its heart is a person (who they are, why
  they do it, whom they do it for), not a number;
- the idea grows out of this creator's material: give the film to another
  creator and it breaks, as a story (who, why, for whom), not only as a fact;
- one image people remember (each direction names it: `image`);
- the craft serves the idea: its lettering, colours, motion and sound come
  from the material;
- nothing that looks like a template, or like the last film.

What that takes, as eight films taught it (`references/story-directions.md`):
- one line a viewer would say to a friend afterwards, 「就是那个……的人」: the
  film exists to plant it, and what does not serve it is left out;
- who this is in the first five seconds: the name, their own words,
  something only they would do, a thing or a companion of theirs;
- one scene, not a list: the toy wants something, something is in the way,
  it turns. Facts shown one after another, each with its own device on its
  own empty stage, are a report card, and a toy that only cheers has no story;
- their world: the stage is made of their covers, colours and things, and
  their material becomes places, things and characters, not cards to read;
- seen before it is built: each story is drawn as frames, with the film's
  own toy in its poses (`references/frames.md`), and read by someone who was
  told nothing.

The film's job stays fixed: a stranger learns who this is, what they make
and where to find them, and every fact is sourced. The awards are the bar
for the idea and the craft, never a reason to go vague, long or arty.

**No clock.** There is no time limit. Designing each animation from the
creator's material is the work, not a step to get through, and time or
effort is never a reason to take a ready-made piece. When a ready-made piece
needs forcing (boxes placed by hand round a cover with no room for them, a
count that is not the point), stop: design what the material wants and bring
it to the user, even when they picked the ready-made one.

A film is pieces, each its own animation (film.json `story.segments`): an
opening that hands over to the first point (the page floating while the
picture peels off like a sticker, which ends on the pinned post; the page
lying flat, then turning right, or left, to stand up), the story points the
user picked, each as an animation designed from its own material, and the
end card. The skill's animations (a number rising from its spot on the page,
a cover standing up as a wall the toy climbs, a count, a flip calendar, a
line rising letter by letter) are parts to build from; one plays whole only
when it is the best way to show that point. It runs as long as what it
says: about 22 s for two points, 30 s or more for three.

The sound of a film (film.json `"sound": "score"`, which `new-film` writes)
is its effects over a score written for this film: once the cut is set in
step 4, the agent composes music for it (`<film>/music/score.py`,
`references/sound.md`) from what the creator is, on the cut's own parts and
hits, and the engine masters the two at -13 LUFS. There is no menu of sounds
to choose from: the animatic plays the film's own, and the effects alone come
out as a cut of their own at the finish. Their own song instead, when the
user brings one: `"sound": "own"` (film.json `"music"`).

**This release publishes on X** (16:9 or 9:16). The phone themes for 抖音,
小红书, 视频号 and Instagram are here and work, and come out one platform per
later release.

**Status: testing with new creators.** Three films were made with the skill
by outside testers (Opus and Sonnet at high effort, unattended; Opus with
Haiku): their lessons are in this version. `run.mjs next` says where a film
stands and what comes next; `run.mjs check` says, before Blender, what will
break.

## Making a film

Effort xhigh does best; high works (Opus and Sonnet both finished films at
high). Each step ends on something the user looks at. Every line the user
sees is in their language: the replies, the short progress lines between
tool calls, task lists, questions and the pages made for them. Only paths,
commands and code stay as they are. And in plain words: say what will happen
on screen, never the skill's own names for things (an opening named after an
earlier film, "act 2", a beat's id), and never what a tool cost (a Grok
search's price or minutes). At any point, `FILM=<film> node
<skill>/engine/run.mjs next` says what the film's step still lacks and the
commands to run.

| step | what | where it stops for the user | how |
| --- | --- | --- | --- |
| 0 | the computer: check, then one yes installs what is missing | the install list, if anything is missing | `references/onboarding.md` |
| 1 | onboarding: the creator's link, a workspace; how long it all takes, said once | 16:9 or 9:16 | `references/onboarding.md` |
| 2 | research, story first: the person first (who they are, why they do it, for whom, and the personal moments that show it, written down used or not), then what the creator is known for and proud of, and the work itself (all of it, as it is today), each fact with its sources and numbers (current counts fresh, milestones dated); for each point, what is special about its material and the ideas designed from it (one at least the film's own, each with a one-line pitch and a sketch made from their material); who they are on the page (their own words, what they carry, their world, how they write); up to three complete story directions, each one scene that plants one line a viewer retells (「就是那个……的人」: ten written, three developed), with its first five seconds, what the toy wants and what is in its way, the turn that is the image to remember, the person at its heart and the moment it shows, connected facts, what the toy does and what the viewer learns, a payoff, the opening that hands over to the first point, and five to seven frames drawn with the film's own toy in its poses (`run.mjs poses`, `engine/lib/stagekit.py`), one recommended; one targeted search for important gaps, if needed; then a reading of the chosen one's frames by someone told nothing, first with every word blurred off them (what do the pictures say alone?), then as they are, and a cheap text story test with the jury's questions (advice, never a gate); `apply-research` turns the picks into the film's pieces | the toy's picture; the story page (served by `studio` like the storyboard's, notes on its cards; `materials.png` for a chat): a story direction (A/B/C) with its ideas, and the ending | `references/research.md`, `story-directions.md`, `frames.md`, `story-test.md` |
| 3 | the toy, with the body its picture has (person, animal, object), in one of three kits; its colours checked on the dark stage; in one piece (nothing floating, buried or lying on another part) | the turnaround beside the picture | `references/toy.md` |
| 4 | the film's own code (what its pieces need: cover cuts, a beat of its own, the prop), `check`, then the storyboard page: the story's paper frames and the line it plants, the story, the beat grid, real preview renders (each held beside its frame: as full, the toy as big), the animatic with the film's own score, the checks (pace, the toy's size, reading time, colours, the toy never going through anything, not the last film again, a second opinion), and the frames held beside the approved films' (`compare`) | the storyboard page: notes on the frames, the sound, sign-off | `references/storyboard.md`, `quality.md`, `beats.md`, `cover-wall.md`, `clearance.md`, `props.md`, `avatar.md`, `exits.md` |
| 5 | the sample (the riskiest stretch at the final quality, with its sound, held to the approved films), how long (a quick half-size version first, if they like), the render, the finish: the film, the effects-only cut, each platform's covers, the last look | the finished film | `references/render.md` |

The full render starts only when `check` passes and the storyboard page's
checks are clean and signed off (`run.mjs render` runs it; `-- --force` when
the user knowingly keeps something, said in a line).

## Layout

| path | what it is |
| --- | --- |
| `example/isnail/` | a whole film's own code, worked: film.json, toy.json, the cover recipes |
| `characters/` | every toy made so far (isnail, a calico cat, Tim, Steve Jobs, Chris), in step 3's formats, to start a new one from |
| `references/` | how to run each step with the user: `onboarding.md` (steps 0 and 1), `research.md`, `story-directions.md`, `frames.md` and `story-test.md` (step 2: sources, gap search, a story told as one scene, its frames on paper, the blind reading and the story review), `toy.md` (step 3), `cover-wall.md`, `clearance.md`, `avatar.md`, `exits.md`, `props.md`, `beats.md`, `sound.md` (the film's own score) and `storyboard.md` (step 4), `review.md` (the independent review, steps 4 and 5), `quality.md` (the standard: the approved films' frames in `references/look/`, compare and the sample, steps 4 and 5), `render.md` (step 5) |
| `beats/` | the skill's beats, to play between pieces of the story (`references/beats.md`): `catalog.json` (every animation, what it fits, a preview strip in `previews/`, its film.json entry: the story page's menu), `page-stand.js` (an opening: the page lies flat like a screen, stands up turning right or left, the toy puffs out of the picture), `count.js` (a number counts up as the platform writes it), `calendar.js` (a span of days as a flip calendar), `phrase.js` (a line of big type rises a letter at a time) |
| `engine/run.mjs` | runs pipeline steps for one film workspace |
| `engine/lib/` | shared modules: film workspace, the film's segments and beats' clocks (`segments.js`), the beats' kit (`beatkit.js`), the toy's poses for a story's frames and its moves (`poses.json`), a stage to compose frames on (`stagekit.py`), toy rig, camera, sticker peel, counter, torn-paper labels, particles, easing, quaternions; `cutlib.py` (cover pieces), `fonts.py` (the faces on this computer, and the ones the film chose, by name), `reading.py` (a frame read as a viewer meets it: the finish's bloom, phone size, the computer's own text recognition; where each line of lettering stands, and the picture without it), `synth.py` (instruments and effects); `compose.py` (what the film's own score is written to, and a worked score); `pictures.js` (their pictures as cards, for the beats); `sketchkit.py` (the pieces of an idea's sketch on the story page: a card of their picture, the toy's disc, a caption, an arrow; `engine/scripts/sketch.py` lays many pictures out with them); `catalog.js` (the skill's animations and the opts each takes); `platforms.json` (where films are published: covers, each app's controls, the safe box) read through `publish.py`; `tools.js` (where Blender, Python and Chrome are); `link.js` (reads a creator's link); `numbers.js` (reads 304万, 1.1萬, 46K); `toyblend.py` (the pet and sculpt kits' shapes and paint in Blender); `look.py` (the light, shared by the film and the toy's look-dev); `device.py` (which GPU Cycles renders on: OptiX, CUDA, HIP, oneAPI or Metal, whichever the computer has; doctor reports it); `music.py` (their own song on the film's beat); `real.py` and `instruments.json` (the real instruments: lemo-opuscar's sampler, vendored in `engine/vendor/lemo/` under MIT, and the sample libraries it plays); `clearance.js` (where the toy goes into something solid, and its size at rest); `pacing.py`, `colors.py` and `ledger.py` (the page's checks: the pace and the toy's size on screen, the colours, the ledger of delivered films: the skill's own in `ledger-base.json`, this machine's in `~/.chrishkai-video/ledger.json`); `sdf.py` (the sculpt kit's signed distance fields) |
| `engine/scripts/` | next (where a film stands), check (what will break, before Blender), clearance (where the toy goes through something, frame by frame, before Blender), doctor (step 0), new-film (step 1), materials (the story page), shot (a sharp screenshot of a public page), grok-search (X search, with Grok Build), story-test (the readings by someone told nothing and the story review; with silent: a story's frames with their words blurred off) and apply-research (step 2), instruments (the real instruments' samples), import-sculpt and toysheet (step 3: with the toy's colours on the stage), storyboard (with storyboard-notes.js), animatic, diff-anim, studio and comments, pace, palette, ledger, review and compare (step 4; `engine/lib/pacing.py`, `engine/lib/colors.py`), regions (a cover's blocks and lines of lettering, numbered), finish (holds the true peak under -1 dBTP), covers and qa (step 5), build-ui, export-anim, typesheet (the faces to choose from: the film's lines in each, at phone size, read back), glyphs, avatar, sticker2d, shape, lookdev (and whether the toy is in one piece: `engine/lib/toyparts.py`), scene (Blender), safezone, sheet |
| `templates/isnail-30/` | the story: `story.json` (its tuned beat times, wall width, lens, shakes), `storyboard.json` (its parts, preview moments, hits and sign-off points for the page), `props/` (built-in end-card props: `snail.js`, isnail's; `plinth.js`, a ready-made plinth or star in the creator's colours), `timeline.js` (events, places, camera keys, sound cues), `anim.js` (choreography), `world.js` (objects), `ui.js` (pages to screenshot), `score.py` (arrangement and mix); it reaches the engine as `#engine/<file>` (the skill's `package.json`), so a copy in a film works too |
| `themes/<theme>/` | a platform's profile page: `layout.js` (sizes and anchors: the theme contract), `page.js` (the page as HTML from film.json); `x-desktop` (16:9), `x-mobile`, `douyin-mobile`, `xhs-mobile`, `channels-mobile`, `ig-mobile` (9:16); `_shared/icons.js` |

## Requirements

Blender 5.2 LTS or later (Apple silicon on a Mac; on Windows and Linux an
NVIDIA, AMD or Intel graphics card, else the final render takes many hours),
Node 22+, Python 3.9+
with numpy, scipy, pillow, fonttools, contourpy and scikit-image (the sculpt
kit), ffmpeg, and Chrome
(headless); `engine/scripts/doctor.mjs` checks them all and installs what is
missing (step 0). No face is the skill's own: each film chooses its faces
from those on the computer (film.json `type`, with why; `references/beats.md`,
"Choosing the faces"), and step 0 adds the free Source Han Sans when the
computer has no face with Chinese. Never copy font files into the skill.

## A film workspace

A folder outside the skill, never committed:

```
<film>/
  film.json        content, story numbers, palette (below)
  toy.json         the toy: kit, parts, joints, colours, finishes (references/toy.md)
  recipes/         the film's own scripts (cover cuts)
  assets/          the creator's pictures; the pipeline adds textures here
  build/           everything generated (anim.json, glyphs, frames)
  research/        step 2: facts.json, screenshots, the story page
  out/             the finished film; out/covers/ the platforms' covers
  template/        only if the film has its own copy of the story (below)
  engine/scene.py  only if the film has its own copy of the Blender scene (below)
```

`engine/scripts/new-film.mjs` opens one (step 1).

What this film needs that the skill lacks goes in the film first, in the
smallest piece that does it: a beat of its own (`beats/<name>.js`), a prop
(`cta.prop.module`), a recipe. They follow every fix the skill gets. Only
when a piece of the story itself must change (its own look, a move inside
act 2), change a copy in the film, never the skill:

```bash
FILM=<film> node <skill>/engine/run.mjs own -- template scene.py
```

copies `templates/<template>/` to `<film>/template/` (film.json `template`
becomes `"./template"`, `templateFrom` keeps the original's name) and
`engine/scripts/scene.py` to `<film>/engine/scene.py`; every step then runs
the film's copies (`render`, `estimate` and `animatic` say so). The copies
find the engine of the skill that runs them: the template as
`#engine/<file>`, Python through the `SKILL` variable `run.mjs` sets. Take
only what you change: a copy no longer follows the skill's fixes.

film.json holds: `template` (a template's name, or `./template` for the
film's own copy), `theme`, `language`, `format` (fps, bpm,
duration, size), `output`, `publish` (where the film goes: ids in
`engine/lib/platforms.json`; default the stage theme's platform), `toy`, `recipes` (in order; `@avatar`,
`@sticker2d` and `@shape` are engine tools), `branding` (the creator's own
copies of platform marks, if any: copied once from a creator's page, then
`run.mjs ui` keeps them on this computer, `~/.chrishkai-video/branding/`, and
fills them in for the next film), `profile` (name, handle, bio, counts,
pictures), `avatarRing` (the ring round the profile picture:
`references/avatar.md`), `posts` (the two posts the page shows: date, title,
counts, cover; `kind` article, video or image; `pinned: false` when the first
is not pinned), `counter` (value, unit, label, and `display`: the count as the
platform writes it, 304万, 6.5万, 7,253, 46K; it counts up just so), `cta` (slogan labels, name and handle
labels, the prop: `module`, or `kind` snail or plinth; positions optional:
the template lays the end card out per orientation and fits a long slogan
to its space), `sticker2d`, `pop` (confetti and leaf colours; party colours
without it), `story` (the cover walls' pieces, only when the film plays
act 3; events, places, camera keys
and shakes only where they differ from the template's own `story.json`:
`events` merge one by one, a list such as `camera` or `shakes` replaces the
template's whole; `segments`, pieces of the story and beats one after
another: `references/beats.md`), `story.direction` (the chosen hook, connected facts and payoff; implement these
in step 4), `source` (the creator's link, platform,
handle), `toyFrom` (the pictures the user confirmed the toy is made from),
`type` (the faces the film's lettering is cut in, and why: chosen for this
film, never a default; `references/beats.md`, "Choosing the faces")
and `step` (the step a film being made is at).

`format.size` is `[1920, 1080]` for 16:9 or `[1080, 1920]` for 9:16, and the
theme matches it: `x-desktop` is 16:9, the `-mobile` themes 9:16. The camera
and the end card follow the orientation; `story` and `cta` only pin values
that should differ from them.

What each theme shows (a field left out is simply not shown; every theme
shows `profile.name` and `profile.bio`, a list of lines):

| theme | the page | from `profile` | a grid tile's number |
| --- | --- | --- | --- |
| `x-desktop` | X on the web, dark | `nameEmoji`, `handle`, `banner`, `postsCount`, `meta` (`location` or `topic`, `link`, `joined`), `following`, `followers`; a bio of any length (more than three lines is set smaller) | no grid: both posts show `counts` (replies, reposts, likes, views) |
| `x-mobile` | the X app | `nameEmoji`, `handle`, `banner`, `meta` (`location` or `topic`, `link`), `following`, `followers` | no grid: as above |
| `douyin-mobile` | 抖音 | `handle`, `banner`, `likes`, `following`, `followers`, `ip`, `tags`, `posts`, `collections` | likes |
| `xhs-mobile` | 小红书 | `handle`, `banner`, `ip`, `following`, `followers`, `likes`, `tags`, `collections` | likes |
| `channels-mobile` | 视频号 | `title` (with a verified mark), `ip`, `posts`, `collections` | likes |
| `ig-mobile` | Instagram, Reels tab | `handle`, `posts`, `followers`, `following`, `category`, `meta.link`, `highlights` | plays |

`ip` is the region the app shows (广东), `likes` the profile's total, `posts`
the number of works, `tags` and `collections` short lists of words,
`highlights` `[{ image, label }]` (default: the first three grid covers,
labelled with `collections`). The pinned and second posts give `date`,
`title`, `counts` and `cover`, plus `count`, the number their tile shows on a
mobile theme (default from `counts`: likes, plays on Instagram). `grid` is the
creator's other posts that fill the grid after those two, `[{ cover, count }]`,
repeated when there are fewer than seven. All numbers are text, written the
way the app writes them (`5.5万`, `1,380`), and taken as the creator gives them.

## Pipeline

```bash
FILM=<film> node engine/run.mjs fonts     # the faces here with every character the film shows
FILM=<film> node engine/run.mjs typesheet -- --faces "PingFang TC:Semibold,Songti TC:Bold"  # → film.json type
FILM=<film> node engine/run.mjs data      # recipes glyphs hero ui anim sound
FILM=<film> node engine/run.mjs lookdev   # the toy's turnaround → build/lookdev/
FILM=<film> node engine/run.mjs render -- --samples 48 --scale 100 --resume   # the whole film: duration × fps from film.json
FILM=<film> node engine/run.mjs finish    # → out/ (+ the effects-only cut), covers → out/covers/, the last look → build/qa.txt
```

Covers are cut from the held last frame at the film's own pixels, one set
per platform in `publish` (`covers` alone re-cuts them). Look at
`build/covers-check.jpg`: every cut drawn on the frame, the covers beside it;
a cut that loses part of the end card is reported.

Previews: `FILM=<film> node engine/run.mjs previs` (renders all storyboard and
compare preview frames locally at half size; `-- --frames 13,49,121` for a subset).
Then `safezone`: the platforms' own controls (top bar, captions, the
buttons column) laid over the previews in `build/safezone-check.jpg`, with
the safe box clear of all of them; include a frame of the end card's hold to
have it checked by itself.
An animatic: `--engine eevee --samples 4 --scale 33 --out build/eev`.
Notes on the real frames: `studio` serves the storyboard page, where the
user clicks a spot on a preview frame or the paused animatic and writes
what to change (into `build/comments.jsonl`); `comments` lists them, each
with its frame marked (`references/storyboard.md`).
Before the user sees the page: `check` (what will break), then `pace`
reads the film's numbers, with nothing rendered. It reports:
- quiet stretches of more than two bars;
- the toy hopping with nothing else new;
- the toy a speck (under 8% of the frame's height) or out of the frame;
- no hit in the first 3 s;
- a line gone before it can be read.
The page shows the same, and the full render waits until they are fixed or
the user keeps them knowingly.

Then `review` writes the brief for an independent reviewer, who scores the
film and names the three biggest problems with their times
(`references/review.md`).

## Rules the films taught

- The film is the creator's story, not a template filled in: material is
  picked for what it says about them, and each piece is designed from it
  first (what is special about this material, and the animation that shows
  it). The skill's animations are parts; one that does not fit is left out,
  never forced (a lemon's illustrations are not a cover wall; a cloud is not
  a number; a hundred recipes are not one cover).
- The opening is chosen by the story, never asked: it hands over to the first
  point. The page floating ends with the toy on the pinned post, so it opens a
  film whose first point rises from that post; the page standing up ends with
  the toy out in front of it, ready for any beat.
- Each major toy action states what it does and what the viewer learns; remove
  empty motion. A cheap text story test of the chosen direction (takeaway, why
  keep watching, what makes it this creator) comes before the storyboard
  (`references/story-test.md`): advice, never a gate, and no extra question
  for the user.
- One line a viewer retells, one scene that plants it. The toy wants
  something, something is in the way, it turns; one or two stretches, in one
  place that is theirs. One number counts up at most. A direction that
  cannot be said as 「就是那个……的人」 is not ready.
- Who this is comes before what they did: the name, their own words and
  something only they would do, in the first five seconds.
- A story is seen before it is built: five to seven frames, each composed as
  the film will frame it, with the film's own toy in its pose
  (`references/frames.md`). A label with an arrow is not a frame, and the
  image to remember is built first and never shrunk.
- A film is understood by people who were told nothing: the frames, then the
  animatic, go first to a reader who has not seen the story
  (`references/story-test.md`, `review.md`). The frames are read without
  their words before they are read with them: the pictures tell the story,
  the words add names and numbers, never the plot.
- The toy does more than cheer: it is startled, ducks, slumps, pushes, kicks,
  looks up (`engine/lib/poses.json`), with a mark over its head where its
  still face needs one.
- The toy has the body its original has: a lemon gets no arms or legs.
- What the skill lacks, the film builds; the skill never makes a film worse
  than the model would make it without it.
- Current counts are today's, read from the page or an API with where and when;
  never a round figure from an old post (3,000 when the repo has 8,904).
- One toy on screen, ever: the toy and the flat sticker swap, never both.
- The film is as long as what it says: one beat per point, each as long as
  its animation needs, on whole bars; 30 s is a default, never a cap.
- The profile picture is the creator's own, never redrawn: the page has to
  match their real page.
- No fade to black: the last frame holds and is the cover.
- Colours come from the creator's own pictures, never from memory (`palette`),
  and everything reads on the dark stage: lettering 3:1 or more, and no
  big part of the toy under 1.6:1 (a creator's dark hair melted into the
  dark stage until a rim light lifted it).
- The lettering is chosen for this film, never a default: its faces (from the
  creator's own covers, site and logo, the script, how dense its characters
  are, how big they stand, the film's feel), its colours and edge against
  each beat's own stage and what glows there. It reads at phone size: the
  story page reads every preview frame with a line on it, with the finish's
  bloom, through the computer's own text recognition, and a line it misreads
  blocks the render (a heavy face on 懂 and 結, deep and seen from above, in
  the colour of the print behind it, read 「再看𢤦彼此」).
- Not the last film again: each film differs from every one delivered before in at least four of six
  (opening, structure, signature move, colours, sound, ending: `ledger`), and its story is not one of
  theirs told again: the ledger keeps each film in words, and the story test and the review read them.
- The light goes to the toy, not the world. The rim falls on the toy alone and
  follows the camera; the stage stays dark (`references/render.md`, "The light").
- A number rises from the spot on the page where it is shown.
- Storyboards are real renders from this pipeline, never flat sketches.
- After a change, re-render only the frames it touches; keep the old frames
  until the new cut is checked.
- Look before spending GPU time: check the UI texture, cover-piece check
  images, a contact sheet of previews and the safe-zone sheet before the
  full render. Counters, labels and the end card's text stay inside the safe box.
- The toy is the star: on screen it stands at least 8% of the frame's height
  (`pace`), never a speck beside a wall.
- Small lettering stays printed: pushed out of a wall it smears.
- Plain words and concrete props on "stuck" beats: never squeeze a pain point
  into bare insider nouns whose missing verbs create a false literal reading
  (`证件照  拦截翻车` read to strangers as "ID card got intercepted"; `生图死板 ·
  审核报错` paired with a white-bordered blue ID mugshot + red `✗` and a
  windowed error dialog reads in half a second), and never float 2D anime
  sweat ovals in mid-air beside a 3D vinyl toy.
- **Research wide, cut ruthlessly (one human story, never a resume dump)**: even
  when asked to "grab all viral posts and articles", search broadly in step 2
  but **pick only 2–3 core moments that form ONE human story thread** (e.g. one
  self-deprecating truth → one real chat/pitfall moment → one signature visual
  work). Stuffing 5–9 posts and 5+ metrics into 30 seconds turns a film into a
  course-seller's spreadsheet (`resolveDirection` warns on post/metric dumps).
- **Real creator visuals and 3D blocks, never synthetic "PPT / SaaS dashboard" cards**:
  never write a recipe that draws multi-row dark UI info cards packed with 5–10
  lines of bullets, icons and sub-boxes (`colors.py` and `check` flag
  `denseSynthetic` cards). Express ideas with physical 3D blocks (`<= 6–8` chars
  each), and prove facts with the creator's **actual screenshots** or **cropped
  layers of their real artwork** filling the frame (`crowdedBeatFrames` warns
  when 3+ cards, a bottom plaque and a 3D headline fight on one screen).
- **Keep the stage clean and the toy's true silhouette**: never lay a giant
  full-width wooden desk or platform slab (`>= 520 mm`) across custom beats—it
  eats the bottom quarter of the frame and forces the camera far back, shrinking
  the toy and artwork to half size (`oversizedStageSlabs`). And match the 2D
  avatar's width-to-height proportions when sculpting (`toy_proportion_mismatch`
  catches chubby ~1:1 animals/mascots stretched into tall narrow bowling pins).
- **Comfortable plaque typography and clean 3D staging**: for dense CJK plaques
  (`零`, `壁`, `篇`, `礎`), prefer `Medium` over `Semibold`/`Bold` whenever
  `typesheet` flags `> 37%` ink density, use `kit.bannerLine` / `kit.readoutBadge`
  (zero-shadow, zero-bevel `bevel = 0`, smooth grain-free `paper`, and automatic
  CJK↔ASCII `mixedGap` kerning), and pair deep burnt orange `#C84B0E` with warm
  cream `#FFFBF5` (or warm ivory `#F4ECE1` with charcoal `#1A1E26`) rather than
  near-black ink on mid-orange `#F5882E` (`muddyOrange`). Keep hand-held props
  clear of 3D headlines (`propBlocksText`) and continuously visible across glides
  (`blinkingBeatProps`), and step stage trim slabs `>= 2 mm` below main surfaces
  so top `+Y` faces never Z-fight (`coplanarTableTops`).
