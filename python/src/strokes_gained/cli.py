"""strokes-gained: the command line. Run with no arguments for help.

The output matches the JavaScript package's CLI line for line.
"""

from __future__ import annotations

import json
import re
import sys
from typing import List, Optional

from . import (
    BUCKETS, expected_strokes, hole, level_vs_scratch, parse_hole, parse_position, parse_vs, strokes_gained,
    tour_vs_scratch, vs_label,
)

HELP = """strokes-gained: expected strokes and strokes gained, from Mark Broadie's PGA Tour tables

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
that level's strokes per round are spread over a typical round's shots."""

CATEGORY_LABEL = {"offTee": "Off the tee", "approach": "Approach", "aroundGreen": "Around the green", "putting": "Putting"}
BUCKET_LABEL = {"longGame": "Long game", "shortGame": "Short game", "sand": "Sand", "putting": "Putting"}


def _signed(x: float) -> str:
    s = f"{abs(x):.2f}"
    return ("−" if x < 0 and float(s) != 0 else "+") + s


def _num(v: float) -> str:
    return str(int(v)) if float(v).is_integer() else str(v)


def _describe(p: dict) -> str:
    if p.get("feet") is not None:
        d = f"{_num(p['feet'])} ft"
    elif p.get("meters") is not None:
        d = f"{_num(p['meters'])} m"
    else:
        d = f"{_num(p['yards'])} y"
    return f"{d} {p['lie']}"


def _take_flag(args: List[str], name: str) -> Optional[str]:
    if name not in args:
        return None
    i = args.index(name)
    if i + 1 >= len(args):
        raise ValueError(f"{name} needs a value")
    value = args[i + 1]
    del args[i:i + 2]
    return value


def run(argv: List[str]) -> None:
    args = list(argv)
    as_json = "--json" in args
    if as_json:
        args.remove("--json")
    par_flag = _take_flag(args, "--par")
    par = 4 if par_flag is None else (int(par_flag) if re.fullmatch(r"\d+", par_flag) else -1)
    if not 3 <= par <= 6:
        raise ValueError(f"bad --par {par_flag}")
    vs_flag = _take_flag(args, "--vs")
    vs = "scratch" if vs_flag is None else (float(vs_flag) if re.fullmatch(r"-?\d+(\.\d+)?", vs_flag) else vs_flag)
    if isinstance(vs, float) and vs.is_integer():
        vs = int(vs)
    parse_vs(vs)
    command, rest = (args[0], args[1:]) if args else (None, [])

    def show(value: object, text: str) -> None:
        print(json.dumps(value, indent=2, ensure_ascii=False) if as_json else text)

    if command == "expected":
        position = parse_position(" ".join(rest))
        e = expected_strokes(position)
        return show({"position": position, "expected": e}, f"{e:.2f} strokes to hole out from {_describe(position)}")
    if command == "shot":
        if len(rest) != 2:
            raise ValueError('shot takes two positions: strokes-gained shot "150y fairway" "20ft green"')
        start = parse_position(rest[0])
        holed = re.fullmatch(r"(holed|in|holed out)", rest[1].strip(), re.IGNORECASE) is not None
        end = None if holed else parse_position(rest[1])
        penalty = (end or {}).get("penaltyStrokes", 0)
        sg = strokes_gained(start, end, holed=holed, penalty_strokes=penalty)
        to = "holed" if holed else _describe(end)  # type: ignore[arg-type]
        return show({"start": start, "end": end, "holed": holed, "penaltyStrokes": penalty, "strokesGained": sg},
                    f"{_signed(sg)} strokes gained: {_describe(start)} to {to}")
    if command == "hole":
        h = hole(parse_hole(" ".join(rest)), par=par, vs=vs)
        lines = []
        for i, s in enumerate(h["shots"]):
            pen = f"  (+{_num(s['penaltyStrokes'])} penalty)" if s["penaltyStrokes"] else ""
            lines.append(f"{i + 1:>2}. {_describe(s['start']):<16} {CATEGORY_LABEL[s['category']]:<17} {_signed(s['strokesGained'])}{pen}")
        played = {s["category"] for s in h["shots"]}
        cats = " · ".join(f"{CATEGORY_LABEL[c]} {_signed(v)}" for c, v in h["byCategory"].items() if c in played)
        against = f"{_num(h['strokes'])} on a par {par}: {_signed(h['total'])} against {vs_label(vs)}"
        if parse_vs(vs)["kind"] != "tour":
            against += f" ({_signed(h['totalTour'])} against the PGA Tour)"
        text = "\n".join(lines + ["", against, cats])
        return show(h, text)
    if command == "level":
        try:
            handicap = float(rest[0])
        except (IndexError, ValueError):
            raise ValueError("level takes a handicap: strokes-gained level 12") from None
        rows = [{"bucket": b, "vsScratch": level_vs_scratch(b, handicap), "tourVsScratch": tour_vs_scratch(b)} for b in BUCKETS]
        total = sum(r["vsScratch"] for r in rows)
        text = "\n".join(
            [f"A {_num(handicap)} handicap against scratch, per 18 holes:"]
            + [f"  {BUCKET_LABEL[r['bucket']]:<11} {_signed(r['vsScratch'])}" for r in rows]
            + [f"  {'Total':<11} {_signed(total)}", "",
               f"The average Tour player gains {sum(r['tourVsScratch'] for r in rows):.1f} a round on scratch."]
        )
        return show({"handicap": handicap, "perRound": rows, "total": total}, text)
    if command in (None, "help", "--help", "-h"):
        print(HELP)
        return None
    raise ValueError(f'unknown command "{command}" (try strokes-gained --help)')


def main() -> None:
    try:
        run(sys.argv[1:])
    except ValueError as err:
        print(f"strokes-gained: {err}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
