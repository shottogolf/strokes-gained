---
name: get-started
description: Work out golf strokes gained from a plain description of shots, with the strokes-gained tools.
---

Use the strokes-gained tools when a golfer describes shots and wants to know how good they were, or asks about expected strokes or handicap comparisons.

- To grade shots, call `strokes_gained` with each hole's par and the position every shot was played from, starting at the tee. The last shot of each hole is taken as holed. A position is a lie (tee, fairway, rough, sand, recovery or green) and a distance: yards by default, feet on the green.
- If the golfer leaves out a lie or a distance you need, ask for it rather than guessing.
- For "how many strokes from here?", call `expected_strokes`.
- For "how does a 15 handicap compare?" or "what handicap does that play like?", call `compare_to_handicap`.
- Strokes gained is against the average PGA Tour player, so most amateurs are negative. When that matters, use `compare_to_handicap` for a fairer comparison.
