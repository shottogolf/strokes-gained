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
    "TYPICAL_ROUND",
    "parse_vs",
    "vs_label",
    "sg_shift",
    "baseline_shift",
    "level_vs_scratch",
    "tour_vs_scratch",
    "plays_like_handicap",
    "parse_position",
    "parse_hole",
    "shots_table",
]

__version__ = "0.2.0"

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


def hole(
    positions: Sequence[Position],
    par: int = 4,
    vs: Any = "tour",
    counts: Optional[Mapping[str, float]] = None,
) -> Dict[str, Any]:
    """Strokes gained for every shot on a hole. ``positions`` are where each
    shot was played from, in order; the last one was holed. A position's
    ``penaltyStrokes`` (or ``penalty_strokes``) counts against the shot that
    ended there.

    ``vs`` sets who it's measured against: ``"tour"`` (the default),
    ``"scratch"``, or a handicap index. Each shot's ``strokesGained`` is against
    ``vs`` and ``strokesGainedTour`` against the Tour. Against scratch or a
    handicap, a level's per-round strokes are spread over a round's shots in
    each category (``counts``, the typical round by default); putting's is per
    putted hole, split across the hole's putts."""
    if not positions:
        raise ValueError("a hole needs at least one shot")
    parse_vs(vs)
    shots = []
    for i, start in enumerate(positions):
        end = positions[i + 1] if i + 1 < len(positions) else None
        holed = end is None
        penalty = _penalty(end) if end is not None else 0
        sg = strokes_gained(start, end, holed=holed, penalty_strokes=penalty)
        shots.append({
            "start": start,
            "end": end,
            "holed": holed,
            "penaltyStrokes": penalty,
            "category": category(start, par=par),
            "strokesGained": sg,
            "strokesGainedTour": sg,
        })
    putts = sum(1 for s in shots if s["category"] == "putting")
    for s in shots:
        shift = baseline_shift(s["category"], vs, counts=counts)
        s["strokesGained"] = s["strokesGainedTour"] + (shift / putts if s["category"] == "putting" else shift)
    by_category = _empty_by_category()
    for s in shots:
        by_category[s["category"]] += s["strokesGained"]
    return {
        "par": par,
        "vs": vs,
        "strokes": len(shots) + sum(s["penaltyStrokes"] for s in shots),
        "shots": shots,
        "byCategory": by_category,
        "total": sum(s["strokesGained"] for s in shots),
        "totalTour": sum(s["strokesGainedTour"] for s in shots),
    }


def _penalty(position: Position) -> float:
    for key in ("penaltyStrokes", "penalty_strokes"):
        if _present(position.get(key)):
            return float(position[key])
    return 0.0


