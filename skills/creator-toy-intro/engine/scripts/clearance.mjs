// Where the toy goes into something solid (a wall, a piece pushed out of it,
// the lettering, the counter, a label, the prop), frame by frame, from
// build/anim.json: before Blender, in seconds. Each line is a moment to fix
// (references/clearance.md says how); none means nothing is in the way.
// check.mjs runs it too.
//
// usage: node engine/scripts/clearance.mjs <film folder> [--json] [--tol <mm>]   (or FILM=<film folder>)
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";

// the folder as an argument, like the other scripts take it: film.js reads FILM when it loads
const folder = process.argv.slice(2).find((a, i, all) => !a.startsWith("--") && all[i - 1] !== "--tol");
if (folder) process.env.FILM = resolve(folder);
if (!process.env.FILM) { console.error("usage: node engine/scripts/clearance.mjs <film folder> [--json] [--tol <mm>]"); process.exit(1); }
const { film, fromFilm } = await import("../lib/film.js");
const { clearance, describe, solidClashes, describeClashes, labelOverlaps, describeLabelOverlaps, lineOverlaps, describeLineOverlaps, edgeCrops, describeEdgeCrops, floatingSmallLetters, describeFloatingLetters, offStageHero, describeOffStageHero, offStageObjects, describeOffStageObjects, oversizedUiBoxes, describeOversizedUiBoxes, movieWraps, describeMovieWraps, cardScreenOverlaps, describeCardScreenOverlaps, heroFaceOcclusions, describeHeroFaceOcclusions, confettiOverText, describeConfettiOverText, lineBackdropClashes, describeLineBackdropClashes, propCoversToyBody, describePropCoversToyBody, heroStreaksOverText, describeHeroStreaksOverText, edgeOnCards, describeEdgeOnCards, pedestalSideClashes, describePedestalSideClashes, cardBezelMismatches, describeCardBezelMismatches, frameSlicesCard, describeFrameSlicesCard, sparksOverHeroFace, describeSparksOverHeroFace, plaqueInControlsZone, describePlaqueInControlsZone, preCutHeroGap, describePreCutHeroGap, propBlocksCard, describePropBlocksCard, floatingCtaBase, describeFloatingCtaBase, ctaPropBlocksLabels, describeCtaPropBlocksLabels, emptyCutFrames, describeEmptyCutFrames, coplanarCards, describeCoplanarCards, buriedCompoundCores, describeBuriedCompoundCores, lingeringPainHeadlines, describeLingeringPainHeadlines, flashCards, describeFlashCards, tinyShowcaseCards, describeTinyShowcaseCards, cardCoversBackdropProp, describeCardCoversBackdropProp, heroSelfClashes, describeHeroSelfClashes, backTurnedHero, describeBackTurnedHero, oversizedStageSlabs, describeOversizedStageSlabs, crowdedBeatFrames, describeCrowdedBeatFrames, propBlocksText, describePropBlocksText, blinkingBeatProps, describeBlinkingBeatProps, coplanarTableTops, describeCoplanarTableTops } = await import("../lib/clearance.js");

