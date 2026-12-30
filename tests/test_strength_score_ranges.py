import unittest
from dataclasses import replace
from fractions import Fraction as F
from itertools import product

from strength import range_check
from strength import range_table as table
from strength import score_ranges as sr
from strength.adventure import day_ranges as records
from strength.adventure import range_exercise, rotation_report
from strength.adventure import repeated_scoring as terms
from strength.contracts import ENVIRONMENTS, GROUP_WEIGHTS
from strength.scale import Calibration

B = sr.Span


class Report(unittest.TestCase):
    def test_old_release_per_environment_and_selected(self):
        self.assertEqual(
            range_check.compare(),
            {
                "shelves": 588,
                "environments": 4616,
                "selected": 2308,
                "tiers": {1: 588, 2: 588, 3: 566, 4: 566},
            },
        )
        self.assertEqual(
            range_check.scope(),
            {"days": 53, "coordinates": 29479, "rankEligible": False},
        )

    def test_shared_reference_and_equal_endpoints(self):
        names = list(dict(table.members()))
        reference = {k: B.point(50) for k in names}
        top = names[0]
        reference[top] = B(48, 51)
        own, band = table.relative(top, 3, reference[top], reference)
        self.assertGreater(own.low, 0)
        self.assertEqual(own.high, 100)
        self.assertIsNone(band)
        self.assertRaises(ValueError, table.relative, top, 3, B.point(48), reference)
        self.assertRaises(ValueError, table.relative, "other", 3, B(48, 51), {})

    def test_no_transitive_ties(self):
        bands = {"A": B(10, 20), "B": B(19, 31), "C": B(30, 40)}
        order = sr.standings(bands)
        self.assertEqual(order["A"], sr.Standing(2, 3, 1, 0))
        self.assertEqual(order["B"], sr.Standing(1, 3, 2, 0))
        self.assertEqual(order["C"], sr.Standing(1, 2, 1, 0))
        data = {k: sr.describe(3, {"standard": v}) for k, v in bands.items()}
        self.assertEqual(table.compare(data, "A", "B"), "并列待定")
        self.assertEqual(table.compare(data, "B", "C"), "并列待定")
        self.assertEqual(table.compare(data, "A", "C"), "低于")
        self.assertEqual(B(0, 1).versus(B(1, 2)), "并列待定")
        self.assertEqual(B.point(1).versus(B.point(1)), "同分并列")
        positions = {r["身份"]: r for r in table.rows(data)}
        self.assertEqual(positions["C"]["确定低于本席"], 1)
        self.assertEqual(positions["B"]["并列待定人数"], 2)
        ties = sr.standings({"a": B.point(50), "b": B.point(50), "c": B.point(40)})
        self.assertEqual(ties["a"], sr.Standing(1, 1, 0, 1))
        self.assertEqual(ties["c"].first, 3)

    def test_display_never_creates_a_tie_or_grade(self):
        v = B(F("60.99999"), F("61.00001"))
        self.assertEqual(v.display(), "60.999–61.001")
        self.assertIsNone(sr.describe(3, {"standard": v}).grade)
        self.assertEqual(sr.describe(3, {"standard": B(61, 62)}).grade, "EX")
        self.assertEqual(B.point(20).display(), "20.000")
        for bad in (True, float("inf"), float("nan"), "12", None):
            with self.assertRaises(ValueError):
                B.point(bad)
        self.assertRaises(ValueError, B, 2, 1)

    def test_environment_feasibility_across_all_levels(self):
        opts = {
            "standard": {1: B.point(10), 2: B(10, 55)},
            "setting": {1: B.point(15), 2: B.point(10)},
        }
        both = sr.choose(5, opts)
        self.assertIsNone(both[2].environment)
        self.assertGreater(dict(both[2].choices)["standard"].low, 29)
        self.assertEqual(both[2].score, B(10, 55))
        opts["standard"][2] = B(20, 29)
        self.assertEqual(
            [x.environment for x in sr.choose(5, opts).values()], ["setting"] * 2
        )
        opts["standard"][2] = B.point(30)
        self.assertEqual(sr.choose(5, opts)[1].environment, "standard")
        del opts["standard"][1]
        with self.assertRaises(ValueError):
            sr.choose(5, opts)

    def test_enumeration_never_excludes_an_attainable_choice(self):
        for p in product(range(3), repeat=4):
            z = [B(x, x + 1) for x in p]
            input_ = {"standard": {1: z[0], 2: z[1]}, "setting": {1: z[2], 2: z[3]}}
            answer = sr.choose(5, input_)
            for a, b, c, d in product(*[(t.low, t.high) for t in z]):
                win = "setting" if 4 * c + d > 4 * a + b else "standard"
                vals = (c, d) if win == "setting" else (a, b)
                for t, n in enumerate(vals, 1):
                    r = dict(answer[t].choices)[win]
                    self.assertTrue(r.low <= n <= r.high)


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.starts = tuple(
            records.support.Start(*q) for q in rotation_report.control.pilot.draws()
        )
        cls.panel = records.support.Rotation((cls.starts[:286], cls.starts[286:]))
        cls.owner = records.Coordinate(
            "candidate", "normal", "standard", 1, "1A", "audit"
        )
        cls.left = [
            (t, terms.Leaf(f"{t.seed}/own", F(3, 4), 1, True)) for t in cls.starts
        ]
        cls.right = [
            (t, terms.Leaf(f"{t.seed}/ref", F(1, 4), F(1, 2), True)) for t in cls.starts
        ]
        cls.sample = records.measure(
            cls.owner, cls.panel, terms.Design(()), cls.left, cls.right
        )

    def test_bounds_and_missing_opening(self):
        self.assertEqual(self.sample.total, B(F(1, 4), F(3, 4)))
        for other in (
            self.right[:-1],
            self.left,
            [(self.starts[0], terms.Leaf("abc", 0, 1)), *self.right[1:]],
            [(self.starts[0], self.right[1][1]), *self.right[1:]],
        ):
            with self.assertRaises(ValueError):
                records.measure(
                    self.owner, self.panel, terms.Design(()), self.left, other
                )
        self.assertRaises(ValueError, replace, self.owner, level=2)
        self.assertRaises(ValueError, replace, self.owner, day="gold")

    def test_completed_branch_keeps_opening_mass(self):
        node = terms.Node(
            "check",
            tuple(
                terms.Edge(i, "observed", terms.Leaf(f"ch/{i}", i, i, True))
                for i in range(2)
            ),
        )
        own = [(self.starts[0], node), *self.left[1:]]
        m = records.measure(
            self.owner,
            self.panel,
            terms.Design((terms.Site.repeat("check", 2),)),
            own,
            self.right,
        )
        self.assertEqual(m.total.low, self.sample.total.low - F(1, 4 * 572))
        self.assertEqual(m.total.high, self.sample.total.high - F(1, 2 * 572))

    def test_complete_only_and_no_extra_share(self):
        roles = {"a": F(1, 3), "b": F(2, 3)}
        rows = [
            replace(self.sample, key=replace(self.owner, route=s, environment=e, day=d))
            for _, d in dict(records.days(1))
            for s in roles
            for e in ENVIRONMENTS
        ]
        args = ("candidate", 1, "audit", roles)
        result = records.combine(*args, rows)
        self.assertEqual(result["all", "standard", 1], self.sample.total.scale(50))
        for bad in (
            rows[:-1],
            rows + [rows[0]],
            [replace(rows[0], pairing="0" * 64), *rows[1:]],
            [replace(rows[0], key=replace(rows[0].key, protocol="other")), *rows[1:]],
        ):
            with self.assertRaises(ValueError):
                records.combine(*args, bad)
        with self.assertRaises(ValueError):
            records.combine(*args[:3], {"a": F(1, 4)}, rows)

    def test_other_groups_and_fixed_environment_for_batches(self):
        rows = []
        for _, d in dict(records.days(1)):
            for e in ENVIRONMENTS:
                terms_ = tuple(
                    map(
                        B.point,
                        (F(1, 10), F(1, 10)) if e == "standard" else (F(0), F(1, 4)),
                    )
                )
                rows.append(
                    replace(
                        self.sample,
                        key=replace(self.owner, environment=e, day=d),
                        batch=terms_,
                    )
                )
        context = {
            ("candidate", "v1", b, e, 1, k): B.point(0)
            for b in ("all", "a", "b")
            for e in ENVIRONMENTS
            for k in GROUP_WEIGHTS
            if k != "days"
        }
        args = (
            "candidate",
            1,
            "v1",
            {"normal": F(1)},
            [replace(t, key=replace(t.key, protocol="v1")) for t in rows],
            context,
            {1: Calibration(0, 0, 1)},
        )
        results = records.with_other_domains(*args)
        self.assertTrue(all(v[1].environment == "setting" for v in results.values()))
        self.assertEqual(results["a"][1].score, B.point(0))
        context.pop(next(iter(context)))
        with self.assertRaises(ValueError):
            records.with_other_domains(*args)

    def test_l13_remains_diagnostic(self):
        self.assertEqual(
            range_exercise.evaluate(),
            {"starts": 572, "groups": 108, "station": 49328, "rankEligible": False},
        )
