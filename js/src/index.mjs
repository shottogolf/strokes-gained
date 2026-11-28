// strokes-gained: expected strokes to hole out, strokes gained per shot,
// hole and round, and what golfers at each handicap give away to scratch.
//
// The tables are Mark Broadie's (see data/baseline.json for the sources). This
// file is the maths over them, and it passes the same conformance cases
// (data/conformance.json) as Shotto's Swift implementation.

import baseline from './baseline.mjs';

export { baseline };

/** The lies the baseline knows. `bunker` is accepted as `sand`. */
export const LIES = Object.freeze(['tee', 'fairway', 'rough', 'sand', 'recovery', 'green']);

/** Strokes-gained categories, in the usual order. */
export const CATEGORIES = Object.freeze(['offTee', 'approach', 'aroundGreen', 'putting']);

/** Broadie's coarser parts of the game, where the handicap expectations live. */
export const BUCKETS = Object.freeze(['longGame', 'shortGame', 'sand', 'putting']);

const YARDS_PER_METER = 1.0936132983;
const T = baseline.tour;
const L = baseline.levels;

/** Linear interpolation over sorted `xs`, clamped at both ends. */
function interp(x, xs, ys) {
  if (x <= xs[0]) return ys[0];
  const last = xs.length - 1;
  if (x >= xs[last]) return ys[last];
  let i = 1;
  while (i < xs.length && xs[i] < x) i += 1;
  const t = (x - xs[i - 1]) / (xs[i] - xs[i - 1]);
  return ys[i - 1] + (ys[i] - ys[i - 1]) * t;
}

function normalizeLie(lie) {
  const l = String(lie ?? '').toLowerCase();
  if (l === 'bunker') return 'sand';
  if (!LIES.includes(l)) throw new TypeError(`unknown lie "${lie}" (expected one of ${LIES.join(', ')}, or bunker)`);
  return l;
}

/**
 * A position's distance in yards. Give exactly one of `yards`, `feet` or
 * `meters`.
 * @param {{yards?: number, feet?: number, meters?: number}} p
 */
export function distanceYards(p) {
  const given = ['yards', 'feet', 'meters'].filter((k) => p[k] != null);
  if (given.length !== 1) throw new TypeError('give one of yards, feet or meters');
  const v = Number(p[given[0]]);
  if (!Number.isFinite(v) || v < 0) throw new TypeError(`bad distance ${p[given[0]]}`);
  if (given[0] === 'feet') return v / 3;
  if (given[0] === 'meters') return v * YARDS_PER_METER;
  return v;
}

/**
 * PGA Tour expected strokes to hole out from a position.
 * @param {{lie: string, yards?: number, feet?: number, meters?: number}} position
 * @returns {number}
 */
export function expectedStrokes(position) {
  const lie = normalizeLie(position.lie);
  const d = distanceYards(position);
  switch (lie) {
    case 'fairway': return interp(d, T.gridYards, T.fairway);
    case 'rough': return interp(d, T.gridYards, T.rough);
    case 'sand': return interp(d, T.gridYards, T.sand);
    case 'recovery': return interp(d, T.gridYards, T.recovery);
    // The table has tee values from 100 yards; a shorter tee shot reads as fairway.
    case 'tee': return d < T.teeYards[0] ? interp(d, T.gridYards, T.fairway) : interp(d, T.teeYards, T.tee);
    case 'green': return interp(d * 3, T.puttFeet, T.putt);
  }
  throw new TypeError(`unknown lie ${lie}`);
}

/**
 * Strokes gained against the PGA Tour for one shot:
 * `E(start) - E(end) - 1 - penaltyStrokes`, where a holed shot ends at 0.
 * After a penalty, `end` is where the next shot is played from (the drop).
 * @param {{start: object, end?: object|null, holed?: boolean, penaltyStrokes?: number}} shot
 * @returns {number}
 */
export function strokesGained({ start, end = null, holed = false, penaltyStrokes = 0 }) {
  if (!holed && !end) throw new TypeError('a shot needs an end position unless it was holed');
  const eEnd = holed ? 0 : expectedStrokes(end);
  return expectedStrokes(start) - eEnd - (1 + penaltyStrokes);
}

/**
 * The category a shot counts in, from where it was played. A par-3 tee shot
 * is an approach; around the green is 30 yards and in, off the green.
 * @param {{lie: string, yards?: number, feet?: number, meters?: number}} start
 * @param {{par?: number, aroundGreenMaxYards?: number}} [opts]
 */
export function category(start, { par = 4, aroundGreenMaxYards = 30 } = {}) {
  const lie = normalizeLie(start.lie);
  if (lie === 'green') return 'putting';
  if (lie === 'tee' && (par ?? 4) >= 4) return 'offTee';
  return distanceYards(start) <= aroundGreenMaxYards ? 'aroundGreen' : 'approach';
}

function emptyByCategory() {
  return Object.fromEntries(CATEGORIES.map((c) => [c, 0]));
}

/**
 * Strokes gained for every shot on a hole. `positions` are where each shot
 * was played from, in order; the last one was holed. A position's
 * `penaltyStrokes` counts against the shot that ended there.
 * @param {Array<{lie: string, yards?: number, feet?: number, meters?: number, penaltyStrokes?: number}>} positions
 * @param {{par?: number}} [opts]
 */
