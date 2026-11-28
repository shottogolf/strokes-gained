// The package's own tests. Shotto's npm test imports this file too
// (server/test/strokes-gained-package.test.mjs), so it runs in both places.

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import {
  expectedStrokes, strokesGained, category, hole, round, levelVsScratch, tourVsScratch,
  playsLikeHandicap, parsePosition, parseHole, distanceYards, baseline,
  sgShift, baselineShift, parseVs, vsLabel, TYPICAL_ROUND,
} from '../src/index.mjs';

const DIR = path.dirname(fileURLToPath(import.meta.url));
const cases = JSON.parse(readFileSync(path.join(DIR, '../data/conformance.json'), 'utf8'));
const close = (a, b, msg) => assert.ok(Math.abs(a - b) < 1e-6, `${msg}: ${a} vs ${b}`);

test('conformance: expected strokes', () => {
  for (const c of cases.expected) close(expectedStrokes(c), c.expected, `${c.lie} ${c.yards ?? c.feet}`);
});

test('conformance: strokes gained per shot', () => {
  for (const c of cases.shots) close(strokesGained(c), c.strokesGained, `${c.start.lie} ${c.start.yards ?? c.start.feet}`);
});

test('conformance: categories', () => {
  for (const c of cases.categories) assert.equal(category(c.start, { par: c.par }), c.category);
});

test('conformance: levels against scratch and the Tour edge', () => {
  for (const c of cases.levels) close(levelVsScratch(c.bucket, c.handicap), c.vsScratch, `${c.bucket} ${c.handicap}`);
  for (const c of cases.tour) close(tourVsScratch(c.bucket), c.vsScratch, c.bucket);
});

test('conformance: plays-like handicap', () => {
  for (const c of cases.playsLike) {
    close(playsLikeHandicap(c.sgVsScratch, c.buckets, { extendingToTour: c.extendingToTour }), c.handicap, `${c.sgVsScratch}`);
  }
});

test('conformance: reading a Tour number against scratch or a handicap (the app\'s SGConversion.shift)', () => {
  assert.ok(cases.shifts.length > 50);
  for (const c of cases.shifts) close(sgShift(c.category, c.vs, c), c.shift, `${c.category} vs ${c.vs}`);
});

test('conformance: whole holes against each baseline', () => {
  for (const c of cases.holesVs) {
    const h = hole(c.positions, { par: c.par, vs: c.vs });
    h.shots.forEach((s, i) => close(s.strokesGained, c.strokesGained[i], `shot ${i + 1} vs ${c.vs}`));
    close(h.total, c.total, `total vs ${c.vs}`);
    for (const [k, v] of Object.entries(c.byCategory)) close(h.byCategory[k], v, `${k} vs ${c.vs}`);
  }
});

test('baselines: tour changes nothing, scratch and handicaps add in order', () => {
  const pos = parseHole('tee 410, fairway 150, green 20ft, green 3ft');
  const tour = hole(pos, { par: 4 });
  assert.equal(tour.vs, 'tour');
  tour.shots.forEach((s) => assert.equal(s.strokesGained, s.strokesGainedTour));
  const totals = ['scratch', 5, 15, 25].map((vs) => hole(pos, { par: 4, vs }).total);
  totals.reduce((prev, t) => { assert.ok(t > prev, 'a higher handicap is an easier baseline'); return t; }, tour.total);
  close(hole(pos, { vs: 0 }).total, hole(pos, { vs: 'scratch' }).total, 'handicap 0 is scratch');
  close(hole(pos, { vs: -3 }).total, hole(pos, { vs: 'scratch' }).total, 'a plus handicap reads as scratch');
  // Putting's per-hole adjustment is split across the hole's putts.
  const h = hole(pos, { vs: 'scratch' });
  const puttShift = h.shots.filter((s) => s.category === 'putting').reduce((a, s) => a + s.strokesGained - s.strokesGainedTour, 0);
  close(puttShift, baselineShift('putting', 'scratch'), 'one putted hole');
  assert.equal(TYPICAL_ROUND.offTee, 14);
});

test('parsing a baseline', () => {
  assert.deepEqual(parseVs('tour'), { kind: 'tour' });
  assert.deepEqual(parseVs('scratch'), { kind: 'scratch' });
  assert.deepEqual(parseVs(12.4), { kind: 'handicap', handicap: 12.4 });
  assert.deepEqual(parseVs('15'), { kind: 'handicap', handicap: 15 });
  assert.deepEqual(parseVs('handicap:8'), { kind: 'handicap', handicap: 8 });
  assert.throws(() => parseVs('pro'), /unknown baseline/);
  assert.equal(vsLabel('scratch'), 'a scratch golfer');
  assert.equal(vsLabel(15), 'a typical 15 handicap');
  assert.equal(vsLabel('tour'), 'the PGA Tour');
});

