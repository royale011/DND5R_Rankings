import unittest
from fractions import Fraction as F

from strength.adventure import lily_goals as case
from strength.adventure import mission_registry as plan
from strength.score_ranges import Span

R = case.Receipt


class Stages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.task = plan.current(5, "spa")

    def test_two_readings_one_case(self):
        self.assertEqual(self.task.kind, "pilot")
        self.assertEqual(self.task.primary, "equal")
        self.assertEqual(
            dict(self.task.parts),
            {
                f"{k}/{p}": share
                for p in case.PEOPLE
                for k, share in (("cure", F(1, 16)), ("safe", F(3, 16)))
            },
        )
        self.assertEqual((self.task.units, self.task.weight), (8, F(1, 18)))
        self.assertEqual(plan.budget(5, "spa"), F(25, 9))
        self.assertEqual([k for k, v in self.task.choices], ["lost", "equal"])
        all_people = [R(who, 10, 20) for who in case.PEOPLE]
        before = case.read(all_people, 9)
        self.assertEqual(self.task.value(before), Span(0, 1))
        self.assertRaises(ValueError, self.task.value, before, policy="convenient")
        self.assertRaises(
            ValueError,
            plan.current(1, "1A").value,
            {"cargo": True, "guide": False},
            policy="lost",
        )
        for now, left in ((9, 0), (10, F(1, 4)), (19, F(1, 4)), (20, 1)):
            both = case.paired(self.task, case.read(all_people, now))
            self.assertEqual(both, dict.fromkeys(("lost", "equal"), Span(left, 1)))
        case.self_check(self.task)

    def test_default_cannot_cherry_pick(self):
        from dataclasses import replace

        for person in case.PEOPLE:
            one = [R(k, 1, 2) if k == person else R(k, lost_at=1) for k in case.PEOPLE]
            q = case.read(one, 2)
            self.assertEqual(self.task.value(q), Span.point(F(1, 4)))
            self.assertEqual(
                self.task.value(q, policy=case.CONTROL),
                Span.point(F(3, 4) if person == "Falthrax" else F(1, 12)),
            )
            self.assertEqual(
                self.task.value(case.read(one, 1)), Span(F(1, 16), F(1, 4))
            )
        self.assertRaises(
            ValueError, replace, self.task, parts=dict(self.task.choices)[case.CONTROL]
        )
        self.assertRaises(ValueError, replace, self.task, choices=())
        self.assertRaises(
            ValueError, self.task.value, q | {"cure/Gorba": None, "safe/Gorba": True}
        )

    def test_bonus_survives_later_loss(self):
        x = [R("Falthrax", 1, None, None, 2)] + [
            R(m, lost_at=1) for m in case.PEOPLE[1:]
        ]
        y = case.paired(self.task, case.read(x, 1))
        self.assertEqual(y["lost"], Span(F(3, 16), F(3, 4)))
        self.assertEqual(y["equal"], Span(F(1, 16), F(1, 4)))
        z = case.paired(self.task, case.read(x, 2))
        self.assertEqual(z["lost"], Span.point(F(3, 16)))
        self.assertEqual(z["equal"], Span.point(F(1, 16)))
        x[0] = R("Falthrax", 1, 2, 3, 4)
        self.assertEqual(
            case.paired(self.task, case.read(x, 6))["lost"], Span.point(F(3, 4))
        )

    def test_earlier_shelter(self):
        self.assertEqual(R("Glitter", 10, 2).observed(3), (None, None))
        self.assertEqual(R("Glitter", 10, 2).observed(11), (True, True))
        self.assertEqual(R("Glitter", 10, 2, 5).observed(11), (True, None))
        self.assertEqual(R("Sylvarie", 1, 4, 7).observed(9), (True, True))
        self.assertRaises(ValueError, R("Glitter", 11, lost_at=10).observed, 20)
        self.assertRaises(ValueError, R("Gorba", True).observed, 1)
        self.assertRaises(ValueError, R("Glitter", None, None, 5).observed, 6)

    def test_no_implicit_success(self):
        self.assertRaises(ValueError, case.read, [R("Glitter")] * 4, 5)
        self.assertRaises(ValueError, case.read, [R(k) for k in case.PEOPLE[:-1]], 5)
        self.assertRaises(ValueError, case.read, [R("another")], 5)
        exam = case.read([R(k) for k in case.PEOPLE], 5)
        self.assertRaises(
            ValueError, case.paired, self.task, exam | {"safe/Glitter": True}
        )
        self.assertRaises(
            ValueError, case.paired, self.task, exam | {"cure/Glitter": 1}
        )
        self.assertRaises(ValueError, case.paired, self.task, exam | {"extra": True})
        self.assertRaises(ValueError, case.paired, plan.current(5, "2A"), exam)
        self.assertRaises(
            ValueError, self.task.value, {k: True for k in case.PEOPLE}, policy="equal"
        )

    def test_measured_early_release(self):
        from strength.adventure import lily_awards as trial
        from strength.adventure.captive_report import data

        trial.audit()
        for mask in range(16):
            waiting = trial.value(mask, False)
            safe = trial.value(mask, True)
            self.assertEqual(waiting["equal"], 3 * mask.bit_count())
            self.assertEqual(waiting["lost"], mask.bit_count() + 8 * (mask & 1))
            for policy in waiting:
                self.assertEqual(safe[policy], 4 * waiting[policy])
        records = data(trial.PUBLIC / "units.csv.gz")
        seen = {}
        for row in records:
            self.assertEqual(row["rankEligible"], "False")
            coord = (
                row["identity"],
                row["variant"],
                row["wave"],
                row["setup"],
                row["seconds"],
                row["allocation"],
            )
            self.assertNotIn(coord, seen)
            seen[coord] = row
            n = int(row["n"])
            self.assertEqual(n, 9152 if row["wave"] == "0" else 4576)
            for suffix in ("", "Ref"):

                def count(k, suffix=suffix, row=row):
                    return int(row[k + suffix])

                self.assertEqual(count("cleared") + count("open") + count("missing"), n)
                self.assertEqual(
                    count("knownUnits"), count("securedUnits") + count("cureUnits")
                )
                self.assertEqual(count("awaitingSafety"), 3 * count("cureUnits"))
            self.assertAlmostEqual(
                float(row["observedNet"]),
                (int(row["knownUnits"]) - int(row["knownUnitsRef"])) / (48 * n),
            )
            self.assertLessEqual(
                float(row["ifNoFurtherTreatmentMin"]), float(row["observedNet"])
            )
            self.assertLessEqual(
                float(row["observedNet"]), float(row["ifNoFurtherTreatmentMax"])
            )
        self.assertEqual(len(seen), 570 * 3 * 2 * 2 * 4)
        for (k, v, b, s, t, p), row in seen.items():
            if int(t) > 60:
                prior = {180: "60", 300: "180", 600: "300"}[int(t)]
                self.assertLessEqual(
                    int(seen[k, v, b, s, prior, p]["knownUnits"]),
                    int(row["knownUnits"]),
                )
            if b == "0":
                for field in ("knownUnits", "cureUnits", "awaitingSafety", "missing"):
                    self.assertEqual(
                        int(row[field]),
                        sum(int(seen[k, v, i, s, t, p][field]) for i in ("1", "2")),
                    )

    def test_observed_remainder(self):
        from collections import Counter, defaultdict

        from strength.adventure import lily_awards as trial
        from strength.adventure.captive_report import data

        grouped = defaultdict(Counter)
        for v in data(trial.PUBLIC / "beneficiaries.csv.gz"):
            mask = int(v["mask"])
            self.assertIn(mask, (0, 1, 3, 7, 15))
            n = int(v["count"])
            group = v["group"]
            self.assertIn(group, ("safe", "pending"))
            for tag, value in (
                ("equal", 3 * mask.bit_count()),
                ("lost", mask.bit_count() + 8 * (mask & 1)),
            ):
                key = (
                    v["identity"],
                    v["variant"],
                    v["wave"],
                    v["setup"],
                    v["seconds"],
                    tag,
                )
                grouped[key].update({group: n * value * (4 if group == "safe" else 1)})
        for row in data(trial.PUBLIC / "units.csv.gz"):
            if row["wave"] == "0":
                continue
            key = (
                row["identity"],
                row["variant"],
                row["wave"],
                row["setup"],
                row["seconds"],
                row["allocation"],
            )
            self.assertEqual(grouped[key]["safe"], int(row["securedUnits"]))
            self.assertEqual(grouped[key]["pending"], int(row["cureUnits"]))
