"""The public experiment should remain reconstructible without a local run cache."""

import unittest
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path
from tempfile import TemporaryDirectory

from strength import duty_view
from strength.adventure import duty_report as r
from strength.adventure import duty_totals as stats
from strength.adventure.chapter_trials import save


def rows(tab):
    f = r.PUBLIC / (tab + ".csv")
    if not f.exists():
        f = r.PUBLIC / (tab + ".csv.gz")
    return r.read_table(f)


def raw(tab):
    def sub(k, v):
        if not v:
            return None
        if v.isdecimal() and k not in ("trace", "basis", "withGear", "oldCarry"):
            return int(v)
        return v

    return [{k: sub(k, v) for k, v in x.items()} for x in rows(tab)]


def key(r):
    return r["arm"], r["side"], r["level"], r["grid"], r["seed"], r["face"]


class Duty(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.header = r.public()
        cls.visits = raw("visits")
        cls.items = raw("gear")
        cls.shore = raw("bank")
        cls.again = raw("reentry")

    def test_evidence(self):
        self.assertFalse(self.header["rankEligible"] or self.header["scoresWritten"])
        self.assertEqual(self.header["primary"], "square")
        self.assertFalse(any(v["quarantined"] for v in self.header["geometry"].values()))
        self.assertEqual(len(self.header["files"]), 12)
        self.assertTrue(
            {"villa", "castellan", "vault", "observed", "return", "wolves", "chase"}
            <= self.header["sources"].keys()
        )

    def test_no_automatic_visit(self):
        inputs = defaultdict(dict)
        for row in self.visits:
            case = inputs[key(row)]
            self.assertNotIn(row["policy"], case)
            case[row["policy"]] = row
            if row["effect"] == "none":
                self.assertEqual(row["count"], 0)
                self.assertIsNone(row["told"])
            if row["effect"] == "new-warning":
                self.assertEqual(row["first"], row["told"])
            if row["effect"] == "already-warned":
                self.assertLess(row["first"], row["told"])
        self.assertEqual(len(inputs), 800)
        for case in inputs.values():
            self.assertEqual(set(case), set(r.L.gate.CLOCKS))
            self.assertEqual(case["plain"]["effect"], "none")
            self.assertEqual(case["handover"]["normal"], int(case["handover"]["arm"] == "night"))
            for mode in ("quarter", "late", "carried"):
                x = case[mode]
                self.assertEqual(x["count"], int(x["face"] > 0))
                if not x["count"]:
                    continue
                self.assertEqual(x["due"] - x["issued"], 21600 if mode == "late" else 900)
                if x["effect"] == "contact-open":
                    self.assertIsNone(x["told"])
                    self.assertIsNone(x["hostage"])
                else:
                    self.assertEqual(x["told"] - x["inspected"], 78)

    def test_earliest_signal_is_unique(self):
        self.assertEqual(
            Counter(v["effect"] for v in self.visits if v["policy"] == "carried"),
            {"none": 763, "new-warning": 28, "already-warned": 9},
        )
        open0 = [v for v in self.visits if v["effect"] == "contact-open"]
        self.assertEqual(len(open0), 14)
        self.assertTrue(all(v["policy"] == "quarter" for v in open0))
        self.assertEqual(sum(v["cargo"] == 1 for v in open0), 13)
        for r0 in rows("summary"):
            for team in ("full", "ref"):
                self.assertEqual(256, sum(F(r0[team + "_" + k]) for k in ("village", "dead", "uncertain")))
            if r0["gap"]:
                self.assertEqual(F(r0["gap"]), F(r0["full_confirmed"]) - F(r0["ref_confirmed"]))
            else:
                self.assertGreater(F(r0["full_open"]) + F(r0["ref_open"]), 0)

    def test_independent_equipment(self):
        self.assertEqual(sum(i["second"] for i in self.items), 98)
        self.assertEqual(sum(i["hostage"] - i["oldHostage"] for i in self.items), 5)
        for x in self.items:
            self.assertEqual(x["extra"], 6 * x["second"])
            if not x["second"]:
                self.assertEqual(x["life"], x["oldLife"])
                self.assertEqual(x["reason"], x["oldReason"])
        moves = raw("moves")
        self.assertTrue(all(m["arrived"] and m["delay"] > 0 and m["wake"] >= m["arrived"] for m in moves))
        for m in moves:
            if m["relay"]:
                self.assertEqual(m["legs"], 2 * m["n"] - 1)
        batch = [m for m in moves if m["mode"] == "quarter"]
        self.assertEqual(len(batch), 14)
        self.assertTrue(all(m["reported"] > m["arrived"] for m in batch))
        self.assertEqual([m["delay"] for m in batch if m["relay"]], [228, 228])

    def test_no_reward_for_getting_out_of_sight(self):
        self.assertEqual(len({r["basis"] for r in self.shore}), 54)
        self.assertTrue(
            all(r["earlier"] <= r["deaths"] and r["confirmed"] >= r["complete"] for r in self.shore)
        )
        actual = [x for x in self.shore if x["stance"] == "relief" and x["edge"] == 24 and x["assist"]]
        self.assertEqual(
            (len(actual), sum(x["confirmed"] for x in actual), sum(x["complete"] for x in actual)),
            (54, 43, 31),
        )
        late = [x for x in self.shore if x["dutyEnd"] == 79200]
        self.assertEqual(len(late), 26)
        self.assertEqual(Counter(x["seed"] for x in late), {148221009: 16, 119221009: 10})
        for x in self.shore:
            self.assertTrue(x["stop"] >= x["rally"])
            if x["confirmed"]:
                self.assertIn(x["dutyEnd"], (72000, 79200))
                self.assertEqual(x["meeting"], 86400)
                self.assertEqual(x["joined"] + x["deaths"], 4)
            if x["stance"] == "post":
                self.assertEqual(x["close"], 0)

    def test_witness_must_reach_the_post(self):
        cases = defaultdict(dict)
        for x in self.again:
            cases[x["basis"], x["face"]][x["plan"]] = x
            self.assertTrue(x["entry"] >= x["back"] + 6000)
            self.assertEqual(
                x["report"] is not None, x["plan"] == "urgent" or x["plan"] == "relay" and x["guards"] >= 2
            )
            if x["report"]:
                self.assertEqual(x["report"] - x["departure"], 78)
                self.assertTrue(x["departure"] > x["witness"])
        for group in cases.values():
            self.assertEqual(set(group), {"stay", "relay", "urgent"})
            self.assertEqual(len({v["entry"] for v in group.values()}), 1)
            matched = group["stay" if group["relay"]["guards"] == 1 else "urgent"]
            self.assertEqual(group["relay"]["life"], matched["life"])

    def test_actual_trigger_and_survival(self):
        t = raw("missing")
        self.assertEqual(Counter(u["stop"] for u in t), {"down": 250, "limit": 4, "back": 54})
        fallen = [u for u in t if u["stop"] == "down"]
        self.assertEqual(sum(u["stable"] for u in fallen), 510)
        self.assertTrue(all(u["guards"] > 0 and u["stable"] == u["sight"] for u in fallen))
        self.assertEqual(sum(u["adjacent"] for u in fallen), 291)
        self.assertEqual(min(u["gap"] for u in fallen if u["stable"]), 67632)
        self.assertEqual({min(u["observed"] for u in fallen), max(u["observed"] for u in fallen)}, {7, 30})
        x = raw("cues")
        self.assertEqual(sum(u["result"] != u["prior"] for u in x if u["test"] == "sight"), 49)
        self.assertTrue(all(u["oldHostage"] == u["newHostage"] for u in x))

    def test_exposure_uses_all_starts_before_comparing_sides(self):
        risk = duty_view.exposed()
        self.assertEqual(len(risk), 8)
        for grid, expected in (
            ("square", ((10.75, 24.5, 0.25, 0.25, 1), (8, 19.25, 8.5, 3.5, 4))),
            ("alternating", ((7, 15, 2, 1.5, 2), (7, 14, 0, 0, 0))),
        ):
            for side, counts in zip(("full", "ref"), expected, strict=True):
                r0 = risk[f"1/{grid}/{side}"]
                self.assertEqual(
                    tuple(r0[k] for k in ("down", "stable", "adjacent", "threat", "seeds")), counts
                )

    def test_publish_again(self):
        sheets = stats.tables(self.items, self.visits)
        sheets["shore"] = stats.shore(self.shore)
        sheets["return"] = r.later.visit_totals(self.again)
        with TemporaryDirectory() as tmp:
            for name, table in sheets.items():
                save(Path(tmp), name, table)
                self.assertEqual(
                    (Path(tmp) / (name + ".csv")).read_bytes(),
                    (r.PUBLIC / (name + ".csv")).read_bytes(),
                    name,
                )
        self.assertEqual(duty_view.PAGE.read_bytes(), duty_view.render())