test('table points read back exactly', () => {
  const t = baseline.tour;
  t.gridYards.forEach((y, i) => {
    assert.equal(expectedStrokes({ lie: 'fairway', yards: y }), t.fairway[i]);
    assert.equal(expectedStrokes({ lie: 'sand', yards: y }), t.sand[i]);
  });
  t.puttFeet.forEach((f, i) => close(expectedStrokes({ lie: 'green', feet: f }), t.putt[i], `${f} ft`));
});

test('the baseline is frozen', () => {
  assert.throws(() => { baseline.tour = null; }, TypeError);
  assert.throws(() => { baseline.tour.fairway[0] = 9; }, TypeError);
});

test('units: yards, feet and meters', () => {
  assert.equal(distanceYards({ yards: 150 }), 150);
  assert.equal(distanceYards({ feet: 30 }), 10);
  close(distanceYards({ meters: 100 }), 109.36132983, 'meters');
  assert.throws(() => distanceYards({ yards: 1, feet: 3 }), /one of/);
  assert.throws(() => distanceYards({}), /one of/);
  assert.throws(() => expectedStrokes({ lie: 'cart path', yards: 100 }), /unknown lie/);
});

test('a hole adds up to the par-relative score against the Tour', () => {
  const h = hole(parseHole('tee 410, fairway 150, green 20ft, green 3ft'), { par: 4 });
  assert.equal(h.strokes, 4);
  assert.deepEqual(h.shots.map((s) => s.category), ['offTee', 'approach', 'putting', 'putting']);
  // The shots telescope: the total is E(tee) minus the strokes taken.
  close(h.total, expectedStrokes({ lie: 'tee', yards: 410 }) - 4, 'telescoping total');
  close(Object.values(h.byCategory).reduce((a, b) => a + b, 0), h.total, 'categories sum to the total');
});

test('a penalty counts against the shot that ended there', () => {
  const h = hole(parseHole('tee 180, fairway 60 +1, green 8ft'), { par: 3 });
  assert.equal(h.strokes, 4);
  assert.equal(h.shots[0].penaltyStrokes, 1);
  assert.equal(h.shots[0].category, 'approach', 'a par-3 tee shot is an approach');
  close(h.total, expectedStrokes({ lie: 'tee', yards: 180 }) - 4, 'telescoping total with a penalty');
});

test('a round adds up its holes', () => {
  const a = hole(parseHole('tee 410, fairway 150, green 20ft, green 3ft'));
  const b = hole(parseHole('tee 180, green 30ft, green 2ft'), { par: 3 });
  const r = round([a, b]);
  assert.equal(r.holes, 2);
  assert.equal(r.strokes, 7);
  close(r.total, a.total + b.total, 'round total');
});

test('parsing positions', () => {
  assert.deepEqual(parsePosition('150y fairway'), { lie: 'fairway', yards: 150 });
  assert.deepEqual(parsePosition('fairway 150'), { lie: 'fairway', yards: 150 });
  assert.deepEqual(parsePosition('20ft green'), { lie: 'green', feet: 20 });
  assert.deepEqual(parsePosition('green 20'), { lie: 'green', feet: 20 }, 'feet by default on the green');
  assert.deepEqual(parsePosition('Bunker 30 yards'), { lie: 'sand', yards: 30 });
  assert.deepEqual(parsePosition('140m rough'), { lie: 'rough', meters: 140 });
  assert.deepEqual(parsePosition('rough 95 +1'), { lie: 'rough', yards: 95, penaltyStrokes: 1 });
  assert.equal(parseHole('tee 400 -> fairway 120 then green 12ft').length, 3);
  assert.throws(() => parsePosition('somewhere'), /can't read/);
});

test('the CLI survives npm publish', () => {
  // npm 11's publish step silently drops a bin path written "./bin/...", which
  // would ship the package without its command (found publishing 0.1.0).
  const pkg = JSON.parse(readFileSync(path.join(DIR, '../package.json'), 'utf8'));
  assert.equal(pkg.bin['strokes-gained'], 'bin/strokes-gained.mjs');
});

test('the CLI', () => {
  const bin = path.join(DIR, '../bin/strokes-gained.mjs');
  const run = (...args) => execFileSync(process.execPath, [bin, ...args], { encoding: 'utf8' });
  assert.match(run('expected', '150y fairway'), /^2\.95 strokes to hole out from 150 y fairway/);
  assert.match(run('shot', '3ft green', 'holed'), /\+0\.04 strokes gained/);
  const h = JSON.parse(run('hole', 'tee 410, fairway 150, green 20ft, green 3ft', '--json'));
  assert.equal(h.strokes, 4);
  assert.match(run('level', '12'), /A 12 handicap against scratch/);
  assert.match(run('--help'), /Usage/);
  assert.throws(() => execFileSync(process.execPath, [bin, 'expected', 'nowhere'], { stdio: 'pipe' }));
});
