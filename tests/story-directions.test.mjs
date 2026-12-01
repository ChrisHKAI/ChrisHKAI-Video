import test from "node:test";
import assert from "node:assert/strict";
import { mkdirSync, mkdtempSync, readFileSync, writeFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { spawn, spawnSync } from "node:child_process";
import { createServer } from "node:http";
import { resolveDirection, numberProvenanceIssues } from "../skills/creator-toy-intro/engine/lib/research.js";
import { storyTestSignature, storyTestIssues } from "../skills/creator-toy-intro/engine/lib/story-test.js";
import { researchPrompt } from "../skills/creator-toy-intro/engine/lib/research-prompt.js";

const root = fileURLToPath(new URL("../", import.meta.url));
const script = (name) => join(root, "skills/creator-toy-intro/engine/scripts", name);
const metric = (display) => ({ display, label: "views", source: "https://example.org/post", read: "2026-10-29" });
function facts() {
  return {
    platform: "x", read: "2026-10-29", profile: { name: "Test creator", handle: "test", bio: ["Tools for editors"], avatar: "assets/avatar.png", numbers: { followers: metric("150") } },
    posts: [
      { id: "p1", url: "https://example.org/p1", title: "Tool demo", pinned: true, numbers: { views: metric("1.2万") } },
      { id: "p2", url: "https://example.org/p2", title: "Tutorial", numbers: { views: metric("500") } },
    ],
    toy: { confirmed: true, images: ["assets/avatar.png"] },
    story: [
      { id: "s1", line: "Tool demo", posts: ["p1"], numbers: [metric("1.2万")], sources: [{ url: "https://example.org/p1", supports: "A real demo" }], becomes: [{ anim: "count", opts: { to: 12000, label: "views" } }] },
      { id: "s2", line: "Learn the method", posts: ["p2"], becomes: [{ anim: "phrase", opts: { text: "Learn the method" } }] },
    ],
    narrative: { audience: "Editors", goal: "Remember a useful tool", inferred: true },
    directions: [{ id: "method", title: "Learn by making", premise: "Useful tools for editors", heart: { who: "An editor who builds the checks they need", why: "Their own exports kept failing", forWhom: "Editors like them", moment: "The night a failed export made them write the first check", story: "s1" }, hook: { question: "What can I make?", visual: "Reveal the demo", text: "Make this" }, beats: [{ story: "s1", role: "Show the work", action: { does: "Reveal the work", means: "See what the creator makes" } }, { story: "s2", role: "Explain the method", connection: "The tutorial explains the demo", action: { does: "Indicate the tutorial steps", means: "See how the work was made" } }], payoff: "Know what to learn", why: "Specific work and direct sources", gaps: [], cta: { slogan: ["Build along"], prop: "a tiny tool" } }],
    recommendedDirection: "method", picks: { direction: "method", opening: "page-stand" },
  };
}
function workspace(t, f = facts()) {
  const dir = mkdtempSync(join(tmpdir(), "story-directions-"));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  const created = run(dir, "new-film.mjs", [dir, "--link", "https://x.com/test"]);
  assert.equal(created.status, 0, created.stderr);
  writeFileSync(join(dir, "research/facts.json"), JSON.stringify(f));
  if (f.picks?.direction) writeFileSync(join(dir, "research/story-test.json"), JSON.stringify(readyReport(f)));
  return dir;
}
// These are schema/integration fixtures, not an automated judgement of story quality.
function readyReport(f) {
  return { signature: storyTestSignature(f), verdict: "ready", takeaway: "A creator of editor tools", continuation: "The tutorial explains the demonstrated work", specificity: "The named demo and its own tutorial", actionMeaning: "Revealing the work and pointing at its steps directs attention to the method", material: "The demo's own interface fills the count; a jury would remember the export check turning green", heart: "An editor who built the check they needed, for editors like them", issues: [] };
}
function run(dir, name, args = [], env = {}) {
  return spawnSync(process.execPath, [script(name), ...args], { encoding: "utf8", env: { ...process.env, FILM: dir, ...env }, cwd: root });
}

test("direction resolves ordered facts and permits only matching animation overrides", () => {
  const f = facts();
  assert.deepEqual(resolveDirection(f).story, ["s1", "s2"]);
  f.picks.story = ["s1", { id: "s2", anim: "phrase" }];
  assert.deepEqual(resolveDirection(f).story, f.picks.story);
  f.picks.story.reverse();
  assert.throws(() => resolveDirection(f), /differs/);
});

test("unsupported or broken directions cannot be applied", () => {
  for (const [mutate, pattern] of [
    [f => { f.picks.direction = "missing"; }, /name one direction/],
    [f => { f.directions[0].beats[1].story = "missing"; }, /missing story/],
    [f => { f.directions[0].beats[1].connection = ""; }, /connection/],
    [f => { f.directions[0].hook.text = ""; }, /hook.text/],
    [f => { f.directions[0].beats[1].story = "s1"; }, /repeats/],
  ]) {
    const f = facts(); mutate(f); assert.throws(() => resolveDirection(f), pattern);
  }
});

test("a direction with open evidence gaps can be chosen, the gaps repeated as a warning", () => {
  const f = facts(); f.directions[0].gaps = ["Why did they change?"];
  const { direction, warnings } = resolveDirection(f);
  assert.equal(direction.id, "method");
  assert.match(warnings.join("\n"), /open evidence gaps.*Why did they change/);
});

test("all number locations are checked, including old workspaces and blank metadata", () => {
  const f = facts();
  assert.deepEqual(numberProvenanceIssues(f), []);
  delete f.profile.numbers.followers.source;
  f.posts[0].numbers.views.read = " ";
  f.story[0].numbers[0].source = "";
  f.extra = [{ display: "3", source: "screenshot.png" }];
  f.numbers = [{ value: 0 }];
  assert.deepEqual(numberProvenanceIssues(f).map(i => i.path), ["numbers.0", "profile.numbers.followers", "posts[0].numbers.views", "story[0].numbers.0", "extra.0"]);
});

test("what the user keeps out reaches film.json, and check stops on a word that carries it", (t) => {
  const f = facts();
  f.picks.avoid = ["Build"];
  const dir = workspace(t, f);
  const applied = run(dir, "apply-research.mjs", [dir]);
  assert.equal(applied.status, 0, applied.stderr);
  assert.deepEqual(JSON.parse(readFileSync(join(dir, "film.json"))).avoid, ["Build"]);
  const checked = run(dir, "check.mjs");
  assert.match(checked.stdout, /"Build" is on the user's list of things to keep out, and cta\.slogan\[0\]\.text says "Build along"/);
  assert.notEqual(checked.status, 0);
});

test("selected direction reaches film segments, ending and the preflight check", (t) => {
  const f = facts(), dir = workspace(t, f);
  const before = readFileSync(join(dir, "film.json"), "utf8");
  const dry = run(dir, "apply-research.mjs", [dir, "--dry-run"]);
  assert.equal(dry.status, 0, dry.stderr);
  assert.equal(readFileSync(join(dir, "film.json"), "utf8"), before);
  const applied = run(dir, "apply-research.mjs", [dir]);
  assert.equal(applied.status, 0, applied.stderr);
  const film = JSON.parse(readFileSync(join(dir, "film.json")));
  assert.deepEqual(film.story.direction, f.directions[0]);
  assert.equal(film.story.segments[1].beat, "count");
  assert.equal(film.story.segments[2].beat, "phrase");
  // each part says why it is there (the storyboard page shows it): the direction's action.means
  assert.equal(film.story.segments[1].why, "See what the creator makes");
  assert.equal(film.story.segments[2].why, "See how the work was made");
  assert.equal(film.cta.slogan[0].text, "Build along");
  assert.equal(film.cta.prop.idea, "a tiny tool");
  assert.equal(film.counter.display, "1.2万");
  writeFileSync(join(dir, "toy.json"), JSON.stringify({ joints: {}, parts: [] }));
  const preflight = run(dir, "check.mjs");
  assert.equal(preflight.status, 0);
  // the prop is an idea only: said, never silently the skill's snail
  assert.match(preflight.stdout, /the end card's prop is an idea only \("a tiny tool"\)/);
  f.directions[0].payoff = "Changed promise";
  delete f.posts[0].numbers.views.source;
  writeFileSync(join(dir, "research/facts.json"), JSON.stringify(f));
  const checked = run(dir, "check.mjs");
  assert.equal(checked.status, 1);
  assert.match(checked.stdout, /posts\[0\].numbers.views has no source/);
  assert.match(checked.stdout, /direction in film.json differs from research\/facts.json/);
});

test("existing point picks and legacy proof picks retain their behavior", (t) => {
  for (const picks of [
    { story: ["s2", "s1"], opening: "page-stand-left", cta: { slogan: ["Old story"] } },
    { proof1: { post: "p1", number: "views" }, proof2: { post: "p2" }, cta: { slogan: ["Old proofs"] } },
  ]) {
    const f = facts(); delete f.directions; f.picks = picks;
    const dir = workspace(t, f), result = run(dir, "apply-research.mjs", [dir]);
    assert.equal(result.status, 0, result.stderr);
    const film = JSON.parse(readFileSync(join(dir, "film.json")));
    assert.equal(film.cta.slogan[0].text, picks.cta.slogan[0]);
    assert.equal(film.counter.display, "1.2万");
    if (picks.story) assert.equal(film.story.segments[1].beat, "phrase");
  }
});

test("a direction is not applied before the toy picture is confirmed", (t) => {
  const f = facts(); f.toy.confirmed = false;
  const dir = workspace(t, f), before = readFileSync(join(dir, "film.json"), "utf8");
  const result = run(dir, "apply-research.mjs", [dir]);
  assert.equal(result.status, 1);
  assert.match(result.stderr, /picture is not confirmed/);
  assert.equal(readFileSync(join(dir, "film.json"), "utf8"), before);
});

test("material page shows complete directions and escapes source text in all languages", (t) => {
  const f = facts(); f.directions[0].title = '<script>alert("test")</script>';
  const dir = workspace(t, f);
  for (const lang of ["en", "zh-Hant", "zh-Hans"]) {
    const result = run(dir, "materials.mjs", [dir, "--html-only", "--lang", lang]);
    assert.equal(result.status, 0, result.stderr);
    const html = readFileSync(join(dir, "research/materials.html"), "utf8");
    assert.match(html, /&lt;script&gt;/);
    assert.doesNotMatch(html, /<script>alert/);
    assert.match(html, /The tutorial explains the demo/);
    assert.match(html, /Know what to learn/);
    assert.match(html, /href="https:\/\/example.org\/p1"/);
  }
});

test("next resumes a direction pick without requiring duplicate story picks", (t) => {
  const dir = workspace(t);
  const result = run(dir, "next.mjs");
  assert.equal(result.status, 0, result.stderr);
  assert.match(result.stdout, /apply-research/);
  assert.doesNotMatch(result.stdout, /ask for the story/);
});

test("search prompts distinguish discovery from a bounded evidence-gap follow-up", () => {
  assert.match(researchPrompt("test"), /including low-engagement posts/);
  assert.match(researchPrompt("test"), /Historical|historical/);
  assert.match(researchPrompt("test", ["Why was this tool made?"]), /Do not repeat the top-post ranking/);
  for (const gaps of [[], [""], Array(6).fill("question"), ["a".repeat(501)]]) assert.throws(() => researchPrompt("test", gaps), /1–5/);
  assert.throws(() => researchPrompt("not a handle"), /X handle/);
});

test("saved follow-up responses reparse offline without replacing discovery results", (t) => {
  const dir = workspace(t);
  const original = '{"top":[{"url":"https://example.org/original"}]}';
  writeFileSync(join(dir, "research/grok.json"), original);
  writeFileSync(join(dir, "research/gaps.json"), JSON.stringify(["Why this tool?"]));
  const answer = { top: [], milestones: [], ideas: [], gap_answers: [{ question: "Why this tool?", status: "not_found", sources: [] }] };
  writeFileSync(join(dir, "research/grok-followup-raw.json"), JSON.stringify({ result: JSON.stringify(answer) }));
  const result = run(dir, "grok-search.mjs", [dir, "--gaps", "--from-raw"], { GROK: "/nonexistent-grok-do-not-run" });
  assert.equal(result.status, 0, result.stderr);
  assert.equal(readFileSync(join(dir, "research/grok.json"), "utf8"), original);
  assert.deepEqual(JSON.parse(readFileSync(join(dir, "research/grok-followup.json"))).gap_answers, answer.gap_answers);
});


test("preproduction story test writes a brief, never approves itself, and never stops the film", (t) => {
  const f = facts(), dir = workspace(t, f);
  rmSync(join(dir, "research/story-test.json"));
  const brief = run(dir, "story-test.mjs", [dir]);
  assert.equal(brief.status, 0, brief.stderr);
  assert.match(readFileSync(join(dir, "research/story-test.md"), "utf8"), /Specificity: replace the creator/);
  assert.equal(run(dir, "story-test.mjs", [dir, "--check"]).status, 1);
  // advice, not a gate: the direction is applied and the missing review is said
  const next = run(dir, "next.mjs");
  assert.match(next.stdout, /story-test.mjs/);
  assert.match(next.stdout, /apply-research.mjs/);
  const applied = run(dir, "apply-research.mjs", [dir]);
  assert.equal(applied.status, 0, applied.stderr);
  assert.match(applied.stdout, /story test: no story test/);
  assert.deepEqual(JSON.parse(readFileSync(join(dir, "film.json"), "utf8")).story.direction, f.directions[0]);
});

test("review requires ready answers, resolved issues and purposeful actions", () => {
  const f = facts();
  assert.deepEqual(storyTestIssues(f, readyReport(f)), []);
  for (const mutate of [r => { r.verdict = "revise"; }, r => { r.specificity = " "; }, r => { r.issues = ["s1 is generic"]; }, r => { delete r.material; }]) {
    const r = readyReport(f); mutate(r); assert.ok(storyTestIssues(f, r).length);
  }
  delete f.directions[0].beats[0].action.means;
  assert.match(storyTestIssues(f, readyReport(f)).join("\n"), /s1 needs action/);
});

test("review goes stale after action, source, ending or order changes but not JSON key ordering", () => {
  const f = facts(), r = readyReport(f);
  const reordered = Object.fromEntries(Object.entries(f).reverse());
  assert.equal(storyTestSignature(reordered), r.signature);
  for (const mutate of [
    x => { x.directions[0].beats[0].action.does = "Spin around"; },
    x => { x.posts[0].title = "Different work"; },
    x => { x.picks.cta = { slogan: ["Changed promise"] }; },
    x => { x.directions[0].beats.reverse(); x.directions[0].beats[1].connection = "Another progression"; },
  ]) {
    const changed = structuredClone(f); mutate(changed);
    assert.match(storyTestIssues(changed, r).join("\n"), /stale/);
  }
});

test("current review passes check and action meanings appear in the choice page", (t) => {
  const dir = workspace(t);
  assert.equal(run(dir, "story-test.mjs", [dir, "--check"]).status, 0);
  assert.equal(run(dir, "materials.mjs", [dir, "--html-only", "--lang", "zh-Hant"]).status, 0);
  const html = readFileSync(join(dir, "research/materials.html"), "utf8");
  assert.match(html, /公仔做乜/);
  assert.match(html, /See how the work was made/);
});

test("material reasons and alternative hooks are escaped in all story-page languages", (t) => {
  const f = facts();
  f.story[0].selection = { reason: 'Useful demo <script>alert("x")</script>' };
  f.selectionNotes = ['Omit unrelated viral post <img src=x>'];
  f.directions[0].hookAlternatives = [{ question: 'What is <safe> here?', visual: 'Actual demo', text: 'Check "before" export', why: 'Concrete task & payoff' }];
  const dir = workspace(t, f);
  for (const lang of ['en', 'zh-Hant', 'zh-Hans']) {
    const result = run(dir, 'materials.mjs', [dir, '--html-only', '--lang', lang]);
    assert.equal(result.status, 0, result.stderr);
    const html = readFileSync(join(dir, 'research/materials.html'), 'utf8');
    assert.ok(html.includes('Useful demo &lt;script&gt;'));
    assert.ok(html.includes('Omit unrelated viral post &lt;img src=x&gt;'));
    assert.ok(html.includes('What is &lt;safe&gt; here?'));
    assert.ok(html.includes('Concrete task &amp; payoff'));
    assert.ok(!html.includes('<script>alert('));
  }
});

test("switching to an alternative hook invalidates the review and applies only the selected hook", (t) => {
  const f = facts();
  f.directions[0].hookAlternatives = [{ question: 'What does this tool check?', visual: 'The actual demo', text: 'Check before export', why: 'Lead with the task' }];
  const dir = workspace(t, f);
  const { question, visual, text } = f.directions[0].hookAlternatives[0];
  f.directions[0].hook = { question, visual, text };
  writeFileSync(join(dir, 'research/facts.json'), JSON.stringify(f));
  // the old review no longer fits the new hook: said, not stopped
  const stale = run(dir, 'apply-research.mjs', [dir]);
  assert.equal(stale.status, 0, stale.stderr);
  assert.match(stale.stdout, /stale/);
  writeFileSync(join(dir, 'research/story-test.json'), JSON.stringify(readyReport(f)));
  const fresh = run(dir, 'apply-research.mjs', [dir]);
  assert.equal(fresh.status, 0);
  assert.doesNotMatch(fresh.stdout, /story test:/);
  const film = JSON.parse(readFileSync(join(dir, 'film.json'), 'utf8'));
  assert.deepEqual(film.story.direction.hook, { question, visual, text });
  assert.equal(film.story.segments.length, 4); // opening + two factual beats + ending
});

// The idea first (references/research.md): each point carries ideas designed from its material, the film's own among them
function withIdeas(f = facts()) {
  f.story[0].special = "The demo's own screens";
  f.story[0].becomes.unshift({ anim: "own", beat: "beats/demo.js", pitch: "The demo's screens assemble into the tool", why: "Its screens fly in and lock", sketch: "research/sketches/s1.png" });
  return f;
}

test("the opening is chosen by the story: it hands over to the first point", (t) => {
  const opening = (f) => {
    const dir = workspace(t, f), r = run(dir, "apply-research.mjs", [dir]);
    assert.equal(r.status, 0, r.stderr);
    return { seg: JSON.parse(readFileSync(join(dir, "film.json"))).story.segments[0], out: r.stdout };
  };
  // a first point that is a beat: the page stands up (right or left), and the direction is asked to name it
  let f = facts(); delete f.picks.opening;
  let o = opening(f);
  assert.equal(o.seg.beat, "page-stand");
  assert.match(o.out, /names no opening/);
  // the direction's own choice wins, and no warning
  f = facts(); delete f.picks.opening; f.directions[0].opening = { id: "page-stand-left", why: "the toy comes out to the left of the page" };
  o = opening(f);
  assert.deepEqual([o.seg.beat, o.seg.turn], ["page-stand", "left"]);
  assert.doesNotMatch(o.out, /opening/);
  // a first point rising from the pinned post: the page floating, which ends on that post
  f = facts(); delete f.picks.opening; f.story[0].becomes = [{ anim: "act2" }, ...f.story[0].becomes];
  o = opening(f);
  assert.equal(o.seg.story, "opening");
  // the page floating before a beat: said, since it ends on the pinned post
  f = facts(); f.picks.opening = "opening";
  assert.match(opening(f).out, /ends with the toy on the pinned post/);
});

test("an idea is picked by its place, and a point without one of the film's own is said", (t) => {
  const f = withIdeas();
  f.picks.story = [{ id: "s1", idea: 1 }, "s2"];
  const dir = workspace(t, f), r = run(dir, "apply-research.mjs", [dir]);
  assert.equal(r.status, 0, r.stderr);
  assert.equal(JSON.parse(readFileSync(join(dir, "film.json"))).story.segments[1].beat, "count");
  assert.match(r.stdout, /story point "s2" has no idea of the film's own/);
  assert.doesNotMatch(r.stdout, /story point "s1" has no idea/);
  // the direction's first idea for s1 is its own: a beat of the film still to write
  f.picks.story = ["s1", "s2"];
  writeFileSync(join(dir, "research/facts.json"), JSON.stringify(f));
  writeFileSync(join(dir, "research/story-test.json"), JSON.stringify(readyReport(f)));
  const own = run(dir, "apply-research.mjs", [dir]);
  assert.equal(JSON.parse(readFileSync(join(dir, "film.json"))).story.segments[1].beat, "beats/demo.js");
  assert.match(own.stdout, /write beats\/demo\.js/);
  // an idea that is not there stops it
  f.picks.story = [{ id: "s1", idea: 5 }, "s2"];
  writeFileSync(join(dir, "research/facts.json"), JSON.stringify(f));
  assert.match(run(dir, "apply-research.mjs", [dir]).stderr, /has no idea 5/);
});

test("the story page shows each point's ideas with their sketch and pitch, the opening the story chose, and no opening to pick", (t) => {
  const f = withIdeas();
  f.directions[0].pitch = "The tool builds itself out of its own demo";
  f.directions[0].opening = { id: "page-stand", why: "the toy comes out ready to reveal the demo" };
  const dir = workspace(t, f);
  const r = run(dir, "materials.mjs", [dir, "--html-only", "--lang", "zh-Hant"]);
  assert.equal(r.status, 0, r.stderr);
  const html = readFileSync(join(dir, "research/materials.html"), "utf8");
  assert.match(html, /The demo's screens assemble into the tool/);
  assert.match(html, /The tool builds itself out of its own demo/);
  assert.match(html, /開場（按故事揀）/);
  assert.doesNotMatch(html, /點樣開場/);
  assert.match(html, /呢條片自己嘅動畫/);
  // what still lacks an idea of the film's own, or its sketch, is said before the user sees it
  assert.match(r.stdout, /s1: its own idea "The demo's screens assemble into the tool" has no sketch/);
  assert.match(r.stdout, /s2 "Learn the method": no idea of the film's own yet/);
  // the page the studio serves: its pictures beside it, and a note on any card
  const served = readFileSync(join(dir, "research/story/index.html"), "utf8");
  assert.match(served, /id="notes"/);
  assert.doesNotMatch(served, /file:\/\//);
  // older workspaces without directions keep the opening choice
  delete f.directions; f.picks = { story: ["s1"] };
  writeFileSync(join(dir, "research/facts.json"), JSON.stringify(f));
  assert.equal(run(dir, "materials.mjs", [dir, "--html-only", "--lang", "zh-Hant"]).status, 0);
  assert.match(readFileSync(join(dir, "research/materials.html"), "utf8"), /點樣開場/);
});

test("a skill's animation takes this creator's opts, never the catalog's example", (t) => {
  // a line left out: the story page says so, and apply-research stops before another film's line reaches this one
  let f = facts(); f.story[1].becomes = [{ anim: "phrase", opts: {} }];
  let dir = workspace(t, f);
  assert.match(run(dir, "materials.mjs", [dir, "--html-only"]).stdout, /s2: phrase needs "text"/);
  const stopped = run(dir, "apply-research.mjs", [dir]);
  assert.equal(stopped.status, 1);
  assert.match(stopped.stderr, /phrase needs "text"/);
  // a calendar without a count or a stamp has none: not the example's 10,000 and 万粉
  f = facts(); f.story[1].becomes = [{ anim: "calendar", opts: { from: "2026-01-01", to: "2026-03-01" } }];
  dir = workspace(t, f);
  assert.equal(run(dir, "apply-research.mjs", [dir]).status, 0);
  assert.deepEqual(JSON.parse(readFileSync(join(dir, "film.json"))).story.segments[2], { beat: "calendar", bars: 4, from: "2026-01-01", to: "2026-03-01", why: "See how the work was made" });
  // act 2 rises from the post and number its opts name; an opt it does not take is said
  f = facts(); f.story[0].becomes = [{ anim: "act2", opts: { post: "p2", number: "views", colour: "red" } }];
  dir = workspace(t, f);
  const applied = run(dir, "apply-research.mjs", [dir]);
  assert.equal(applied.status, 0, applied.stderr);
  const film = JSON.parse(readFileSync(join(dir, "film.json")));
  assert.equal(film.counter.display, "500");
  assert.deepEqual(film.story.segments[1], { story: "act2", why: "See what the creator makes" });
  assert.match(applied.stdout, /act2 does nothing with "colour"/);
});

test("a point's material may be a folder of their work: the page shows its first picture", (t) => {
  const f = facts(); f.story[0].material = ["assets/work/"];
  const dir = workspace(t, f);
  mkdirSync(join(dir, "assets/work"), { recursive: true });
  for (const n of ["10.png", "2.png", "notes.txt"]) writeFileSync(join(dir, "assets/work", n), "x");
  const r = run(dir, "materials.mjs", [dir, "--html-only"]);
  assert.equal(r.status, 0, r.stderr);
  const served = readFileSync(join(dir, "research/story/index.html"), "utf8");
  assert.match(served, /img\/\d+-2\.png/); // numbered in the order the page first shows each picture
  assert.doesNotMatch(served, /notes\.txt|file:\/\//);
});

test("each film's studio takes a port of its own, and one already serving the film is used", async (t) => {
  const dir = workspace(t);
  const blocker = createServer(() => {}); // another program on the first port, which never answers
  await new Promise((ok) => blocker.listen(0, "127.0.0.1", ok));
  t.after(() => blocker.close());
  const first = blocker.address().port;
  const start = (port) => new Promise((ok, no) => {
    const c = spawn(process.execPath, [script("studio.mjs"), "--film", dir, "--port", String(port)]);
    let out = "";
    c.stdout.on("data", (d) => { out += d; if (/notes land in/.test(out)) ok({ c, out }); });
    c.on("exit", () => ok({ c, out }));
    setTimeout(() => no(new Error(`no address: ${out}`)), 8000);
  });
  const a = await start(first);
  t.after(() => a.c.kill());
  const port = +a.out.match(/127\.0\.0\.1:(\d+)\/storyboard/)[1];
  assert.ok(port > first);
  assert.match(a.out, /taken by another film's studio or program/);
  const b = await start(first);
  t.after(() => b.c.kill());
  assert.match(b.out, /already running/);
  assert.match(b.out, new RegExp(`127\\.0\\.0\\.1:${port}/storyboard`));
});

test("a direction's card shows the image people remember, and its opening once, in its own words", (t) => {
  const f = withIdeas();
  f.directions[0].image = "The demo's screens snapping into the tool around the toy";
  f.directions[0].opening = { id: "page-stand-left", why: "the page lies flat like the desk in the demo, then stands up to the left" };
  const dir = workspace(t, f);
  const r = run(dir, "materials.mjs", [dir, "--html-only", "--lang", "zh-Hant"]);
  const html = readFileSync(join(dir, "research/materials.html"), "utf8");
  assert.match(html, /令人記住嘅畫面:<\/b> The demo's screens snapping/);
  assert.match(html, /開場（按故事揀）:<\/b> the page lies flat like the desk in the demo, then stands up to the left<\/p>/);
  assert.doesNotMatch(r.stdout, /no image people remember/);
  // without its why, the opening as the viewer sees it, never "開場：" twice; without an image, it is said
  delete f.directions[0].opening.why; delete f.directions[0].image;
  writeFileSync(join(dir, "research/facts.json"), JSON.stringify(f));
  const again = run(dir, "materials.mjs", [dir, "--html-only", "--lang", "zh-Hant"]);
  assert.match(readFileSync(join(dir, "research/materials.html"), "utf8"), /開場（按故事揀）:<\/b> 主頁好似螢幕咁平放，向左轉身企起/);
  assert.match(again.stdout, /direction A "Learn by making": no image people remember yet/);
});

test("their words in 「」 are checked word for word against the texts kept", (t) => {
  const f = facts();
  f.posts[1].text = "工具越来越智能，我越来越像前台。今天说说为什么。";
  f.story[1].special = "他自己的话「工具越来越智能，我越来越像前台」";
  f.story[1].says = "开头和结尾：「工具越来越智能……像前台」";
  f.directions[0].pitch = "「工具越智能，我越像前台」";
  const dir = workspace(t, f);
  const out = run(dir, "materials.mjs", [dir, "--html-only"]).stdout;
  // a cut marked …… holds; a cut left unmarked is said
  assert.doesNotMatch(out, /「工具越来越智能，我越来越像前台」 is not|「工具越来越智能……像前台」 is not/);
  assert.match(out, /「工具越智能，我越像前台」 is not word for word/);
  // a source kept in research/sources/ counts too
  mkdirSync(join(dir, "research/sources"), { recursive: true });
  writeFileSync(join(dir, "research/sources/readme.txt"), "工具越智能，我越像前台（标题版）");
  assert.doesNotMatch(run(dir, "materials.mjs", [dir, "--html-only"]).stdout, /is not word for word/);
});

test("a direction may open with an opening of the film's own, shown by its pitch and sketch; each card says how long it plays", (t) => {
  const f = facts();
  f.directions[0].opening = { id: "own", beat: "beats/sail.js", pitch: "The boat in their banner sails out of the page", why: "their banner's boat" };
  delete f.picks.opening;
  const dir = workspace(t, f);
  let r = run(dir, "materials.mjs", [dir, "--html-only", "--lang", "zh-Hans"]);
  let html = readFileSync(join(dir, "research/materials.html"), "utf8");
  assert.match(html, /开场（按故事选）:<\/b> The boat in their banner sails out of the page · their banner's boat/);
  assert.doesNotMatch(html, /这部片自己的动画/);
  assert.match(r.stdout, /its own opening needs a pitch and a sketch/);
  // the page floating (6 s) is not it: two bars of its own (4 s), a count and a line (3 bars each, 12 s), the end card
  assert.match(html, /<span class="len">约 22 秒<\/span>/);
  mkdirSync(join(dir, "research/sketches"), { recursive: true });
  writeFileSync(join(dir, "research/sketches/sail.png"), "x");
  f.directions[0].opening.sketch = "research/sketches/sail.png";
  writeFileSync(join(dir, "research/facts.json"), JSON.stringify(f));
  writeFileSync(join(dir, "research/story-test.json"), JSON.stringify(readyReport(f)));
  r = run(dir, "materials.mjs", [dir, "--html-only", "--lang", "zh-Hans"]);
  assert.doesNotMatch(r.stdout, /its own opening needs/);
  assert.match(readFileSync(join(dir, "research/story/index.html"), "utf8"), /class="pv osk" style="background-image:url\('img\/\d+-sail\.png'\)/);
  // apply-research makes it the first segment, a beat still to write
  const applied = run(dir, "apply-research.mjs", [dir]);
  assert.equal(applied.status, 0, applied.stderr);
  assert.deepEqual(JSON.parse(readFileSync(join(dir, "film.json"))).story.segments[0], { beat: "beats/sail.js", bars: 2 });
  assert.match(applied.stdout, /write beats\/sail\.js before the story step/);
});

test("a pinned post that is a paid partnership is marked on the page and kept out of the film unless the story names it", (t) => {
  const f = facts(); f.posts[0].sponsored = true; f.story[0].posts = ["p2"];
  const dir = workspace(t, f);
  assert.equal(run(dir, "materials.mjs", [dir, "--html-only", "--lang", "zh-Hans"]).status, 0);
  assert.match(readFileSync(join(dir, "research/materials.html"), "utf8"), /<em class="ad">付费合作<\/em>/);
  let applied = run(dir, "apply-research.mjs", [dir]);
  assert.equal(applied.status, 0, applied.stderr);
  assert.equal(JSON.parse(readFileSync(join(dir, "film.json"))).posts.pinned.title, "Tutorial");
  assert.doesNotMatch(applied.stdout, /paid partnership/);
  // the story names it: it is used, and said
  f.story[0].posts = ["p1"];
  writeFileSync(join(dir, "research/facts.json"), JSON.stringify(f));
  writeFileSync(join(dir, "research/story-test.json"), JSON.stringify(readyReport(f)));
  applied = run(dir, "apply-research.mjs", [dir]);
  assert.match(applied.stdout, /"Tool demo", is a paid partnership/);
});

test("each direction has a person at its heart, shown first on its card; the moments found are listed, used or not", (t) => {
  const f = facts();
  f.moments = [
    { what: "The night a failed export made them write the first check", date: "2026-03-02", source: "https://example.org/p1", story: "s1" },
    { what: "A reader wrote that the check saved her thesis film", source: "https://example.org/p9" },
  ];
  const dir = workspace(t, f);
  let r = run(dir, "materials.mjs", [dir, "--html-only", "--lang", "zh-Hans"]);
  assert.equal(r.status, 0, r.stderr);
  let html = readFileSync(join(dir, "research/materials.html"), "utf8");
  // the heart comes before the pitch and the opening, in rows
  assert.match(html, /<div class="heart"><span class="hl">片子的中心<\/span><div class="row"><span class="lb">是谁<\/span><span class="val">An editor who builds the checks they need/);
  assert.match(html, /找到的私人时刻[\s\S]*The night a failed export[\s\S]*用在:<\/b> A[\s\S]*A reader wrote[\s\S]*没用:/);
  assert.match(r.stdout, /moment "A reader wrote that the check saved her thesis film": in no direction, and no reason why/);
  assert.doesNotMatch(r.stdout, /no person at its heart/);
  assert.doesNotMatch(r.stdout, /every point is a number/);
  // the reason given, the warning goes; the review packet carries the moments
  f.moments[1].why = "Not in a post we could open";
  writeFileSync(join(dir, "research/facts.json"), JSON.stringify(f));
  writeFileSync(join(dir, "research/story-test.json"), JSON.stringify(readyReport(f)));
  r = run(dir, "materials.mjs", [dir, "--html-only", "--lang", "en"]);
  assert.doesNotMatch(r.stdout, /no reason why/);
  assert.match(readFileSync(join(dir, "research/materials.html"), "utf8"), /Not used:<\/b> Not in a post we could open/);
  assert.match(run(dir, "story-test.mjs", [dir]).stdout + readFileSync(join(dir, "research/story-test.md"), "utf8"), /saved her thesis film/);
});

test("a direction without a person at its heart is said: on the page, by the story page's check and by apply-research", (t) => {
  const f = facts();
  delete f.directions[0].heart;
  f.story[1].numbers = [metric("500")];
  const dir = workspace(t, f);
  const r = run(dir, "materials.mjs", [dir, "--html-only", "--lang", "zh-Hans"]);
  assert.match(readFileSync(join(dir, "research/materials.html"), "utf8"), /<p class="gap">还没写中心的人/);
  assert.match(r.stdout, /no person at its heart yet/);
  assert.match(r.stdout, /every point is a number and none holds its heart's moment/);
  assert.match(r.stdout, /no personal moments written down/);
  assert.match(resolveDirection(f).warnings.join("\n"), /no person at its heart/);
  // looked and found none: the page says so, and a heart without a moment stands
  f.directions[0].heart = { who: "An editor who builds the checks they need", why: "Their own exports kept failing" };
  f.moments = [];
  writeFileSync(join(dir, "research/facts.json"), JSON.stringify(f));
  const again = run(dir, "materials.mjs", [dir, "--html-only", "--lang", "zh-Hans"]);
  assert.doesNotMatch(again.stdout, /no person at its heart|names no moment|no personal moments/);
  assert.match(readFileSync(join(dir, "research/materials.html"), "utf8"), /找过，没找到私人时刻/);
});

test("what production needs is its own row, the creator's line is marked when the page is in another language, and a black cover is left out", (t) => {
  const f = facts();
  f.directions[0].prepare = ["Install the gallery's Cinzel face"];
  f.posts[0].cover = "assets/p1.png"; f.posts[0].shot = "research/shots/p1.png";
  const dir = workspace(t, f);
  // a black first frame as the cover, the post page's own shot beside it
  mkdirSync(join(dir, "research/shots"), { recursive: true });
  const made = spawnSync("python3", ["-c", "import sys\nfrom PIL import Image\nImage.new('RGB', (320, 180), (3, 3, 4)).save(sys.argv[1])\nImage.new('RGB', (320, 180), (200, 180, 120)).save(sys.argv[2])", join(dir, "assets/p1.png"), join(dir, "research/shots/p1.png")], { encoding: "utf8" });
  assert.equal(made.status, 0, made.stderr);
  const r = run(dir, "materials.mjs", [dir, "--html-only", "--lang", "zh-Hant"]);
  assert.equal(r.status, 0, r.stderr);
  const html = readFileSync(join(dir, "research/materials.html"), "utf8");
  assert.match(html, /<p class="prep"><b>製作前要準備:<\/b> Install the gallery's Cinzel face<\/p>/);
  assert.doesNotMatch(html, /class="gap"[^<]*<b>[^<]*<\/b>[^<]*Cinzel/);
  // film.json says zh-Hans (new-film's default), the page is zh-Hant: the line is marked as the film's words
  assert.match(html, /<div class="line"><span class="lt">片入面嘅字<\/span>Tool demo/);
  assert.match(r.stdout, /p1's cover \(assets\/p1\.png\) is all but black/);
  assert.match(html, /shots\/p1\.png/);
  assert.doesNotMatch(html, /url\('file:\/\/[^']*assets\/p1\.png'\)/);
  // the same language: no mark
  assert.equal(run(dir, "materials.mjs", [dir, "--html-only", "--lang", "zh-Hans"]).status, 0);
  assert.doesNotMatch(readFileSync(join(dir, "research/materials.html"), "utf8"), /class="lt"/);
});

test("an ending picked from another direction is said until the direction takes it", () => {
  const f = facts();
  f.picks.cta = { slogan: ["Follow along"], prop: "a tiny tool" };
  assert.match(resolveDirection(f).warnings.join("\n"), /the ending picked \("Follow along"\) is not direction "method"'s own \("Build along"\)/);
  f.directions[0].cta = f.picks.cta;
  assert.doesNotMatch(resolveDirection(f).warnings.join("\n"), /ending picked/);
});

test("apply-research again keeps an approved toy approved; each story-test round's review is kept", (t) => {
  const f = facts(), dir = workspace(t, f);
  assert.equal(run(dir, "apply-research.mjs", [dir]).status, 0);
  assert.equal(JSON.parse(readFileSync(join(dir, "film.json"))).step, "toy");
  const film = JSON.parse(readFileSync(join(dir, "film.json"))); film.step = "story";
  writeFileSync(join(dir, "film.json"), JSON.stringify(film));
  const again = run(dir, "apply-research.mjs", [dir]);
  assert.equal(JSON.parse(readFileSync(join(dir, "film.json"))).step, "story");
  assert.match(again.stdout, /next step: the storyboard \(the toy is approved; the story changed\)/);
  // the story changes: the review of the one before is kept as round 1, once
  f.directions[0].payoff = "Know what to build first";
  writeFileSync(join(dir, "research/facts.json"), JSON.stringify(f));
  const brief = run(dir, "story-test.mjs", [dir]);
  assert.match(brief.stdout, /kept as research\/story-test-round1\.json/);
  assert.equal(readFileSync(join(dir, "research/story-test-round1.json"), "utf8"), readFileSync(join(dir, "research/story-test.json"), "utf8"));
  assert.doesNotMatch(run(dir, "story-test.mjs", [dir]).stdout, /round2/);
});

test("act 3 with a beat after it plays a bar of its exit and leaps; last, its whole exit", (t) => {
  let f = facts();
  f.story[0].becomes = [{ anim: "act3", opts: { post: "p1" } }];
  let dir = workspace(t, f);
  let applied = run(dir, "apply-research.mjs", [dir]);
  assert.equal(applied.status, 0, applied.stderr);
  let film = JSON.parse(readFileSync(join(dir, "film.json")));
  assert.deepEqual(film.story.segments[2].story.map((v) => +v.toFixed(3)), [20.383, 22.383]);
  assert.equal(film.story.exit, "jump");
  // act 3 last: the whole exit, into the end card
  f = facts();
  f.story[1].becomes = [{ anim: "act3", opts: { post: "p2" } }];
  dir = workspace(t, f);
  applied = run(dir, "apply-research.mjs", [dir]);
  assert.equal(applied.status, 0, applied.stderr);
  film = JSON.parse(readFileSync(join(dir, "film.json")));
  assert.deepEqual(film.story.segments.slice(2, 4).map((s) => s.story), ["act3", "exit"]);
});

test("a company: no posts with an opening of its own, its logo and website named, the handle left off on request", (t) => {
  const f = facts();
  f.kind = "company";
  f.posts = [];
  f.story.forEach((s) => { delete s.posts; });
  delete f.picks.opening; // the direction's own opening decides
  f.directions[0].opening = { id: "page-stand", why: "the page stands up" };
  let dir = workspace(t, f);
  // the page would show a post it does not have: said, nothing written
  let applied = run(dir, "apply-research.mjs", [dir]);
  assert.notEqual(applied.status, 0);
  assert.match(applied.stderr, /no posts, but the film opens on their page \("page-stand"\): give it their work as posts/);
  // its own opening: the film goes on, with no page, no handle under the name
  f.directions[0].opening = { id: "own", beat: "beats/site.js", pitch: "Their site lights up", sketch: "research/sketches/site.png" };
  f.directions[0].cta = { slogan: ["Connecting Intelligence", "& Creativity"], prop: "their logo", handle: false };
  dir = workspace(t, f);
  mkdirSync(join(dir, "beats"), { recursive: true });
  writeFileSync(join(dir, "beats/site.js"), "export function makeBeat() {}");
  applied = run(dir, "apply-research.mjs", [dir]);
  assert.equal(applied.status, 0, applied.stderr);
  assert.match(applied.stdout, /no posts \(the page is never shown\)/);
  const film = JSON.parse(readFileSync(join(dir, "film.json")));
  assert.equal(film.kind, "company");
  assert.equal(film.cta.handle.text, "");
  assert.equal(film.posts.pinned.title, undefined);
  // the story page names its logo, and its website when the link is not a profile
  const page = JSON.parse(readFileSync(join(dir, "film.json"))); delete page.source.platform;
  writeFileSync(join(dir, "film.json"), JSON.stringify(page));
  f.directions[0].opening = { id: "page-stand" }; // no words of its own: the catalog's, in a company's words
  writeFileSync(join(dir, "research/facts.json"), JSON.stringify(f));
  assert.equal(run(dir, "materials.mjs", [dir, "--html-only", "--lang", "zh-Hans"]).status, 0);
  const html = readFileSync(join(dir, "research/materials.html"), "utf8");
  assert.match(html, /logo鼓起变成公仔/);
  assert.doesNotMatch(html, /头像鼓起/);
  assert.match(html, /官网像屏幕一样平放/);
});

test("the story page: directions side by side, what a viewer comes for, links to every part, how far the film has come", (t) => {
  const f = facts();
  const one = f.directions[0];
  f.directions = ["A", "B", "C"].map((k, i) => ({ ...structuredClone(one), id: `d${i}`, title: `Story ${k}` }));
  f.directions[0].viewer = { need: "Their exports keep failing", finds: "The checks they built, and how to run them", when: "Before the next export", next: "The pinned tutorial" };
  f.recommendedDirection = "d0"; f.picks.direction = "d0";
  let dir = workspace(t, f);
  let r = run(dir, "materials.mjs", [dir, "--html-only", "--lang", "en"]);
  assert.equal(r.status, 0, r.stderr);
  // the two without a viewer are named; the one with it is not
  assert.match(r.stdout, /direction B "Story B": doesn't say yet what a viewer comes to them for .*lacks need, finds, when/);
  assert.doesNotMatch(r.stdout, /direction A "Story A": doesn't say/);
  const served = readFileSync(join(dir, "research/story/index.html"), "utf8");
  assert.match(served, /<table class="compare">/);
  assert.match(served, /What they need<\/th><td>Their exports keep failing<\/td><td><\/td>/);
  // every link to a part of the page has its part
  const ids = new Set([...served.matchAll(/ id="([^"]+)"/g)].map((m) => m[1]));
  const links = [...served.matchAll(/href="#([^"]+)"/g)].map((m) => m[1]);
  assert.ok(links.includes("dir-C") && links.includes("notes") && links.includes("dir-A-b2"));
  assert.deepEqual(links.filter((id) => !ids.has(id)), []);
  // the chat's file has no notes, so no link to them; progress from film.json step
  const file = readFileSync(join(dir, "research/materials.html"), "utf8");
  assert.doesNotMatch(file, /href="#notes"/);
  assert.match(served, /<dt>Story<\/dt><dd>waiting for your pick/);
  assert.match(served, /<dt>Toy<\/dt><dd>not made yet/);
  // one direction: no table and no B or C, its viewer at a glance, said once
  const f1 = facts();
  f1.directions[0].viewer = { who: "Video editors", need: "Their exports keep failing", finds: "The checks they built", when: "Before the next export" };
  dir = workspace(t, f1);
  r = run(dir, "materials.mjs", [dir, "--html-only", "--lang", "en"]);
  assert.equal(r.status, 0, r.stderr);
  const single = readFileSync(join(dir, "research/story/index.html"), "utf8");
  assert.doesNotMatch(single, /class="compare"|href="#dir-B"|Pick one \(A \/ B \/ C\)/);
  assert.match(single, /class="glance"><h3>This story at a glance/);
  assert.equal(single.match(/Video editors/g).length, 1); // at a glance, not again on the card or in the brief
});

// ── a story told as a scene: the line a viewer retells, the first five seconds, the scene, its frames ──
// a 1 × 1 PNG, for a frame's picture
const PIXEL = Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==", "base64");
function asScene(f = facts()) {
  Object.assign(f.directions[0], {
    retold: "就是那个把自己的导出检查做成工具的剪辑师",
    intro: { words: "「导出前先查一遍」", does: "Ticks a box on its own page, and the page answers", carries: "a clipboard" },
    scene: { where: "Inside the export window of their own demo", wants: "To get one clean export out", stuck: "Every export comes back with a red mark", turn: "They stop exporting and build the check: the marks line up and go green" },
    tone: "dry: they write in lists",
    frames: [
      { picture: "research/frames/a-1.png", part: "intro", at: [0, 5], seen: "The toy steps out with a clipboard and ticks a box", words: ["Test creator"] },
      { picture: "research/frames/a-2.png", part: "stuck", at: [5, 12], seen: "A red mark lands on every export", words: [] },
      { picture: "research/frames/a-3.png", part: "turn", at: [12, 20], seen: "The marks line up and go green", words: [], key: true },
    ],
  });
  return f;
}
function withFramePictures(dir) {
  mkdirSync(join(dir, "research/frames"), { recursive: true });
  for (const n of [1, 2, 3]) writeFileSync(join(dir, `research/frames/a-${n}.png`), PIXEL);
}

test("a direction is asked for the line a viewer retells, a scene and frames: said when missing, never a stop", () => {
  const plain = resolveDirection(facts());
  assert.ok(plain.warnings.some((w) => /no line a viewer would retell/.test(w)), plain.warnings.join("\n"));
  assert.ok(plain.warnings.some((w) => /not a scene yet/.test(w)));
  assert.ok(plain.warnings.some((w) => /no frames/.test(w)));
  const told = resolveDirection(asScene());
  assert.ok(!told.warnings.some((w) => /retell|not a scene|no frames/.test(w)), told.warnings.join("\n"));
  // a scene with nothing in the way is said
  const f = asScene();
  delete f.directions[0].scene.stuck;
  assert.ok(resolveDirection(f).warnings.some((w) => /not a scene yet/.test(w)));
});

test("a card opens on the line and its frames, then the first five seconds and the scene; the page says what a direction lacks", (t) => {
  const f = asScene();
  f.character = { words: [{ text: "导出前先查一遍", source: "https://example.org/bio" }], carries: ["a clipboard"], world: { where: "their demo's export window", colours: ["#112233", "#F0842C"], things: ["red marks"] }, tone: "dry" };
  const dir = workspace(t, f);
  withFramePictures(dir);
  for (const lang of ["zh-Hans", "zh-Hant", "en"]) {
    const r = run(dir, "materials.mjs", [dir, "--html-only", "--lang", lang]);
    assert.equal(r.status, 0, r.stderr);
    const html = readFileSync(join(dir, "research/materials.html"), "utf8");
    const card = html.slice(html.indexOf('<article class="direction"'));
    assert.match(card, /class="retold"[\s\S]*就是那个把自己的导出检查做成工具的剪辑师/);
    assert.equal((card.match(/<figure class="frame/g) ?? []).length, 3, "three frames, each a picture of its own");
    assert.match(card, /class="frame key"/, "the image to remember is marked");
    assert.match(card, /Every export comes back with a red mark/);
    assert.ok(card.indexOf('class="retold"') < card.indexOf('class="frames"') && card.indexOf('class="frames"') < card.indexOf('class="heart"'), "the line, then the frames, before the rest");
    assert.ok(!/class="strip"/.test(card), "the frames stand in for the small strip");
    assert.match(html, /id="who"[\s\S]*导出前先查一遍[\s\S]*class="sw"/, "who they are on the page, with their colours");
    assert.ok(!/no line a viewer|not a scene yet|no frames yet|no "character"/.test(r.stdout), r.stdout);
  }
  // a direction written before all this keeps its card, and the page says what it lacks
  const old = workspace(t);
  const r = run(old, "materials.mjs", [old, "--html-only", "--lang", "en"]);
  assert.equal(r.status, 0, r.stderr);
  for (const said of [/no line a viewer would retell yet/, /not a scene yet/, /first five seconds/, /no frames yet/, /no "character" yet/]) assert.match(r.stdout, said);
  assert.match(readFileSync(join(old, "research/materials.html"), "utf8"), /class="strip"/);
  // a frame whose picture is missing, a frame that tells the story in words, no image to remember
  const g = asScene();
  g.directions[0].frames[1].words = ["one", "two", "three", "four", "five"];
  delete g.directions[0].frames[2].key;
  const lacking = workspace(t, g);
  const r2 = run(lacking, "materials.mjs", [lacking, "--html-only", "--lang", "en"]);
  assert.match(r2.stdout, /frame 1 has no picture on the page yet/);
  assert.match(r2.stdout, /frame 2 puts 5 lines of words on screen/);
  assert.match(r2.stdout, /no frame is the image to remember/);
});

test("two points that are both numbers counting up are said: one count at most", (t) => {
  const f = asScene();
  f.story[1].numbers = [metric("500")];
  f.story[1].becomes = [{ anim: "count", opts: { to: 500, label: "views" } }];
  const dir = workspace(t, f);
  const r = run(dir, "materials.mjs", [dir, "--html-only", "--lang", "en"]);
  assert.match(r.stdout, /2 of its points are numbers counting up/);
});

test("a story with frames is read without its words, then blind: neither page holds the line, and the review asks three more things", (t) => {
  const f = asScene();
  const dir = workspace(t, f);
  withFramePictures(dir);
  let r = run(dir, "story-test.mjs", [dir]);
  assert.equal(r.status, 0, r.stderr);
  assert.match(r.stdout, /wrote research\/story-silent\.md \(.*\) and research\/story-blind\.md: give them in that order to one reader who has not seen the story/);
  // first the pictures alone: no line of what moves, no word on screen, nothing of the story
  const silent = readFileSync(join(dir, "research/story-silent.md"), "utf8");
  assert.equal((silent.match(/frames\/(silent\/)?a-[123]\.(png|jpg)/g) ?? []).length, 3, "the three frames, with their words taken off where this computer can");
  assert.ok(!/moves:|words on screen/.test(silent), "the silent page gives the pictures and nothing under them");
  for (const hidden of ["就是那个把自己的导出检查做成工具的剪辑师", "A red mark lands on every export", "Test creator", f.directions[0].premise, f.directions[0].scene.wants]) assert.ok(!silent.includes(hidden), `the silent page must not hold "${hidden}"`);
  assert.match(silent, /no other file until you have given your answers to this one/);
  const blind = readFileSync(join(dir, "research/story-blind.md"), "utf8");
  assert.match(blind, /A red mark lands on every export/);
  assert.match(blind, /frames\/a-3\.png/);
  for (const hidden of ["就是那个把自己的导出检查做成工具的剪辑师", f.directions[0].premise, f.directions[0].scene.wants, f.directions[0].payoff]) assert.ok(!blind.includes(hidden), `the blind page must not hold "${hidden}"`);
  let brief = readFileSync(join(dir, "research/story-test.md"), "utf8");
  assert.match(brief, /7\. The line[\s\S]*8\. The scene[\s\S]*9\. Shown, not written/);
  assert.match(brief, /retold, scene, shown, silent \(.*\), blind/);
  // what the blind reader said comes back into the brief, beside the line
  writeFileSync(join(dir, "research/story-blind.json"), JSON.stringify({ retell: "someone who checks exports", offer: "the tool", remember: "3", felt: "3", lost: "nowhere", wordless: "all three" }));
  r = run(dir, "story-test.mjs", [dir]);
  brief = readFileSync(join(dir, "research/story-test.md"), "utf8");
  assert.match(brief, /A reader who saw only\s+the frames said: "someone who checks exports"/);
  assert.match(brief, /9\. Shown, not written[\s\S]*The blind reader, of the\s+pictures alone: "all three"/, "with no silent reading yet, what the blind reader said of the pictures is in the brief");
  // the page is the reader's whole brief: what to open, and that an honest "lost" is wanted
  assert.match(blind, /Open only this file and the pictures it names/);
  assert.match(blind, /"I was lost at frame 5" is worth more than praise/);
  assert.match(blind, /What did the words add that the pictures had not already told you\?/);
  // what the reader said of the pictures alone is the brief's ninth question
  writeFileSync(join(dir, "research/story-silent.json"), JSON.stringify({ frames: ["a figure ticks a box", "red marks", "green marks"], story: "someone fixes red marks", turn: "3: red goes green", nothing: "1", read: "" }));
  r = run(dir, "story-test.mjs", [dir]);
  brief = readFileSync(join(dir, "research/story-test.md"), "utf8");
  assert.match(brief, /9\. Shown, not written: a reader who saw the frames with every word taken off said the story was:\s+"someone fixes red marks" \(frame by frame: 1 "a figure ticks a box"; 2 "red marks"; 3 "green marks"; what changes: "3: red goes green";\s+told nothing: "1"\)/);
  assert.match(brief, /With the words back, they added:\s+"all three"/);
  assert.ok(!/story-silent\.md/.test(r.stdout), "both readings are in: nothing more to hand over");
  // the six answers alone are no longer a complete review of a scene; with the three and the blind sentence, they are
  const six = readyReport(f);
  const issues = storyTestIssues(f, six);
  for (const key of ["retold", "scene", "shown"]) assert.ok(issues.some((i) => i.includes(`concrete ${key} answer`)), issues.join("\n"));
  assert.ok(issues.some((i) => /no blind reading/.test(i)));
  assert.ok(issues.some((i) => /no silent reading/.test(i)));
  assert.deepEqual(storyTestIssues(f, { ...six, retold: "The reader said the same person", scene: "Wants a clean export (1), red marks (2), the check (3)", shown: "All three frames read without words", silent: "someone fixes red marks", blind: "someone who checks exports" }), []);
  // a story written before the scene is complete on its six
  assert.deepEqual(storyTestIssues(facts(), readyReport(facts())), []);
});

test("a 9:16 film's frames stand three to a row, and the page is measured once its pictures are in", (t) => {
  const dir = workspace(t, asScene());
  withFramePictures(dir);
  const wide = run(dir, "materials.mjs", [dir, "--html-only", "--lang", "en"]);
  assert.equal(wide.status, 0, wide.stderr);
  assert.match(readFileSync(join(dir, "research/materials.html"), "utf8"), /<div class="frames" id=/);
  const film = JSON.parse(readFileSync(join(dir, "film.json"), "utf8"));
  film.format.size = [1080, 1920];
  writeFileSync(join(dir, "film.json"), JSON.stringify(film));
  const tall = run(dir, "materials.mjs", [dir, "--html-only", "--lang", "en"]);
  assert.equal(tall.status, 0, tall.stderr);
  assert.match(readFileSync(join(dir, "research/materials.html"), "utf8"), /<div class="frames tall" id=/);
  // a card's frames are most of its height: a page measured before they load is cut off below the first of them
  assert.match(readFileSync(script("materials.mjs"), "utf8"), /addEventListener\("load", \(\) => \{ document\.title = "material-height:"/);
});

test("what a frame shows can be played: each move for when things go wrong reaches the joints of its pose", () => {
  const dir = join(root, "skills/creator-toy-intro/example/isnail"); // the moves want a film with a toy: the skill's worked one
  const code = `
    const kit = await import(${JSON.stringify(join(root, "skills/creator-toy-intro/engine/lib/beatkit.js"))});
    const out = {};
    for (const name of ["startle", "duck", "slump", "shrug", "lookUp", "push", "kick", "holdUp"]) {
      const o = kit.stand([0, 0, 0]), rest = JSON.parse(JSON.stringify(o));
      kit[name](o, 1, 0, 2); // the middle of a two-second hold
      out[name] = { armR: o.armR, armL: o.armL, legR: o.legR, legL: o.legL, head: o.head.map((x, i) => x - rest.head[i]), lean: o.pitch - rest.pitch, rest: { armR: rest.armR, armL: rest.armL } };
    }
    console.log(JSON.stringify(out));`;
  const r = spawnSync(process.execPath, ["--input-type=module", "-e", code], { encoding: "utf8", env: { ...process.env, FILM: dir }, cwd: root });
  assert.equal(r.status, 0, r.stderr);
  const played = JSON.parse(r.stdout), book = JSON.parse(readFileSync(join(root, "skills/creator-toy-intro/engine/lib/poses.json"), "utf8")).poses;
  const near = (a, b, by) => a.every((x, i) => Math.abs(x - b[i]) <= by);
  for (const [name, m] of Object.entries(played)) {
    const j = book[name].joints;
    for (const arm of ["armR", "armL"]) assert.ok(near(m[arm], j[arm] ?? m.rest[arm], 0.11), `${name} ${arm}: the film ${JSON.stringify(m[arm])}, the frames ${JSON.stringify(j[arm])}`);
    assert.ok(near(m.head, j.head ?? [0, 0, 0], 0.06), `${name} head: the film ${JSON.stringify(m.head)}, the frames ${JSON.stringify(j.head)}`);
    assert.ok(Math.abs(m.lean - (j.body ?? [0, 0, 0])[0]) <= 0.03, `${name} leans ${m.lean} in the film, ${(j.body ?? [0])[0]} on the frames`);
    // push walks on the spot in the film (its legs swing through the frames' stride); the others stand as drawn
    if (name !== "push") for (const leg of ["legR", "legL"]) assert.ok(near(m[leg], j[leg] ?? [0, 0, 0], 0.11), `${name} ${leg}: the film ${JSON.stringify(m[leg])}, the frames ${JSON.stringify(j[leg])}`);
  }
});

test("resolveDirection warns on mixed 万/w+ counter units and unglossed niche acronyms, and clears glossed copy", () => {
  const f = facts();
  f.story[0].line = "单篇 16万 阅读";
  f.directions[0].frames = [
    { words: ["GEO 实战"] },
    { words: ["全网 20w+ 读者"] },
  ];
  f.directions[0].cta = { slogan: ["FDE 笔记", "找司徒"] };
  const badWarnings = resolveDirection(f).warnings.join("\n");
  assert.match(badWarnings, /mixes Chinese counter units.*20w\+/);
  assert.match(badWarnings, /niche acronym "GEO"/);
  assert.match(badWarnings, /niche acronym "FDE"/);

  // Unified counter units (20万+) + plain-language Chinese glosses beside acronyms + familiar acronyms (GPT/API) -> zero warnings!
  f.directions[0].frames = [
    { words: ["GEO · 让品牌进 AI 答案 · 五道真功夫"] },
    { words: ["GPT API 全网 20万+ 读者"] },
  ];
  f.directions[0].cta = { slogan: ["AI 搜索优化与企业落地", "找司徒K"] };
  const cleanWarnings = resolveDirection(f).warnings.join("\n");
  assert.doesNotMatch(cleanWarnings, /mixes Chinese counter units|niche acronym/);
});

test("resolveDirection warns on resume-dump post/metric stuffing and multi-metric retold lines, and clears focused 2–3 post stories", () => {
  const f = facts();
  for (let k = 3; k <= 7; k++) {
    f.posts.push({ id: `p${k}`, url: `https://example.org/p${k}`, title: `Post ${k}`, numbers: { views: metric(`${k}万`) } });
  }
  f.story[0].posts = ["p1", "p2", "p3", "p4"];
  f.story[0].numbers = [metric("70.1万"), metric("51.9万"), metric("15.9万")];
  f.story[1].posts = ["p5", "p6", "p7"];
  f.story[1].numbers = [metric("46.8万"), metric("1.46万")];
  f.directions[0].retold = "就是那个头顶小龙猫的非程序员，告别假忙用 Codex 跑出 51.9万 分层动画和 70.1万 三平台爆款的人";
  f.directions[0].frames = [
    { part: "after", words: ["四号矩阵自动跑", "公域引流私域", "实收 1.46万 元", "7篇实战长文"] },
    { part: "ending", words: ["季白羽", "@newbeeyu", "真实工作流与踩坑复盘", "关注 @newbeeyu"] },
  ];
  const dumped = resolveDirection(f).warnings.join("\n");
  assert.match(dumped, /packs 7 distinct posts into one short film \(s1 alone packs 4 posts\)/);
  assert.match(dumped, /attaches 5 separate metrics across its beats/);
  assert.match(dumped, /retold line reads like a multi-fact resume/);
  assert.match(dumped, /frame 1 crowds 4 text lines/);
  assert.doesNotMatch(dumped, /frame 2 crowds/, "4-strip ending frame is exempt");

  // Focused 2-post arc with 1 proof metric and crisp retold sentence -> zero focus warnings!
  f.story[0].posts = ["p1"];
  f.story[0].numbers = [];
  f.story[1].posts = ["p2"];
  f.story[1].numbers = [metric("51.9万")];
  f.directions[0].retold = "就是那个告别瞎忙自嘲、把一幅唐朝画拆成活纸片动画的季白羽";
  f.directions[0].frames = [
    { part: "turn", words: ["分层动画 · 51.9万阅读"] },
    { part: "ending", words: ["季白羽", "@newbeeyu", "真实工作流与踩坑复盘", "关注 @newbeeyu"] },
  ];
  const focused = resolveDirection(f).warnings.join("\n");
  assert.doesNotMatch(focused, /packs .* distinct posts|attaches .* separate metrics|multi-fact resume|crowds .* text lines/);
});
