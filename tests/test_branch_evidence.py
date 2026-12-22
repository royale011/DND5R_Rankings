"""Consumer checks. Recompute the tables without any of the local run cache."""

import unittest
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path
from tempfile import TemporaryDirectory

from strength import branch_view as view
from strength.adventure import branch_formation as formation
from strength.adventure import branch_meter as meter
from strength.adventure import branch_report as r
from strength.adventure import branch_tables as agg
from strength.adventure import branch_validation as validation
from strength.adventure.chapter_trials import save
from strength.adventure.replay_csv import csv_bytes


class DayEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.info = r.public()
        cls.base = r.read("baseline")
        cls.trials = r.read("replays")
        cls.confirm = r.read("confirm")

    def test_grid_and_publication(self):
        self.assertFalse(self.info["scoresWritten"] or self.info["rankEligible"])
        self.assertEqual(self.info["primary"], "square")
        self.assertFalse(any(k["quarantined"] for k in self.info["geometry"].values()))
        self.assertEqual(len(self.base), 4789)
        self.assertEqual(len({agg.address(t) for t in self.base}), 4096)
        self.assertEqual(len(self.trials), 10062)
        self.assertEqual(len(self.confirm), 2486)

    def test_nodes_cannot_choose_successes(self):
        cells = agg.index(self.base + self.trials)
        dev = set(agg.plan.seeds(0, 16))
        agg.validate(cells, dev)
        for node in agg.SITES:
            self.assertTrue(any(k[1] == node for k in cells))
            victim = next(k for k in cells if k[1] == node and k[2] == 7)
            backup = cells.pop(victim)
            with self.assertRaisesRegex(ValueError, "unrun child"):
                agg.validate(cells, dev)
            cells[victim] = backup
        data = next(a for a in self.trials if a["site"] == "post" and a["rep"] == "7")
        other = cells[agg.address(data), "post", 7]
        f = int(data["face"])
        other[f] = other[f] | {"prefix": "different"}
        with self.assertRaisesRegex(ValueError, "history"):
            agg.validate(cells, dev)

    def test_no_loss_of_earlier_d4_weight(self):
        cells = agg.index(self.base + self.trials)
        cohort = agg.plan.seeds(0, 16)
        for l in (1, 2):
            for mode in agg.plan.GRIDS:
                old = agg.readings(cells, cohort, l, mode)
                for site in agg.SITES:
                    self.assertEqual(old, agg.readings(cells, cohort, l, mode, site, 1))
        cross = r.read("origins")
        self.assertEqual(len(cross), 167)
        self.assertTrue(all(x["before"] != x["forced"] for x in cross))

    def test_confirmation_uses_outside_openings_and_real_payments(self):
        dev = {int(t["seed"]) for t in self.trials}
        self.assertFalse(dev & {int(t["seed"]) for t in self.confirm})
        self.assertEqual(
            {(t["level"], t["site"]) for t in self.confirm}, {("2", "den")}
        )
        self.assertEqual(
            Counter(t["rep"] for t in self.confirm), {"0": 1243, "1": 1243}
        )
        for entry in r.read("followup"):
            self.assertEqual(int(entry["n"]), 448 if entry["group"] == "all" else 224)
            self.assertEqual(
                F(entry["confirmed"]) - F(entry["before"]), F(entry["net"])
            )
            self.assertLessEqual(
                int(entry["single"]) + int(entry["both"]), int(entry["n"])
            )
        for item in r.read("openings"):
            n = int(item["n"])

            def diff(name, item=item):
                return F(item["full_" + name]) - F(item["ref_" + name])

            self.assertEqual(
                75 * diff("cargo") + 25 * diff("hostage"), n * F(item["confirmed"])
            )
            self.assertLessEqual(float(item["csLow"]), float(F(item["low"])))
            self.assertGreaterEqual(float(item["csHigh"]), float(F(item["high"])))
            if (item["level"], item["grid"], item["group"]) == (
                "1",
                "square",
                "check448",
            ):
                self.assertEqual(
                    (diff("lost"), diff("cargo"), diff("hostage")), (-42, 29, 12)
                )
                self.assertEqual(item["goal2"], "repair")
                self.assertGreater(float(item["observedLow"]), 0)
                self.assertLess(F(item["low"]), 0)

    def test_reference_only_shifts_and_denominator(self):
        for t in r.read("effects"):
            n = 64 if t["group"] == "pilot" else 32
            for k, col in (("full", "own"), ("ref", "ref")):
                self.assertEqual(
                    75 * F(t[k + "_cargo"]) + 25 * F(t[k + "_hostage"]), F(t[col]) * n
                )
            self.assertEqual(F(t["own"]) - F(t["ref"]), F(t["net"]))
        self.assertEqual({t["copies"] for t in r.read("selection")}, {"1"})
        self.assertEqual(
            sum(
                t["direction"].startswith("opposite")
                for t in r.read("effects")
                if t["group"] != "pilot"
            ),
            13,
        )

    def test_cannot_lose_cargo_after_signing(self):
        ordinary = {(agg.address(x), x["face"]): x for x in self.base}
        before = 0
        for r0 in self.confirm:
            base = ordinary[agg.address(r0), r0["face"]]
            if base["signedAt"] and int(base["signedAt"]) < int(r0["at"]):
                before += 1
                self.assertEqual(r0["signedAt"], base["signedAt"])
        self.assertGreater(before, 0)

    def test_no_second_combat_or_discarded_opening(self):
        meta = formation.public()
        self.assertFalse(meta["rankEligible"] or meta["scoresWritten"])
        self.assertEqual(meta["primary"], "square")
        traces = formation.read_table(formation.PUBLIC / "routes.csv.gz")
        self.assertEqual(len(traces), 2703)
        self.assertFalse(any(int(q["enemy"]) for q in traces))
        groups = defaultdict(dict)
        for row in traces:
            self.assertGreater(int(row["gapSeconds"]), 3600)
            groups[row["old"]][row["strategy"]] = row
        self.assertEqual(len(groups), 901)
        for roles in groups.values():
            self.assertEqual(set(roles), set(formation.POLICIES))
            escort = roles["recovering-last"]
            self.assertEqual(escort["patient"], escort["last"])
        table, hist = formation.summary(self.base, traces)
        with TemporaryDirectory() as tmp:
            for name, vals in (("result", table), ("history", hist)):
                save(Path(tmp), name, vals)
                self.assertEqual(
                    (Path(tmp) / (name + ".csv")).read_bytes(),
                    (formation.PUBLIC / (name + ".csv")).read_bytes(),
                )

    def test_deterministic_reduction(self):
        final = agg.totals(self.base, self.trials)
        final["cost"] = meter.compare(r.read("meter"), self.base, final["pilots"])
        final["followup"] = validation.evaluate(self.base, self.confirm, final["cost"])
        final["history"] = validation.append_history(
            final["history"], final["followup"]
        )
        with TemporaryDirectory() as tmp:
            for name, table in final.items():
                save(Path(tmp), name, table, compress=name in r.COMPRESSED)
                self.assertEqual(
                    csv_bytes(r.csv(Path(tmp), name)),
                    csv_bytes(r.csv(r.PUBLIC, name)),
                    name,
                )
        self.assertEqual(view.PAGE.read_bytes(), view.render())
