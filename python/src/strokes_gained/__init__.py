"""strokes-gained: expected strokes to hole out, strokes gained per shot, hole
and round, and what golfers at each handicap give away to scratch.

The tables are Mark Broadie's (see ``BASELINE["sources"]``). This module is
the maths over them, and it passes the same conformance cases as the
JavaScript package and Shotto's Swift implementation.
"""

from __future__ import annotations

import math
import re
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence

from ._baseline import BASELINE

__all__ = [
    "BASELINE",
    "LIES",
    "CATEGORIES",
    "BUCKETS",
    "distance_yards",
    "expected_strokes",
    "strokes_gained",
    "category",
    "hole",
    "round_total",
    "level_vs_scratch",
    "tour_vs_scratch",
    "plays_like_handicap",
    "parse_position",
    "parse_hole",
    "shots_table",
]

__version__ = "0.1.0"

#: The lies the baseline knows. ``bunker`` is accepted as ``sand``.
LIES = ("tee", "fairway", "rough", "sand", "recovery", "green")
#: Strokes-gained categories, in the usual order.
CATEGORIES = ("offTee", "approach", "aroundGreen", "putting")
#: Broadie's coarser parts of the game, where the handicap expectations live.
BUCKETS = ("longGame", "shortGame", "sand", "putting")

Position = Mapping[str, Any]

_YARDS_PER_METER = 1.0936132983
_T = BASELINE["tour"]
_L = BASELINE["levels"]


def _interp(x: float, xs: Sequence[float], ys: Sequence[float]) -> float:
    """Linear interpolation over sorted ``xs``, clamped at both ends."""
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    i = 1
    while i < len(xs) and xs[i] < x:
        i += 1
    t = (x - xs[i - 1]) / (xs[i] - xs[i - 1])
    return ys[i - 1] + (ys[i] - ys[i - 1]) * t


def _lie(lie: Any) -> str:
    value = str(lie if lie is not None else "").lower()
    if value == "bunker":
        return "sand"
    if value not in LIES:
        raise ValueError(f'unknown lie "{lie}" (expected one of {", ".join(LIES)}, or bunker)')
    return value


def _present(value: Any) -> bool:
    """Set, and not a pandas-style NaN for a missing cell."""
    return value is not None and not (isinstance(value, float) and math.isnan(value))


def distance_yards(position: Position) -> float:
    """A position's distance in yards. Give exactly one of ``yards``, ``feet`` or ``meters``."""
    given = [k for k in ("yards", "feet", "meters") if _present(position.get(k))]
    if len(given) != 1:
        raise ValueError("give one of yards, feet or meters")
    value = float(position[given[0]])
    if not math.isfinite(value) or value < 0:
        raise ValueError(f"bad distance {position[given[0]]}")
    if given[0] == "feet":
        return value / 3
    if given[0] == "meters":
        return value * _YARDS_PER_METER
    return value


def expected_strokes(position: Position) -> float:
    """PGA Tour expected strokes to hole out from a position, e.g.
    ``expected_strokes({"lie": "fairway", "yards": 150})``."""
    lie = _lie(position.get("lie"))
    d = distance_yards(position)
    if lie == "green":
        return _interp(d * 3, _T["puttFeet"], _T["putt"])
    if lie == "tee":
        # The table has tee values from 100 yards; a shorter tee shot reads as fairway.
        if d < _T["teeYards"][0]:
            return _interp(d, _T["gridYards"], _T["fairway"])
        return _interp(d, _T["teeYards"], _T["tee"])
    return _interp(d, _T["gridYards"], _T[lie])


def strokes_gained(
    start: Position,
    end: Optional[Position] = None,
    holed: bool = False,
    penalty_strokes: float = 0,
) -> float:
    """Strokes gained against the PGA Tour for one shot:
    ``E(start) - E(end) - 1 - penalty_strokes``, where a holed shot ends at 0.
    After a penalty, ``end`` is where the next shot is played from (the drop)."""
    if not holed and end is None:
        raise ValueError("a shot needs an end position unless it was holed")
    e_end = 0.0 if holed else expected_strokes(end)  # type: ignore[arg-type]
    return expected_strokes(start) - e_end - (1 + penalty_strokes)


