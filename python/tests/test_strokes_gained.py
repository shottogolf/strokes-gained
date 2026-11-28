"""The package's tests: standard library only (python -m unittest).

conformance.json is a copy of the cases the JavaScript package and Shotto's
Swift implementation also pass; tools/gen-sg-baseline.mjs keeps it current.
"""

import json
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "src")
sys.path.insert(0, SRC)

import strokes_gained as sg  # noqa: E402

with open(os.path.join(HERE, "conformance.json"), encoding="utf-8") as f:
    CASES = json.load(f)


class Conformance(unittest.TestCase):
    def close(self, a, b, msg):
        self.assertLess(abs(a - b), 1e-6, f"{msg}: {a} vs {b}")

    def test_expected_strokes(self):
        self.assertGreater(len(CASES["expected"]), 50)
        for c in CASES["expected"]:
            self.close(sg.expected_strokes(c), c["expected"], f"{c['lie']} {c.get('yards', c.get('feet'))}")

    def test_strokes_gained_per_shot(self):
        for c in CASES["shots"]:
            got = sg.strokes_gained(c["start"], c.get("end"), holed=c.get("holed", False),
                                    penalty_strokes=c.get("penaltyStrokes", 0))
            self.close(got, c["strokesGained"], c["start"]["lie"])

    def test_categories(self):
        for c in CASES["categories"]:
            self.assertEqual(sg.category(c["start"], par=c["par"]), c["category"])

    def test_levels(self):
        for c in CASES["levels"]:
            self.close(sg.level_vs_scratch(c["bucket"], c["handicap"]), c["vsScratch"], f"{c['bucket']} {c['handicap']}")
        for c in CASES["tour"]:
            self.close(sg.tour_vs_scratch(c["bucket"]), c["vsScratch"], c["bucket"])

    def test_plays_like(self):
        for c in CASES["playsLike"]:
            got = sg.plays_like_handicap(c["sgVsScratch"], c["buckets"], extending_to_tour=c["extendingToTour"])
            self.close(got, c["handicap"], str(c["sgVsScratch"]))


    def test_shifts_match_the_app(self):
        self.assertGreater(len(CASES["shifts"]), 50)
        for c in CASES["shifts"]:
            got = sg.sg_shift(c["category"], c["vs"], c["scoredPer18"], c["teeShare"], c["longCoverage"])
            self.close(got, c["shift"], f"{c['category']} vs {c['vs']}")

    def test_holes_against_each_baseline(self):
        for c in CASES["holesVs"]:
            h = sg.hole(c["positions"], par=c["par"], vs=c["vs"])
            for i, s in enumerate(h["shots"]):
                self.close(s["strokesGained"], c["strokesGained"][i], f"shot {i + 1} vs {c['vs']}")
            self.close(h["total"], c["total"], f"total vs {c['vs']}")


class Baselines(unittest.TestCase):
    def test_parse_and_label(self):
        self.assertEqual(sg.parse_vs("scratch"), {"kind": "scratch"})
        self.assertEqual(sg.parse_vs(12.4), {"kind": "handicap", "handicap": 12.4})
        self.assertEqual(sg.parse_vs("15"), {"kind": "handicap", "handicap": 15})
        with self.assertRaises(ValueError):
            sg.parse_vs("pro")
        self.assertEqual(sg.vs_label(15), "a typical 15 handicap")
        self.assertEqual(sg.vs_label("scratch"), "a scratch golfer")

    def test_tour_is_unchanged_and_handicaps_order(self):
        pos = sg.parse_hole("tee 410, fairway 150, green 20ft, green 3ft")
        t = sg.hole(pos)
        self.assertTrue(all(s["strokesGained"] == s["strokesGainedTour"] for s in t["shots"]))
        totals = [sg.hole(pos, vs=v)["total"] for v in ("scratch", 5, 15, 25)]
        self.assertEqual(totals, sorted(totals))
        self.assertAlmostEqual(sg.hole(pos, vs=0)["total"], sg.hole(pos, vs="scratch")["total"])