export function hole(positions, { par = 4 } = {}) {
  if (!Array.isArray(positions) || positions.length === 0) throw new TypeError('a hole needs at least one shot');
  const shots = positions.map((start, i) => {
    const end = positions[i + 1] ?? null;
    const holed = end === null;
    const penaltyStrokes = end?.penaltyStrokes ?? 0;
    return {
      start,
      end,
      holed,
      penaltyStrokes,
      category: category(start, { par }),
      strokesGained: strokesGained({ start, end, holed, penaltyStrokes }),
    };
  });
  const byCategory = emptyByCategory();
  for (const s of shots) byCategory[s.category] += s.strokesGained;
  const total = shots.reduce((a, s) => a + s.strokesGained, 0);
  const strokes = shots.length + shots.reduce((a, s) => a + s.penaltyStrokes, 0);
  return { par, strokes, shots, byCategory, total };
}

/**
 * Add up holes from `hole()`. Totals are against the PGA Tour.
 * @param {Array<ReturnType<typeof hole>>} holes
 */
export function round(holes) {
  const byCategory = emptyByCategory();
  let total = 0;
  let strokes = 0;
  for (const h of holes) {
    for (const c of CATEGORIES) byCategory[c] += h.byCategory[c];
    total += h.total;
    strokes += h.strokes;
  }
  return { holes: holes.length, strokes, byCategory, total };
}

function checkBucket(bucket) {
  if (!BUCKETS.includes(bucket)) throw new TypeError(`unknown bucket "${bucket}" (expected one of ${BUCKETS.join(', ')})`);
}

/**
 * Strokes per 18-hole round a typical golfer of `handicap` gives away to a
 * scratch golfer in one part of the game (negative = behind scratch).
 * Handicaps below 0 read as scratch.
 */
export function levelVsScratch(bucket, handicap) {
  checkBucket(bucket);
  return interp(Math.max(0, handicap), L.handicaps, L.roundVsScratch[bucket]);
}

/**
 * Strokes per round the average PGA Tour player gains on scratch in one part
 * of the game. Add it to a round's strokes gained against the Tour to read
 * that round against scratch.
 */
export function tourVsScratch(bucket) {
  checkBucket(bucket);
  return L.tourRoundVsScratch[bucket];
}

/**
 * The handicap whose typical strokes against scratch, summed over `buckets`
 * (each scaled by its share), match `sgVsScratch`. Clamped to 0..30, or to
 * the Tour's level (about +5.4) with `extendingToTour`.
 * @param {number} sgVsScratch
 * @param {Array<{bucket: string, share?: number}>} buckets
 * @param {{extendingToTour?: boolean}} [opts]
 */
export function playsLikeHandicap(sgVsScratch, buckets, { extendingToTour = false } = {}) {
  for (const b of buckets) checkBucket(b.bucket);
  let anchors = L.handicaps.slice();
  let ys = anchors.map((_, i) => buckets.reduce((a, b) => a + L.roundVsScratch[b.bucket][i] * (b.share ?? 1), 0));
  if (extendingToTour) {
    const tourY = buckets.reduce((a, b) => a + L.tourRoundVsScratch[b.bucket] * (b.share ?? 1), 0);
    anchors = [L.tourEffectiveIndex, ...anchors];
    ys = [tourY, ...ys];
  }
  const first = ys[0];
  const last = ys[ys.length - 1];
  if (!(first > last)) return 0;
  if (sgVsScratch >= first) return anchors[0];
  if (sgVsScratch <= last) return anchors[anchors.length - 1];
  let i = 1;
  while (i < ys.length && ys[i] > sgVsScratch) i += 1;
  const t = (sgVsScratch - ys[i - 1]) / (ys[i] - ys[i - 1]);
  return anchors[i - 1] + (anchors[i] - anchors[i - 1]) * t;
}

/**
 * Parse a position like "150y fairway", "fairway 150", "20ft green",
 * "bunker 30 yards" or "140m rough". Yards by default, feet on the green.
 * A trailing "+1" (or "+2") is a penalty on the shot that ended there.
 * @param {string} text
 */
export function parsePosition(text) {
  const s = String(text).trim().toLowerCase();
  const pen = s.match(/\s*\+\s*(\d+)\s*$/);
  const body = pen ? s.slice(0, pen.index).trim() : s;
  const lieWord = '(tee|fairway|rough|sand|bunker|recovery|green)';
  const dist = '(\\d+(?:\\.\\d+)?)\\s*(y|yd|yds|yard|yards|ft|foot|feet|\'|m|meter|meters|metre|metres)?';
  const m = body.match(new RegExp(`^${dist}\\s+${lieWord}$`)) ?? body.match(new RegExp(`^${lieWord}\\s+${dist}$`));
  if (!m) throw new TypeError(`can't read position "${text}" (try "150y fairway" or "20ft green")`);
  const [num, unit, lie] = /^\d/.test(m[1]) ? [m[1], m[2], m[3]] : [m[2], m[3], m[1]];
  const value = Number(num);
  const u = unit ?? (lie === 'green' ? 'ft' : 'y');
  const position = { lie: normalizeLie(lie) };
  if (/^(ft|foot|feet|')$/.test(u)) position.feet = value;
  else if (/^m/.test(u)) position.meters = value;
  else position.yards = value;
  if (pen) position.penaltyStrokes = Number(pen[1]);
  return position;
}

/**
 * Parse a hole: positions separated by commas, "->" or "then", the last one
 * holed. "tee 410, fairway 150, green 20ft, green 3ft".
 * @param {string} text
 */
export function parseHole(text) {
  return String(text).split(/\s*(?:,|->|→|\bthen\b)\s*/i).filter(Boolean).map(parsePosition);
}
