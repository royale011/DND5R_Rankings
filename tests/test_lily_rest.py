import unittest
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
from itertools import product

from strength.adventure import lily_people as people
from strength.adventure import lily_rest as work
from strength.adventure.captive_report import data


class Recovery(unittest.TestCase):
    def test_roster_and_sources(self):
        self.assertEqual(people.DICE["Fighter"], 10)
        self.assertEqual(people.DICE["Wizard"], 6)
        self.assertEqual(people.DICE["Artificer"], 8)
        self.assertEqual(len(work.run()), 64)

    def test_original(self):
        for hp in (1, 24, 25, 29, 36, 45, 55):
            for chance in (F(), F(1, 10), F(1, 2), F(1)):
                plain = work.limited(chance, hp, hp, 2, (10, 8), 0)
                self.assertEqual(
                    plain, work.paint.capacity_until_stop(chance, hp, True)
                )
                self.assertEqual(plain, work.limited(chance, hp, hp, 2, (), 2))
        for hp in [True, 0, -10, 31]:
            self.assertRaises(ValueError, work.limited, F(1, 2), 30, hp, 2, (8,), 1)

    def test_boundary_and_minimum(self):
        for mode in (1, 2):
            self.assertEqual(
                work.limited(F(1), 28, 23, -10, (8,), mode), work.paint.NO_TRY
            )
            self.assertEqual(
                work.limited(F(1), 28, 23, -10, (8, 8), mode), (0, 0, 0, 0)
            )
            self.assertEqual(
                work.distribution(work.limited(F(1), 28, 20, 1, (8,), mode))[0], F(5, 8)
            )
            self.assertEqual(
                work.limited(F(1), 24, 24, 2, (8,) * 5, mode), work.paint.NO_TRY
            )

    def test_sequential(self):
        # Independent forward accounting, including mixed pools, wounded start and
        # failed d20 followed by real 4d6. Heal until full at a single rest, or
        # spend the minimum needed to survive the next blow at each short rest.
        damage = Counter(map(sum, product(range(1, 7), repeat=4)))
        for policy in (0, 1, 2):

            @lru_cache(None)
            def go(hp, hd, resting, done, policy=policy):
                if done == 4:
                    return F(1)
                if hd and policy and (hp <= 24 or resting and policy == 1 and hp < 33):
                    return (
                        sum(
                            go(min(33, hp + i + 2), hd[1:], True, done)
                            for i in range(1, hd[0] + 1)
                        )
                        / hd[0]
                    )
                if hp <= 24:
                    return F()
                if resting and policy == 1:
                    # If already back at full health, unused dice stay on the
                    # sheet, but the one permitted rest has ended.
                    hd = ()
                return (
                    go(hp, hd, False, done + 1) / 2
                    + sum(
                        count * go(hp - hit, hd, False, done)
                        for hit, count in damage.items()
                    )
                    / 2592
                )

            dist = work.limited(F(1, 2), 33, 32, 2, (10, 8), policy)
            self.assertEqual(work.distribution(dist)[-1], go(32, (10, 8), False, 0))

    def test_priority(self):
        one = work.distribution((F(), F(1), F(), F()))
        self.assertEqual(work.interval(one, F(1, 4)), F(3, 4))
        self.assertEqual(work.interval(one, F(3, 4)), F(1, 4))
        for state in (work.paint.NO_TRY, (F(1, 4),) * 4, (F(),) * 4):
            v = work.distribution(state)
            self.assertEqual(work.interval(v, F(3, 4)), v[1])
            self.assertEqual(work.interval(v, F(0)), v[0])

    def test_later_days(self):
        v = (F(1, 2), F(1, 2), F(), F())
        # At most one new beneficiary per day in this artificial control.
        again = work.paint.combine(v, v)
        self.assertEqual(work.distribution(again), (F(3, 4), F(1, 4), F()))
        self.assertEqual(
            work.distribution(work.paint.combine(again, again))[-1], F(1, 16)
        )
        self.assertEqual(
            work.distribution(work.paint.combine(v, work.paint.NO_TRY)),
            work.distribution(v),
        )

    def test_paired_visits(self):
        from strength.adventure import lily_report

        lily_report.audit()
        groups = Counter()
        close = {}
        cases = data(lily_report.PUBLIC / "field.csv.gz")
        for row in cases:
            self.assertEqual(row["rankEligible"], "False")
            i = int(row["wave"])
            self.assertEqual(int(row["n"]), 286 if i else 572)
            tags = (row["identity"], row["variant"], row["arm"])
            groups[tags] += 1
            if not i:
                close[tags] = row
        self.assertEqual(Counter(groups.values()), {3: 9120})
        self.assertEqual(len(close), 9120)
        for (k, v, a), q in close.items():
            for field in ("lost", "equal", "all"):
                self.assertAlmostEqual(
                    float(q[field + "Net"]),
                    float(q[field + "Rate"])
                    - float(close["Ref", "", a][field + "Rate"]),
                )
            if a == "later":
                self.assertEqual(q["dayAll"], close[k, v, "untilNight"]["all"])
                self.assertEqual(q["dayEqual"], close[k, v, "untilNight"]["equal"])
                self.assertEqual(q["dayLost"], close[k, v, "untilNight"]["lost"])
            if a == "testimony":
                self.assertEqual(q["all"], "0")
                self.assertEqual(q["open"], "572")
                self.assertEqual(q["equal"], close[k, v, "absent"]["equal"])
            if a == "available":
                self.assertEqual(q["all"], close[k, v, "night"]["all"])
        self.assertGreater(int(close["Ref", "", "contact"]["all"]), 0)
        for k in (
            "Paladin/Oath of the Holy/WoW",
            "Paladin/Oath of the Harvest/HelianasGuidetoMonsterHunting",
        ):
            self.assertGreater(int(close[k, "", "available"]["prayer"]), 0)
            self.assertEqual(close[k, "", "latePrayer"]["prayer"], "0")

    def test_registered_trials(self):
        rows = data(work.PUBLIC / "rest.csv.gz")
        self.assertTrue(all(v["rankEligible"] == "False" for v in rows))
        self.assertEqual(
            Counter(v["stage"] for v in rows), dict.fromkeys(work.STAGES, 570)
        )
        ref = {v["stage"]: v for v in rows if v["identity"] == "Ref"}
        self.assertGreater(float(ref["short"]["all"]), float(ref["first"]["all"]))
        for v in rows:
            for name in ("lost", "equal", "first", "all"):
                self.assertAlmostEqual(
                    float(v[name]) - float(ref[v["stage"]][name]),
                    float(v[name + "Net"]),
                )
            self.assertLessEqual(float(v["all"]), float(v["equal"]))
            self.assertLessEqual(float(v["equal"]), float(v["lost"]))
            self.assertLessEqual(float(v["lost"]), float(v["first"]))
        self.assertEqual(len(data(work.PUBLIC / "changes.csv.gz")), 4552)