class Behaviour(unittest.TestCase):
    def test_table_points_read_back_exactly(self):
        t = sg.BASELINE["tour"]
        for y, e in zip(t["gridYards"], t["fairway"]):
            self.assertEqual(sg.expected_strokes({"lie": "fairway", "yards": y}), e)

    def test_tables_are_tuples(self):
        with self.assertRaises(TypeError):
            sg.BASELINE["tour"]["fairway"][0] = 9  # type: ignore[index]

    def test_units(self):
        self.assertEqual(sg.distance_yards({"yards": 150}), 150)
        self.assertEqual(sg.distance_yards({"feet": 30}), 10)
        self.assertAlmostEqual(sg.distance_yards({"meters": 100}), 109.36132983)
        self.assertEqual(sg.distance_yards({"yards": 150, "feet": float("nan")}), 150, "NaN is a missing cell")
        with self.assertRaises(ValueError):
            sg.distance_yards({"yards": 1, "feet": 3})
        with self.assertRaises(ValueError):
            sg.expected_strokes({"lie": "cart path", "yards": 100})

    def test_hole_telescopes(self):
        h = sg.hole(sg.parse_hole("tee 410, fairway 150, green 20ft, green 3ft"), par=4)
        self.assertEqual(h["strokes"], 4)
        self.assertEqual([s["category"] for s in h["shots"]], ["offTee", "approach", "putting", "putting"])
        self.assertAlmostEqual(h["total"], sg.expected_strokes({"lie": "tee", "yards": 410}) - 4)
        self.assertAlmostEqual(sum(h["byCategory"].values()), h["total"])

    def test_penalty(self):
        h = sg.hole(sg.parse_hole("tee 180, fairway 60 +1, green 8ft"), par=3)
        self.assertEqual(h["strokes"], 4)
        self.assertEqual(h["shots"][0]["category"], "approach")
        self.assertAlmostEqual(h["total"], sg.expected_strokes({"lie": "tee", "yards": 180}) - 4)

    def test_round(self):
        a = sg.hole(sg.parse_hole("tee 410, fairway 150, green 20ft, green 3ft"))
        b = sg.hole(sg.parse_hole("tee 180, green 30ft, green 2ft"), par=3)
        r = sg.round_total([a, b])
        self.assertEqual((r["holes"], r["strokes"]), (2, 7))
        self.assertAlmostEqual(r["total"], a["total"] + b["total"])

    def test_parsing(self):
        self.assertEqual(sg.parse_position("150y fairway"), {"lie": "fairway", "yards": 150})
        self.assertEqual(sg.parse_position("fairway 150"), {"lie": "fairway", "yards": 150})
        self.assertEqual(sg.parse_position("green 20"), {"lie": "green", "feet": 20})
        self.assertEqual(sg.parse_position("Bunker 30 yards"), {"lie": "sand", "yards": 30})
        self.assertEqual(sg.parse_position("140m rough"), {"lie": "rough", "meters": 140})
        self.assertEqual(sg.parse_position("rough 95 +1"), {"lie": "rough", "yards": 95, "penaltyStrokes": 1})
        self.assertEqual(len(sg.parse_hole("tee 400 -> fairway 120 then green 12ft")), 3)
        with self.assertRaises(ValueError):
            sg.parse_position("somewhere")

    def test_shots_table_groups_holes(self):
        rows = [
            {"hole": 1, "par": 4, "lie": "tee", "yards": 410},
            {"hole": 1, "par": 4, "lie": "fairway", "yards": 150},
            {"hole": 1, "par": 4, "lie": "green", "feet": 20},
            {"hole": 1, "par": 4, "lie": "green", "feet": 3},
            {"hole": 2, "par": 3, "lie": "tee", "yards": 180, "feet": float("nan")},
            {"hole": 2, "par": 3, "lie": "green", "feet": 30, "yards": float("nan")},
            {"hole": 2, "par": 3, "lie": "green", "feet": 2},
        ]
        out = sg.shots_table(rows)
        self.assertEqual(len(out), 7)
        self.assertEqual(out[4]["category"], "approach", "par 3 tee shot")
        h1 = sum(r["strokesGained"] for r in out[:4])
        self.assertAlmostEqual(h1, sg.expected_strokes({"lie": "tee", "yards": 410}) - 4)
        self.assertEqual(out[0]["hole"], 1, "keeps the row's own columns")

    def test_cli(self):
        env = dict(os.environ, PYTHONPATH=SRC)

        def run(*args):
            return subprocess.run([sys.executable, "-m", "strokes_gained.cli", *args], env=env,
                                  capture_output=True, text=True)

        self.assertTrue(run("expected", "150y fairway").stdout.startswith("2.95 strokes to hole out from 150 y fairway"))
        h = json.loads(run("hole", "tee 410, fairway 150, green 20ft, green 3ft", "--json").stdout)
        self.assertEqual(h["strokes"], 4)
        self.assertEqual(run("expected", "nowhere").returncode, 1)


class Metadata(unittest.TestCase):
    def test_project_url_labels_fit_pypi(self):
        # PyPI refuses an upload whose project URL label is over 32 characters
        # (found publishing 0.1.0).
        try:
            import tomllib
        except ImportError:  # Python 3.9 and 3.10
            self.skipTest("tomllib needs Python 3.11")
        with open(os.path.join(HERE, "..", "pyproject.toml"), "rb") as f:
            urls = tomllib.load(f)["project"]["urls"]
        for label in urls:
            self.assertLessEqual(len(label), 32, label)


@unittest.skipUnless(__import__("importlib").util.find_spec("pandas"), "pandas not installed")
class Pandas(unittest.TestCase):
    def test_add_strokes_gained(self):
        import pandas as pd
        from strokes_gained.pandas import add_strokes_gained
        df = pd.DataFrame([
            {"hole": 1, "par": 4, "lie": "tee", "yards": 410},
            {"hole": 1, "par": 4, "lie": "green", "feet": 3},
        ])
        out = add_strokes_gained(df)
        self.assertEqual(list(out["category"]), ["offTee", "putting"])
        self.assertNotIn("strokes_gained", df.columns, "the input is left alone")


if __name__ == "__main__":
    unittest.main()