def category(start: Position, par: Optional[int] = 4, around_green_max_yards: float = 30) -> str:
    """The category a shot counts in. A par-3 tee shot is an approach; around
    the green is 30 yards and in, off the green."""
    lie = _lie(start.get("lie"))
    if lie == "green":
        return "putting"
    if lie == "tee" and (par if par is not None else 4) >= 4:
        return "offTee"
    return "aroundGreen" if distance_yards(start) <= around_green_max_yards else "approach"


def _empty_by_category() -> Dict[str, float]:
    return {c: 0.0 for c in CATEGORIES}


def hole(positions: Sequence[Position], par: int = 4) -> Dict[str, Any]:
    """Strokes gained for every shot on a hole. ``positions`` are where each
    shot was played from, in order; the last one was holed. A position's
    ``penaltyStrokes`` (or ``penalty_strokes``) counts against the shot that
    ended there."""
    if not positions:
        raise ValueError("a hole needs at least one shot")
    shots = []
    for i, start in enumerate(positions):
        end = positions[i + 1] if i + 1 < len(positions) else None
        holed = end is None
        penalty = _penalty(end) if end is not None else 0
        shots.append({
            "start": start,
            "end": end,
            "holed": holed,
            "penaltyStrokes": penalty,
            "category": category(start, par=par),
            "strokesGained": strokes_gained(start, end, holed=holed, penalty_strokes=penalty),
        })
    by_category = _empty_by_category()
    for s in shots:
        by_category[s["category"]] += s["strokesGained"]
    return {
        "par": par,
        "strokes": len(shots) + sum(s["penaltyStrokes"] for s in shots),
        "shots": shots,
        "byCategory": by_category,
        "total": sum(s["strokesGained"] for s in shots),
    }


def _penalty(position: Position) -> float:
    for key in ("penaltyStrokes", "penalty_strokes"):
        if _present(position.get(key)):
            return float(position[key])
    return 0.0