const arg = (k) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : null; };
const path = fromFilm("build/anim.json");
if (!existsSync(path)) { console.log("no build/anim.json yet: run.mjs anim first"); process.exit(1); }
const anim = JSON.parse(readFileSync(path, "utf8"));
const tol = arg("--tol") ? +arg("--tol") / 1000 : null;
const [fw, fh] = film.format?.size ?? [1920, 1080];
const { contacts, tol: limit, height } = clearance(anim, { tol, file: (p) => fromFilm(p) });
const moments = describe(contacts, height);
const rawClashes = solidClashes(anim);
const clashes = describeClashes(rawClashes);
const rawLabels = labelOverlaps(anim);
const labels = describeLabelOverlaps(rawLabels);
const lines = describeLineOverlaps(lineOverlaps(anim));
const crops = describeEdgeCrops(edgeCrops(anim, { aspect: fw / fh, file: (p) => fromFilm(p) }));
const floating = describeFloatingLetters(floatingSmallLetters(anim));
const offStage = [...describeOffStageHero(offStageHero(anim)), ...describeOffStageObjects(offStageObjects(anim))];
const oversized = describeOversizedUiBoxes(oversizedUiBoxes(anim));
const wraps = describeMovieWraps(movieWraps(anim));
const cardOverlaps = describeCardScreenOverlaps(cardScreenOverlaps(anim, { aspect: fw / fh }));
const faceOcclusions = describeHeroFaceOcclusions(heroFaceOcclusions(anim, { aspect: fw / fh, file: (p) => fromFilm(p) }));
const confettiText = describeConfettiOverText(confettiOverText(anim, { aspect: fw / fh }));
const lineBackdrops = describeLineBackdropClashes(lineBackdropClashes(anim, { aspect: fw / fh, file: (p) => fromFilm(p) }));
const bodyOcclusions = describePropCoversToyBody(propCoversToyBody(anim, { aspect: fw / fh, file: (p) => fromFilm(p) }));
const textStreaks = describeHeroStreaksOverText(heroStreaksOverText(anim, { aspect: fw / fh, file: (p) => fromFilm(p) }));
const edgeOn = describeEdgeOnCards(edgeOnCards(anim, { aspect: fw / fh }));
const pedClashes = describePedestalSideClashes(pedestalSideClashes(anim));
const bezelMis = describeCardBezelMismatches(cardBezelMismatches(anim, { aspect: fw / fh }));
const frameSlices = describeFrameSlicesCard(frameSlicesCard(anim, { aspect: fw / fh }));
const faceSparks = describeSparksOverHeroFace(sparksOverHeroFace(anim, { aspect: fw / fh, file: (p) => fromFilm(p) }));
const ctrlDip = describePlaqueInControlsZone(plaqueInControlsZone(anim, { aspect: fw / fh }));
const cutGaps = describePreCutHeroGap(preCutHeroGap(anim, { aspect: fw / fh, file: (p) => fromFilm(p) }));
const propBlocks = describePropBlocksCard(propBlocksCard(anim, { aspect: fw / fh }));
const floatBases = describeFloatingCtaBase(floatingCtaBase(anim));
const ctaLabelBlocks = describeCtaPropBlocksLabels(ctaPropBlocksLabels(anim, { aspect: fw / fh, file: (p) => fromFilm(p) }));
const emptyCuts = describeEmptyCutFrames(emptyCutFrames(anim, {}));
const coplanar = describeCoplanarCards(coplanarCards(anim, { aspect: fw / fh }));
const buriedCores = describeBuriedCompoundCores(buriedCompoundCores(anim));
const painLingering = describeLingeringPainHeadlines(lingeringPainHeadlines(anim));
const flashedCards = describeFlashCards(flashCards(anim, { aspect: fw / fh }));
const tinyCards = describeTinyShowcaseCards(tinyShowcaseCards(anim, { aspect: fw / fh }));
const coveredSky = describeCardCoversBackdropProp(cardCoversBackdropProp(anim, { aspect: fw / fh }));
const selfClashes = describeHeroSelfClashes(heroSelfClashes(anim, { file: (p) => fromFilm(p) }));
const backTurned = describeBackTurnedHero(backTurnedHero(anim));
const stageSlabs = describeOversizedStageSlabs(oversizedStageSlabs(anim, { aspect: fw / fh }));
const crowdedBeats = describeCrowdedBeatFrames(crowdedBeatFrames(anim, { aspect: fw / fh }));
const textBlocked = describePropBlocksText(propBlocksText(anim, { aspect: fw / fh }));
const blinkingProps = describeBlinkingBeatProps(blinkingBeatProps(anim));
const coplanarTops = describeCoplanarTableTops(coplanarTableTops(anim));
writeFileSync(fromFilm("build/clearance.json"), JSON.stringify({ tol: limit, moments, contacts, clashes, rawClashes, labels, lines, crops, floating, offStage, oversized, wraps, cardOverlaps, faceOcclusions, confettiText, lineBackdrops, bodyOcclusions, textStreaks, edgeOn, pedClashes, bezelMis, frameSlices, faceSparks, ctrlDip, cutGaps, propBlocks, floatBases, ctaLabelBlocks, emptyCuts, coplanar, buriedCores, painLingering, flashedCards, tinyCards, coveredSky, selfClashes, backTurned, stageSlabs, crowdedBeats, textBlocked, blinkingProps, coplanarTops }, null, 1));
if (process.argv.includes("--json")) console.log(JSON.stringify({ moments, clashes, labels, lines, crops, floating, offStage, oversized, wraps, cardOverlaps, faceOcclusions, confettiText, lineBackdrops, bodyOcclusions, textStreaks, edgeOn, pedClashes, bezelMis, frameSlices, faceSparks, ctrlDip, cutGaps, propBlocks, floatBases, ctaLabelBlocks, emptyCuts, coplanar, buriedCores, painLingering, flashedCards, tinyCards, coveredSky, selfClashes, backTurned, stageSlabs, crowdedBeats, textBlocked, blinkingProps, coplanarTops }, null, 1));
else if (!moments.length && !selfClashes.length && !clashes.length && !labels.length && !lines.length && !crops.length && !floating.length && !offStage.length && !oversized.length && !wraps.length && !cardOverlaps.length && !faceOcclusions.length && !confettiText.length && !lineBackdrops.length && !bodyOcclusions.length && !textStreaks.length && !edgeOn.length && !pedClashes.length && !bezelMis.length && !frameSlices.length && !faceSparks.length && !ctrlDip.length && !cutGaps.length && !propBlocks.length && !floatBases.length && !ctaLabelBlocks.length && !emptyCuts.length && !coplanar.length && !buriedCores.length && !painLingering.length && !flashedCards.length && !tinyCards.length && !coveredSky.length && !backTurned.length && !stageSlabs.length && !crowdedBeats.length && !textBlocked.length && !blinkingProps.length && !coplanarTops.length) console.log(`✓ the toy and props go through nothing (deeper than ${(limit * 1000).toFixed(1)} mm)`);
else {
  for (const m of moments) console.log(`${m.kind === "into" ? "✗" : "!"} ${m.text}`);
  for (const m of selfClashes) console.log(`✗ ${m.text}`);
  for (const m of clashes) console.log(`✗ ${m.text}`);
  for (const m of coplanar) console.log(`✗ ${m.text}`);
  for (const m of labels) console.log(`✗ ${m.text}`);
  for (const m of lines) console.log(`✗ ${m.text}`);
  for (const m of offStage) console.log(`✗ ${m.text}`);
  for (const m of oversized) console.log(`✗ ${m.text}`);
  for (const m of crops) console.log(`! ${m.text}`);
  for (const m of floating) console.log(`! ${m.text}`);
  for (const m of wraps) console.log(`! ${m.text}`);
  for (const m of cardOverlaps) console.log(`! ${m.text}`);
  for (const m of faceOcclusions) console.log(`! ${m.text}`);
  for (const m of confettiText) console.log(`! ${m.text}`);
  for (const m of lineBackdrops) console.log(`! ${m.text}`);
  for (const m of bodyOcclusions) console.log(`! ${m.text}`);
  for (const m of textStreaks) console.log(`! ${m.text}`);
  for (const m of edgeOn) console.log(`! ${m.text}`);
  for (const m of pedClashes) console.log(`! ${m.text}`);
  for (const m of bezelMis) console.log(`! ${m.text}`);
  for (const m of frameSlices) console.log(`! ${m.text}`);
  for (const m of faceSparks) console.log(`! ${m.text}`);
  for (const m of ctrlDip) console.log(`! ${m.text}`);
  for (const m of cutGaps) console.log(`! ${m.text}`);
  for (const m of propBlocks) console.log(`! ${m.text}`);
  for (const m of floatBases) console.log(`! ${m.text}`);
  for (const m of ctaLabelBlocks) console.log(`! ${m.text}`);
  for (const m of emptyCuts) console.log(`! ${m.text}`);
  for (const m of buriedCores) console.log(`! ${m.text}`);
  for (const m of painLingering) console.log(`! ${m.text}`);
  for (const m of flashedCards) console.log(`! ${m.text}`);
  for (const m of tinyCards) console.log(`! ${m.text}`);
  for (const m of coveredSky) console.log(`! ${m.text}`);
  for (const m of backTurned) console.log(`! ${m.text}`);
  for (const m of stageSlabs) console.log(`! ${m.text}`);
  for (const m of crowdedBeats) console.log(`! ${m.text}`);
  for (const m of textBlocked) console.log(`! ${m.text}`);
  for (const m of blinkingProps) console.log(`! ${m.text}`);
  for (const m of coplanarTops) console.log(`! ${m.text}`);
}
process.exit(moments.some((m) => m.kind === "into") || selfClashes.length || clashes.length || coplanar.length || labels.length || lines.length || offStage.length || oversized.length ? 1 : 0);
