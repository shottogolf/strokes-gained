"""Strokes gained for a pandas DataFrame of shots. Needs pandas installed
(``pip install "strokes-gained[pandas]"``); the rest of the package doesn't.
"""

from __future__ import annotations

from typing import Any

from . import shots_table


def add_strokes_gained(df: Any, hole: str = "hole", par: str = "par", vs: Any = "tour") -> Any:
    """Return a copy of ``df`` with ``expected``, ``category`` and
    ``strokes_gained`` columns, against ``vs`` (``"tour"``, ``"scratch"`` or a
    handicap index).

    One row per shot, in playing order. Columns: ``lie``; one of ``yards``,
    ``feet`` or ``meters`` per row (other distance columns may be empty);
    ``hole``, whose value groups a hole's shots (the last row of each hole
    was holed). Optional: ``par`` and ``penaltyStrokes``.

    Example::

        import pandas as pd
        from strokes_gained.pandas import add_strokes_gained

        shots = pd.DataFrame([
            {"hole": 1, "par": 4, "lie": "tee", "yards": 410},
            {"hole": 1, "par": 4, "lie": "fairway", "yards": 150},
            {"hole": 1, "par": 4, "lie": "green", "feet": 20},
            {"hole": 1, "par": 4, "lie": "green", "feet": 3},
        ])
        add_strokes_gained(shots).groupby("category")["strokes_gained"].sum()
    """
    import pandas as pd  # imported here so the package works without pandas

    rows = shots_table(df.to_dict("records"), hole_key=hole, par_key=par, vs=vs)
    out = df.copy()
    out["expected"] = [r["expected"] for r in rows]
    out["category"] = [r["category"] for r in rows]
    out["strokes_gained"] = pd.Series([r["strokesGained"] for r in rows], index=df.index)
    return out