def round_total(holes: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
    """Add up holes from ``hole()``. Totals are against the PGA Tour."""
    by_category = _empty_by_category()
    total = 0.0
    strokes = 0.0
    count = 0
    for h in holes:
        count += 1
        for c in CATEGORIES:
            by_category[c] += h["byCategory"][c]
        total += h["total"]
        strokes += h["strokes"]
    return {"holes": count, "strokes": strokes, "byCategory": by_category, "total": total}


def _check_bucket(bucket: str) -> None:
    if bucket not in BUCKETS:
        raise ValueError(f'unknown bucket "{bucket}" (expected one of {", ".join(BUCKETS)})')


def level_vs_scratch(bucket: str, handicap: float) -> float:
    """Strokes per 18-hole round a typical golfer of ``handicap`` gives away to
    a scratch golfer in one part of the game (negative = behind scratch).
    Handicaps below 0 read as scratch."""
    _check_bucket(bucket)
    return _interp(max(0.0, handicap), _L["handicaps"], _L["roundVsScratch"][bucket])


def tour_vs_scratch(bucket: str) -> float:
    """Strokes per round the average PGA Tour player gains on scratch in one
    part of the game. Add it to a round's strokes gained against the Tour to
    read that round against scratch."""
    _check_bucket(bucket)
    return _L["tourRoundVsScratch"][bucket]


def plays_like_handicap(
    sg_vs_scratch: float,
    buckets: Sequence[Mapping[str, Any]],
    extending_to_tour: bool = False,
) -> float:
    """The handicap whose typical strokes against scratch, summed over
    ``buckets`` (each ``{"bucket": ..., "share": ...}``, share defaulting to
    1), match ``sg_vs_scratch``. Clamped to 0..30, or to the Tour's level
    (about +5.4) with ``extending_to_tour``."""
    for b in buckets:
        _check_bucket(b["bucket"])

    def share(b: Mapping[str, Any]) -> float:
        return b["share"] if b.get("share") is not None else 1

    anchors: List[float] = list(_L["handicaps"])
    ys = [sum(_L["roundVsScratch"][b["bucket"]][i] * share(b) for b in buckets) for i in range(len(anchors))]
    if extending_to_tour:
        anchors = [_L["tourEffectiveIndex"]] + anchors
        ys = [sum(_L["tourRoundVsScratch"][b["bucket"]] * share(b) for b in buckets)] + ys
    first, last = ys[0], ys[-1]
    if not first > last:
        return 0.0
    if sg_vs_scratch >= first:
        return anchors[0]
    if sg_vs_scratch <= last:
        return anchors[-1]
    i = 1
    while i < len(ys) and ys[i] > sg_vs_scratch:
        i += 1
    t = (sg_vs_scratch - ys[i - 1]) / (ys[i] - ys[i - 1])
    return anchors[i - 1] + (anchors[i] - anchors[i - 1]) * t


_LIE_WORD = r"(tee|fairway|rough|sand|bunker|recovery|green)"
_DIST = r"(\d+(?:\.\d+)?)\s*(y|yd|yds|yard|yards|ft|foot|feet|'|m|meter|meters|metre|metres)?"
_DIST_FIRST = re.compile(rf"^{_DIST}\s+{_LIE_WORD}$")
_LIE_FIRST = re.compile(rf"^{_LIE_WORD}\s+{_DIST}$")
_PENALTY = re.compile(r"\s*\+\s*(\d+)\s*$")
_SPLIT = re.compile(r"\s*(?:,|->|→|\bthen\b)\s*", re.IGNORECASE)


def parse_position(text: str) -> Dict[str, Any]:
    """Parse a position like "150y fairway", "fairway 150", "20ft green",
    "bunker 30 yards" or "140m rough". Yards by default, feet on the green.
    A trailing "+1" is a penalty on the shot that ended there."""
    s = str(text).strip().lower()
    pen = _PENALTY.search(s)
    body = s[: pen.start()].strip() if pen else s
    m = _DIST_FIRST.match(body)
    if m:
        num, unit, lie = m.group(1), m.group(2), m.group(3)
    else:
        m = _LIE_FIRST.match(body)
        if not m:
            raise ValueError(f'can\'t read position "{text}" (try "150y fairway" or "20ft green")')
        lie, num, unit = m.group(1), m.group(2), m.group(3)
    value = float(num)
    value = int(value) if value.is_integer() else value
    u = unit or ("ft" if lie == "green" else "y")
    position: Dict[str, Any] = {"lie": _lie(lie)}
    if u in ("ft", "foot", "feet", "'"):
        position["feet"] = value
    elif u.startswith("m"):
        position["meters"] = value
    else:
        position["yards"] = value
    if pen:
        position["penaltyStrokes"] = int(pen.group(1))
    return position


def parse_hole(text: str) -> List[Dict[str, Any]]:
    """Parse a hole: positions separated by commas, "->" or "then", the last
    one holed. "tee 410, fairway 150, green 20ft, green 3ft"."""
    return [parse_position(p) for p in _SPLIT.split(str(text)) if p]


def shots_table(
    rows: Iterable[Mapping[str, Any]],
    hole_key: str = "hole",
    par_key: str = "par",
) -> List[Dict[str, Any]]:
    """Strokes gained for a table of shots, one row per shot in playing order.

    Each row has a ``lie`` and one of ``yards``, ``feet`` or ``meters``, plus
    ``hole_key`` (rows with the same value are one hole; the last row of each
    hole was holed). Optional: ``par_key`` and ``penaltyStrokes``. Returns the
    rows with ``expected``, ``category`` and ``strokesGained`` added. For a
    pandas DataFrame: ``pd.DataFrame(shots_table(df.to_dict("records")))``,
    or use ``strokes_gained.pandas.add_strokes_gained(df)``.
    """
    rows = [dict(r) for r in rows]
    out: List[Dict[str, Any]] = []
    i = 0
    while i < len(rows):
        j = i
        while j + 1 < len(rows) and rows[j + 1].get(hole_key) == rows[i].get(hole_key):
            j += 1
        group = rows[i:j + 1]
        par = group[0].get(par_key)
        h = hole(group, par=int(par) if _present(par) else 4)
        for row, shot in zip(group, h["shots"]):
            out.append({
                **row,
                "expected": expected_strokes(row),
                "category": shot["category"],
                "strokesGained": shot["strokesGained"],
            })
        i = j + 1
    return out
