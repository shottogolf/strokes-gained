#!/usr/bin/env node
// strokes-gained: the command line. Run with no arguments for help.

import {
  expectedStrokes, strokesGained, hole, levelVsScratch, tourVsScratch, parsePosition, parseHole, BUCKETS,
  parseVs, vsLabel,
} from '../src/index.mjs';

const HELP = `strokes-gained: expected strokes and strokes gained, from Mark Broadie's PGA Tour tables

Usage
  strokes-gained expected <position>             expected strokes to hole out
  strokes-gained shot <from> <to | holed>        strokes gained for one shot, against the Tour
  strokes-gained hole "<pos>, <pos>, ..." [--par N] [--vs X]
                                                 every shot on a hole; the last one is holed
  strokes-gained level <handicap>                what a golfer of that handicap gives away to scratch

Positions
  "150y fairway", "fairway 150", "20ft green", "bunker 30 yards", "140m rough"
  Lies: tee, fairway, rough, sand (or bunker), recovery, green.
  Yards unless you say otherwise; feet on the green. A trailing "+1" is a
  penalty stroke on the shot that ended there.

Options
  --json    print JSON
  --par N   the hole's par (default 4; a par-3 tee shot counts as an approach)
  --vs X    who a hole is measured against: scratch (default), tour, or a
            handicap index such as 15

Examples
  strokes-gained expected "150y fairway"
  strokes-gained shot "150y fairway" "20ft green"
  strokes-gained hole "tee 410, fairway 150, green 20ft, green 3ft" --par 4
  strokes-gained hole "tee 410, fairway 150, green 20ft, green 3ft" --vs 15
  strokes-gained level 12

The tables are the average PGA Tour player's. Against scratch or a handicap,
that level's strokes per round are spread over a typical round's shots.`;

const CATEGORY_LABEL = { offTee: 'Off the tee', approach: 'Approach', aroundGreen: 'Around the green', putting: 'Putting' };
const BUCKET_LABEL = { longGame: 'Long game', shortGame: 'Short game', sand: 'Sand', putting: 'Putting' };

const signed = (x) => {
  const s = Math.abs(x).toFixed(2);
  return `${x < 0 && Number(s) !== 0 ? '−' : '+'}${s}`;
};
const describe = (p) => (p.feet != null ? `${p.feet} ft` : p.meters != null ? `${p.meters} m` : `${p.yards} y`) + ` ${p.lie}`;

function takeFlag(args, name) {
  const i = args.indexOf(name);
  if (i === -1) return undefined;
  const [, value] = args.splice(i, 2);
  return value;
}

function run(argv) {
  const args = argv.slice();
  const json = args.includes('--json');
  if (json) args.splice(args.indexOf('--json'), 1);
  const parFlag = takeFlag(args, '--par');
  const par = parFlag === undefined ? 4 : Number(parFlag);
  const vsFlag = takeFlag(args, '--vs');
  const vs = vsFlag === undefined ? 'scratch' : (/^-?\d+(\.\d+)?$/.test(vsFlag) ? Number(vsFlag) : vsFlag);
  parseVs(vs);
  if (!Number.isInteger(par) || par < 3 || par > 6) throw new TypeError(`bad --par ${parFlag}`);
  const [command, ...rest] = args;
  const print = (value, text) => console.log(json ? JSON.stringify(value, null, 2) : text);

  switch (command) {
    case 'expected': {
      const position = parsePosition(rest.join(' '));
      const e = expectedStrokes(position);
      return print({ position, expected: e }, `${e.toFixed(2)} strokes to hole out from ${describe(position)}`);
    }
    case 'shot': {
      if (rest.length !== 2) throw new TypeError('shot takes two positions: strokes-gained shot "150y fairway" "20ft green"');
      const start = parsePosition(rest[0]);
      const holed = /^(holed|in|holed out)$/i.test(rest[1].trim());
      const end = holed ? null : parsePosition(rest[1]);
      const penaltyStrokes = end?.penaltyStrokes ?? 0;
      const sg = strokesGained({ start, end, holed, penaltyStrokes });
      const to = holed ? 'holed' : describe(end);
      return print({ start, end, holed, penaltyStrokes, strokesGained: sg }, `${signed(sg)} strokes gained: ${describe(start)} to ${to}`);
    }
    case 'hole': {
      const h = hole(parseHole(rest.join(' ')), { par, vs });
      const lines = h.shots.map((s, i) =>
        `${String(i + 1).padStart(2)}. ${describe(s.start).padEnd(16)} ${CATEGORY_LABEL[s.category].padEnd(17)} ${signed(s.strokesGained)}${s.penaltyStrokes ? `  (+${s.penaltyStrokes} penalty)` : ''}`);
      const cats = Object.entries(h.byCategory).filter(([c]) => h.shots.some((s) => s.category === c))
        .map(([c, v]) => `${CATEGORY_LABEL[c]} ${signed(v)}`);
      const against = `${h.strokes} on a par ${par}: ${signed(h.total)} against ${vsLabel(vs)}`
        + (parseVs(vs).kind === 'tour' ? '' : ` (${signed(h.totalTour)} against the PGA Tour)`);
      return print(h, [...lines, '', against, cats.join(' · ')].join('\n'));
    }
    case 'level': {
      const handicap = Number(rest[0]);
      if (!Number.isFinite(handicap)) throw new TypeError('level takes a handicap: strokes-gained level 12');
      const rows = BUCKETS.map((b) => ({ bucket: b, vsScratch: levelVsScratch(b, handicap), tourVsScratch: tourVsScratch(b) }));
      const total = rows.reduce((a, r) => a + r.vsScratch, 0);
      const text = [
        `A ${handicap} handicap against scratch, per 18 holes:`,
        ...rows.map((r) => `  ${BUCKET_LABEL[r.bucket].padEnd(11)} ${signed(r.vsScratch)}`),
        `  ${'Total'.padEnd(11)} ${signed(total)}`,
        '',
        `The average Tour player gains ${rows.reduce((a, r) => a + r.tourVsScratch, 0).toFixed(1)} a round on scratch.`,
      ].join('\n');
      return print({ handicap, perRound: rows, total }, text);
    }
    case undefined:
    case 'help':
    case '--help':
    case '-h':
      return console.log(HELP);
    default:
      throw new TypeError(`unknown command "${command}" (try strokes-gained --help)`);
  }
}

try {
  run(process.argv.slice(2));
} catch (err) {
  console.error(`strokes-gained: ${err.message}`);
  process.exit(1);
}
