"""Recompute the public outcomes without any temporary campaign files."""

import tempfile
import unittest
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

from strength import responder_view as view
from strength.adventure import grid_policy as grid
from strength.adventure import responder_chamber as chamber
from strength.adventure import responder_report as report
from strength.adventure import responder_verify as v
from strength.adventure.chapter_trials import save


def data(name):
    return report.read(report.PUBLIC / name)


def decode(row):
    return {
        k: None if val == "" else int(val) if val.isdecimal() and len(val) < 12 else val
        for k, val in row.items()
    }


def matching(items, **where):
    return [r for r in items if all(r[k] == value for k, value in where.items())]


class Response(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meta = report.public()
        cls.raw = [decode(r) for r in data("executions.csv.gz")]
        cls.paired = data("paired.csv")
        cls.arrival = data("arrival.csv")
        cls.chamber = data("chamber.csv.gz")

    def test_release(self):
        self.assertFalse(self.meta["rankEligible"] or self.meta["scoresWritten"])
        self.assertEqual(self.meta["primary"], "square")
        self.assertTrue(all(not x["quarantined"] for x in self.meta["geometry"].values()))
        self.assertEqual(len(self.raw), 5022)
        self.assertEqual(sum(not r["called"] for r in self.raw), 702)
        self.assertEqual(len(list(report.groups(self.raw))), 20)

    def test_every_opening_keeps_one_vote(self):
        group = next(report.groups(self.raw))[2]
        for rows in group.values():
            self.assertEqual(len(rows), 4 if rows[0]["called"] else 1)
            self.assertEqual(report.choose(rows, "roll")[0]["face"], rows[0]["roll"])
            self.assertEqual(len(report.choose(rows, "mean")), len(rows))
        bad = [{"roll": 1, "face": i} for i in (1, 2, 3, 3)]
        with self.assertRaises(ValueError):
            report.choose(bad, "mean")
        with self.assertRaises(ValueError):
            report.choose(bad[:3], "roll")

    def test_residents_move_once(self):
        teams = defaultdict(dict)
        for r in self.raw:
            if not r["called"]:
                continue
            self.assertEqual(r["time"] + 12, r["due"])
            self.assertEqual(r["total"] + r["deficit"], r["face"])
            self.assertEqual(r["report"], r["surge"])
            departures = r["assignments"].split() if r["assignments"] else []
            self.assertEqual(len(departures), len(set(departures)))
            for zone in ("h6", "h7", "h8", "patrol"):
                field = zone + "Out" if zone != "patrol" else zone
                self.assertEqual(sum(v.SOURCE[t] == zone for t in departures), r[field])
            if r["reached"]:
                self.assertEqual(7 - r["h6Out"], r["defenders"])
            key = tuple(r[k] for k in ("option", "case", "side", "level", "seed", "grid", "face"))
            teams[key][r["arm"]] = r
        self.assertEqual(len(teams), 2160)
        for pair in teams.values():
            a, b = pair["local"], pair["fill"]
            self.assertEqual((a["patrol"], b["deficit"]), (0, 0))
            self.assertEqual(a["deficit"], b["patrol"])
            for k in ("roll", "h6Out", "h7Out", "h8Out", "time", "due", "lost", "slow", "driver"):
                self.assertEqual(a[k], b[k])
            if not b["patrol"]:
                self.assertEqual(
                    (a["delivered"], a["deaths"], a["outcome"]), (b["delivered"], b["deaths"], b["outcome"])
                )

    def test_no_arithmetic_credit(self):
        for r in self.raw:
            self.assertEqual(1, r["cargo"])
            self.assertTrue(0 < r["freightAt"] <= 48 * 3600)
            self.assertEqual(1, r["delivered"] + r["guideDead"] + r["open"])
            if r["delivered"]:
                self.assertEqual((1, 1, "delivered"), (r["rejoin"], r["reached"], r["outcome"]))
                self.assertTrue(r["freightAt"] < r["guideAt"] <= 72 * 3600)
        self.assertEqual(sum(r["extended"] for r in self.raw), 37)
        self.assertEqual(sum(r["addedDeaths"] for r in self.raw), 46)
        self.assertEqual(sum(r["sheltered"] or 0 for r in self.raw), 98)
        self.assertEqual(sum(r["withCover"] - r["delivered"] for r in self.raw if r["coverTest"]), 12)

    def test_reserve(self):
        arrivals = matching(self.arrival, arm="local", faceMode="mean", grid="square", level="0")
        for op, due, vacant in (
            ("join-call", "79", "0"),
            ("join-reserve", "98", "10"),
            ("join-avoid", "99", "20"),
        ):
            (a,) = matching(arrivals, option=op)
            self.assertEqual((a["n"], a["face"], a["total"], a["noPool"]), ("40", "100", due, vacant))
        for r in matching(self.raw, option="join-reserve", arm="fill"):
            self.assertEqual(r["patrolShots"], 0)
            if r["patrol"]:
                self.assertIn(r["seed"], (119221006, 148221013))
                self.assertEqual((r["slow"], r["side"], r["stop"]), (1, "ref", "down"))

    def test_not_observed_is_unsettled(self):
        for x in self.paired:
            n = int(x["n"])
            for arm in ("local_", "fill_"):
                gap = 25 * (F(x[arm + "deliveredFull"]) - F(x[arm + "deliveredRef"])) / n
                self.assertEqual(gap, F(x[arm + "gap"]))
                self.assertTrue(F(x[arm + "gapMin"]) <= gap <= F(x[arm + "gapMax"]))
            self.assertTrue(F(x["deltaMin"]) <= F(x["delta"]) <= F(x["deltaMax"]))
            if x["source"] == "all":
                self.assertEqual(int(x["roadN"]), 128 if x["level"] == "0" else 64)
                self.assertEqual(
                    F(x["roadDelta"]), 25 * (F(x["roadFull"]) - F(x["roadRef"])) / int(x["roadN"])
                )
        cells = matching(self.paired, source="all", level="1", faceMode="mean")
        self.assertEqual({x["roadDelta"] for x in cells}, {"0"})
        main = matching(cells, grid="square", option="join-reserve", case="scout")[0]
        self.assertEqual((main["n"], main["fullOnly"], main["refOnly"]), ("21", "24", "1"))
        self.assertEqual((main["local_openFull"], main["local_openRef"]), ("21", "21"))

    def test_only_replacement_changed_on_recorded_die(self):
        a, b = [
            matching(
                self.paired,
                source="all",
                option="report-call",
                grid="square",
                level="2",
                case="scout",
                faceMode=s,
            )[0]
            for s in ("roll", "mean")
        ]
        self.assertEqual(a["direction"], "ref-only-up")
        self.assertEqual(a["local_deliveredFull"], a["fill_deliveredFull"])
        self.assertGreater(F(a["delta"]), 0)
        self.assertLess(F(b["delta"]), 0)

    def test_room_only_comparisons_do_not_enter_main_results(self):
        d = self.chamber
        self.assertEqual(len(d), 506)
        self.assertEqual(sum(int(r["count"]) for r in d), 4440)
        c = Counter()
        live = {x["trace"] for x in self.raw}
        for a, b in zip(d[::2], d[1::2], strict=True):
            self.assertEqual((a["chamber"], b["chamber"]), grid.MODES)
            self.assertEqual(a["original"], b["original"])
            self.assertIn(a["original"], live)
            self.assertTrue({a["trace"], b["trace"]}.isdisjoint(live))
            self.assertEqual(a["entry"], b["entry"])
            c.update(k for k in ("deaths", "delivered") if a[k] != b[k])
        self.assertEqual(c, {"deaths": 100, "delivered": 29})
        event = {"action": "inner-move", "feet": 5, "budget": 30, "path": [[1, 1], [2, 2]]}
        with self.assertRaises(grid.RangeConflict):
            chamber.path_check("square", {(1, 1), (2, 2)}, [event])

    def test_rebuild(self):
        paired, changes, hist = report.compare(self.raw)
        with tempfile.TemporaryDirectory() as out:
            for name, rows in (
                ("paired", paired),
                ("changes", changes),
                ("history", hist),
                ("checks", report.supplementary(self.raw)),
                ("shared", report.common_grids(self.raw)),
                ("arrival", report.scene_totals(self.raw)),
            ):
                save(Path(out), name, rows)
                self.assertEqual(
                    (Path(out) / (name + ".csv")).read_bytes(), (report.PUBLIC / (name + ".csv")).read_bytes()
                )
        self.assertEqual(view.render(), view.PAGE.read_bytes())