def round_total(holes: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
    """Add up holes from ``hole()``. Totals are against the holes' ``vs``."""
    by_category = _empty_by_category()
    total = 0.0
    total_tour = 0.0
    strokes = 0.0
    count = 0
    vs: Any = "tour"
    for h in holes:
        if count == 0:
            vs = h.get("vs", "tour")
        count += 1
        for c in CATEGORIES:
            by_category[c] += h["byCategory"][c]
        total += h["total"]
        total_tour += h.get("totalTour", h["total"])
        strokes += h["strokes"]
    return {"holes": count, "vs": vs, "strokes": strokes, "byCategory": by_category, "total": total, "totalTour": total_tour}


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


#: Shots per 18 holes in each category for a typical round (``BASELINE["typicalRound"]``).
TYPICAL_ROUND: Dict[str, float] = dict(BASELINE["typicalRound"])


def parse_vs(vs: Any = "tour") -> Dict[str, Any]:
    """Who strokes are measured against: ``"tour"``, ``"scratch"``, or a
    handicap index (a number or numeric string; below 0 reads as scratch)."""
    if vs in ("tour", "scratch"):
        return {"kind": vs}
    if isinstance(vs, bool) or vs is None or vs == "":
        raise ValueError(f'unknown baseline "{vs}" (expected tour, scratch or a handicap index)')
    try:
        h = float(vs) if isinstance(vs, (int, float)) else float(re.sub(r"^handicap:?", "", str(vs), flags=re.IGNORECASE).strip())
    except ValueError:
        raise ValueError(f'unknown baseline "{vs}" (expected tour, scratch or a handicap index)') from None
    if not math.isfinite(h):
        raise ValueError(f'unknown baseline "{vs}" (expected tour, scratch or a handicap index)')
    return {"kind": "handicap", "handicap": int(h) if h.is_integer() else h}


def vs_label(vs: Any = "tour") -> str:
    """"the PGA Tour", "a scratch golfer", "a typical 15 handicap"."""
    b = parse_vs(vs)
    if b["kind"] == "tour":
        return "the PGA Tour"
    if b["kind"] == "scratch":
        return "a scratch golfer"
    h = b["handicap"]
    return f"a typical {'+' + str(abs(h)) if h < 0 else h} handicap"


def _tour_gap(cat: str, tee_share: float) -> float:
    t = _L["tourRoundVsScratch"]
    if cat == "offTee":
        return t["longGame"] * tee_share
    if cat == "approach":
        return t["longGame"] * (1 - tee_share)
    if cat == "aroundGreen":
        return t["shortGame"] + t["sand"]
    if cat == "putting":
        return t["putting"]
    raise ValueError(f'unknown category "{cat}"')


def _level_expectation(cat: str, handicap: float, tee_share: float) -> float:
    h = max(0.0, handicap)
    long = level_vs_scratch("longGame", h)
    if cat == "offTee":
        return long * tee_share
    if cat == "approach":
        return long * (1 - tee_share)
    if cat == "aroundGreen":
        return level_vs_scratch("shortGame", h) + level_vs_scratch("sand", h)
    if cat == "putting":
        return level_vs_scratch("putting", h)
    raise ValueError(f'unknown category "{cat}"')


def sg_shift(
    cat: str,
    vs: Any,
    scored_per_18: Mapping[str, float],
    tee_share: float,
    long_coverage: float = 1.0,
) -> float:
    """What to add to a Tour strokes-gained number in ``cat`` to read it
    against ``vs``: a level's per-round strokes spread over the strokes played
    in that category per 18 holes (per putted hole for putting). Mirrors
    ``SGConversion.shift`` in Shotto's app."""
    b = parse_vs(vs)
    if b["kind"] == "tour":
        return 0.0
    n = scored_per_18.get(cat, 0)
    if not n > 0:
        return 0.0
    per_round = _tour_gap(cat, tee_share)
    if b["kind"] == "handicap":
        per_round -= _level_expectation(cat, b["handicap"], tee_share)
    return per_round * (1 if cat == "putting" else long_coverage) / n


def baseline_shift(cat: str, vs: Any = "scratch", counts: Optional[Mapping[str, float]] = None) -> float:
    """``sg_shift`` with a round's shot counts (the typical round unless you
    pass a golfer's own ``counts``, shots per 18 holes by category)."""
    c = counts or TYPICAL_ROUND
    tee_share = c["offTee"] / (c["offTee"] + c["approach"])
    return sg_shift(cat, vs, c, tee_share, 1.0)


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
    vs: Any = "tour",
) -> List[Dict[str, Any]]:
    """Strokes gained for a table of shots, one row per shot in playing order.

    Each row has a ``lie`` and one of ``yards``, ``feet`` or ``meters``, plus
    ``hole_key`` (rows with the same value are one hole; the last row of each
    hole was holed). Optional: ``par_key`` and ``penaltyStrokes``. Returns the
    rows with ``expected``, ``category`` and ``strokesGained`` (against ``vs``:
    ``"tour"``, ``"scratch"`` or a handicap index) added. For a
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
        h = hole(group, par=int(par) if _present(par) else 4, vs=vs)
        for row, shot in zip(group, h["shots"]):
            out.append({
                **row,
                "expected": expected_strokes(row),
                "category": shot["category"],
                "strokesGained": shot["strokesGained"],
            })
        i = j + 1
    return out
