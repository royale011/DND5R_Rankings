import unittest
from collections import Counter
from fractions import Fraction as F

from strength import junction_view as page
from strength.adventure import grid_policy as grid
from strength.adventure import junction_post as gate
from strength.adventure import junction_report as rep
from strength.adventure import junction_runs as stage
from strength.adventure.chain_catalog import read


class DecisionTest(unittest.TestCase):
    def test_confession_not_current_injury(self):
        sections = stage.sources()
        self.assertNotEqual(sections["intel"], sections["threat"])
        self.assertEqual(read("conditionsdiseases.json", "/condition/25")["name"], "Restrained")
        self.assertEqual(stage.report.public()["rankEligible"], False)

    def test_lost_encounter_not_given_a_new_path(self):
        for k in rep.ARMS:
            self.assertEqual(rep.plan(k, {"won": False}, {}), "lost")

    def test_attribution_uses_paired_orders(self):
        def row(plan, total):
            return {1: {"plan": plan, "total": total}}

        m = {("a", "full"): row("pursue", 0), ("a", "ref"): row("deliver", 3)}
        for k in rep.FIXED:
            m[k, "full"] = row(k, 0 if k == "pursue" else 4)
            m[k, "ref"] = row(k, 3 if k == "deliver" else 0)
        r = rep.split(m, "a", [1])
        self.assertEqual((r["observed"], r["fullOrder"], r["refOrder"]), (-3, 0, 1))
        self.assertEqual((r["role2"], r["choice2"]), (1, -7))
        self.assertEqual(r["unmatched"], 1)

    def test_ability_not_a_fictional_best_path(self):
        def outcome(cargo, escort, early, open_):
            return {
                "cargo": cargo,
                "escort": escort,
                "rescued8": early,
                "safe": 0,
                "dead": 0,
                "unknown": 0,
                "uncertain": open_,
            }

        self.assertEqual(
            rep.frontier({"a": outcome(1, 0, 0, 0), "b": outcome(0, 1, 1, 0), "c": outcome(0, 1, 0, 1)}),
            {"a", "b"},
        )

    def test_post_probability(self):
        solo = [{"mod": 7, "armor": "Leather Armor"}]
        dist = gate.watch(solo, False)
        self.assertEqual(sum(p for (n, _), p in dist.items() if n == 3), F(24829, 40000))
        self.assertEqual(sum(gate.highest(2, 0).values()), 1)
        self.assertEqual(sum(gate.highest(0, 2).values()), 1)
        self.assertEqual(gate.opportunities((3,), 12, True), (F(12, 20), 0))
        self.assertLess(gate.opportunities((3,), 12, False)[0], gate.opportunities((3,), 12, True)[0])


class JunctionEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meta = gate.public()
        cls.read = staticmethod(rep.parent.prior.data)

    def test_site_matching(self):
        self.assertFalse(self.meta["rankEligible"])
        self.assertEqual(
            set(self.meta["siteAudit"]),
            {arm + "-" + side for arm in rep.corrected.clock.ARMS for side in rep.run.SIDES},
        )
        rows = self.read(rep.PUBLIC / "matched-rest.csv.gz")
        self.assertEqual(len(rows), 1975)
        self.assertTrue(any(int(v["oldChange"]) for v in rows))
        self.assertTrue(all(not int(v["currentChange"]) for v in rows))
        self.assertTrue(all(int(v["matched"]) >= 0 for v in rows))

    def test_paid_help(self):
        rows = self.read(rep.PUBLIC / "rescue.csv")
        pairs = Counter((r["timing"], r["hp"]) for r in rows)
        self.assertEqual(pairs["same", "0"], pairs["late", "0"])
        for r in rows:
            if r["kit"] == "1":
                self.assertEqual(int(r["treated"]) - int(r["descended"]), 6)
                self.assertGreaterEqual(int(r["awake"]) - int(r["treated"]), 3600)
            if r["timing"] == "same" and r["hp"] == "0":
                self.assertEqual(r["at"], r["descended"])
        lone = self.read(rep.PUBLIC / "snare.csv")
        self.assertEqual(sum(r["outcome"] == "caught" for r in lone), 8)
        self.assertTrue(
            all(int(r["damage"]) > 0 for r in lone if r["arm"] == "anchor" and r["outcome"] == "caught")
        )

    def test_density(self):
        groups = self.read(rep.PUBLIC / "teams.csv")
        for r in groups:
            self.assertEqual(sum(int(r["took" + k]) for k in rep.CONDS), int(r["n"]))
            self.assertEqual(int(r["dayAtClue"]) + int(r["restAtClue"]), int(r["informed"]))
            self.assertLessEqual(int(r["total"]) + int(r["uncertain"]), 4 * int(r["n"]))
            if r["model"] == "regular-unknown":
                self.assertEqual(int(r["tookdirect"]), 0)
                self.assertEqual(int(r["tookdeliver"]), int(r["drained"]))

    def test_exact_reconstruction(self):
        rows = self.read(rep.PUBLIC / "runs.csv.gz")
        for r in rows:
            for k in (*rep.FIELDS, *rep.EXTRAS, "seed", "level"):
                r[k] = int(r[k])
        for out, name in zip(rep.tally(rows), ("teams", "paired", "partition", "changes"), strict=True):
            self.assertEqual(
                [{k: str(v) for k, v in r.items()} for r in out], self.read(rep.PUBLIC / (name + ".csv"))
            )
        with self.assertRaises(ValueError):
            rep.tally([*rows, rows[0]])

    def test_paired_inputs(self):
        rows = self.read(rep.PUBLIC / "observations.csv.gz")
        self.assertEqual(len(rows), 2048)
        for r in rows:
            self.assertIn(r["grid"], grid.MODES)
            if r["ready"]:
                self.assertGreaterEqual(int(r["ready"]) - int(r["talked"]), 3720)
            self.assertEqual(r["situation"], "unknown")
        for row in self.read(rep.PUBLIC / "partition.csv"):
            self.assertEqual(2 * int(row["observed"]), int(row["role2"]) + int(row["choice2"]))

    def test_view(self):
        self.assertEqual(page.render(), page.PAGE.read_bytes())
