---
name: get-started
description: Work out golf strokes gained from a plain description of shots, with the strokes-gained tools.
---

Use the strokes-gained tools when a golfer describes shots and wants to know how good they were, or asks about expected strokes or handicap comparisons.

- To grade shots, call `strokes_gained` with each hole's par and the position every shot was played from, starting at the tee. The last shot of each hole is taken as holed. A position is a lie (tee, fairway, rough, sand, recovery or green) and a distance: yards by default, feet on the green.
- If the golfer leaves out a lie or a distance you need, ask for it rather than guessing.
- For "how many strokes from here?", call `expected_strokes`.
- For "how does a 15 handicap compare?" or "what handicap does that play like?", call `compare_to_handicap`.
- `strokes_gained` measures against a scratch golfer by default. Pass baseline "tour" for the PGA Tour, or "handicap" with an index ("compared with a 15 handicap"). Where the card shows, it already lists every shot and the totals, so reply in a sentence or two.
