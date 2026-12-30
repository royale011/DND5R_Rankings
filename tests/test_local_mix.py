import unittest
from dataclasses import replace
from fractions import Fraction as F

from strength.adventure import day_ranges as scores
from strength.adventure import local_mix as mix
from strength.adventure import local_mix_audit as audit
from strength.adventure import repeated_scoring as days
from strength.adventure import rotation_report
from strength.adventure.validation import digest
from strength.contracts import ENVIRONMENTS

A, B, C = map(digest, ["prepared", "scout", "third"])
S = mix.Span


class Mix(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.starts = tuple(
            scores.support.Start(*v) for v in rotation_report.control.pilot.draws()
        )
        cls.panel = scores.support.Rotation((cls.starts[:286], cls.starts[286:]))
        cls.key = scores.Coordinate("review", "pure", "standard", 1, "1A", "test")
        cls.menu = mix.Menu(
            cls.key, digest(["before start"]), mix.shares(((A, F(1, 3)), (B, F(2, 3))))
        )
        cls.a = tuple(
            (p, days.Leaf(f"left-a/{p.seed}", F(3, 4), 1, True)) for p in cls.starts
        )
        cls.b = tuple(
            (p, days.Leaf(f"left-b/{p.seed}", 0, F(1, 4), True)) for p in cls.starts
        )
        cls.ref = tuple(
            (p, days.Leaf(f"ref/{p.seed}", F(1, 4), F(1, 2), True)) for p in cls.starts
        )

    def emit(self, menu, values):
        return [mix.Observations(menu.binding(h), h, rows) for h, rows in values]

    def collect(self, menu, rows, **kw):
        kw.setdefault("registered", menu.signature)
        return mix.collect(menu, self.panel, days.Design(()), rows, self.ref, **kw)

    def test_duplicates_keep_mass(self):
        m = self.menu
        self.assertEqual(m.choices, mix.shares(((B, 1 / 3), (A, 1 / 3), (B, 1 / 3))))
        self.assertEqual(
            mix.average(m.choices, {A: S.point(1), B: S.point(0)}), S.point(F(1, 3))
        )
        self.assertRaises(ValueError, mix.average, m.choices, {A: S.point(1)})
        for bad in (
            [],
            [(A, True)],
            [(A, 1), (B, 1)],
            [(A, 0.9)],
            [(A, F(-1)), (B, F(2))],
            [("abc", 1)],
            [(A, 0), (B, 1)],
        ):
            self.assertRaises(ValueError, mix.shares, bad)

    def test_full_bound(self):
        q = self.collect(self.menu, self.emit(self.menu, [(A, self.a), (B, self.b)]))
        self.assertEqual(q.key, self.key)
        self.assertEqual(q.total, S(F(-1, 4), F(1, 4)))
        self.assertEqual(q.batch, (q.total, q.total))
        self.assertEqual(
            q, self.collect(self.menu, self.emit(self.menu, [(B, self.b), (A, self.a)]))
        )

    def test_combine_with_varying_families(self):
        # A single fixed career owns one share even when its independent
        # openings offer different numbers of plausible prepared lists.
        observations = []
        for env in ENVIRONMENTS:
            for lv, day in dict(scores.days(1)):
                m = replace(self.menu, key=replace(self.key, environment=env, day=day))
                if day == "1A":
                    p = ((A, self.a), (B, self.b))
                else:
                    m = replace(m, choices=((A, F(1)),))
                    p = ((A, self.a),)
                observations.append(self.collect(m, self.emit(m, p)))
        q = scores.combine("review", 1, "test", {"pure": F(1)}, observations)
        weights = dict(scores.days(1))
        point = weights[1, "1A"]
        expected = S(-F(1, 4), F(1, 4)).scale(point) + S(F(1, 4), F(3, 4)).scale(
            1 - point
        )
        self.assertEqual(q["all", "setting", 1], expected.scale(50))
        self.assertRaises(
            ValueError,
            scores.combine,
            "review",
            1,
            "test",
            {"pure": F(1)},
            observations[1:],
        )

    def test_rejection(self):
        m = self.menu
        a, b = self.emit(m, [(A, self.a), (B, self.b)])
        start, leaf = b.party[-1]
        diagnostic = (start, replace(leaf, rank_eligible=False))
        for rows in (
            [a],
            [b, a, b],
            [a, replace(b, party=a.party)],
            [a, replace(b, binding=a.binding)],
            [a, replace(b, party=b.party[:-1])],
            [a, replace(b, party=(*b.party[:-1], diagnostic))],
        ):
            self.assertRaises(ValueError, self.collect, m, rows)
        for ko in (
            replace(self.key, environment="setting"),
            replace(self.key, identity="another"),
            replace(self.key, day="1C"),
        ):
            self.assertRaises(ValueError, self.collect, replace(m, key=ko), [a, b])
        self.assertRaises(ValueError, self.collect, m, [a, b], registered=C)
        self.assertRaises(ValueError, m.binding, C)
        self.assertRaises(ValueError, replace, m, policy="equal")

    def test_carry_or_independent(self):
        m = self.menu
        probe = replace(self.key, level=5, day="spa")
        implicit = replace(m, key=probe)
        dedicated = replace(m, key=probe, policy="equal")
        self.assertEqual(implicit, dedicated)
        self.assertEqual(implicit.signature, dedicated.signature)
        alt = replace(implicit, policy="lost")
        self.assertRaisesRegex(
            ValueError,
            "control allocation",
            mix.collect,
            alt,
            None,
            None,
            (),
            (),
            registered=alt.signature,
        )
        self.assertNotEqual(
            dedicated.signature, replace(dedicated, policy="lost").signature
        )
        k = replace(self.key, level=18, day="4E")
        old = replace(m, key=k)
        later = old.carry(replace(k, level=19), prior=old.signature)
        self.assertEqual(later.choices, m.choices)
        self.assertNotEqual(later.signature, replace(old, key=later.key).signature)
        self.assertRaises(ValueError, old.carry, later.key, prior=m.signature)
        for patch in (
            {"route": "other"},
            {"identity": "friend"},
            {"environment": "setting"},
            {"day": "guardians"},
            {"level": 20},
        ):
            self.assertRaises(
                ValueError, old.carry, replace(later.key, **patch), prior=old.signature
            )

    def test_diagnostics(self):
        rows = audit.verify()
        families = rows["families.csv.gz"]
        self.assertEqual(
            len(
                {
                    (q["identity"], q["variant"])
                    for q in families
                    if q["changed"] == "True"
                }
            ),
            420,
        )
        self.assertEqual(sum(q["unequal"] == "True" for q in families), 7923)
        self.assertEqual(sum(int(q["families"]) for q in families), 64309)
        for v in rows["differences.csv.gz"]:
            self.assertEqual(v["rankEligible"], "False")
            self.assertEqual(F(v["own"]) - F(v["control"]), F(v["net"]))
            self.assertEqual(F(v["alternateNet"]) - F(v["net"]), F(v["netChange"]))
            if v["controlMode"] == "seat":
                self.assertEqual(v["control"], v["later"])
            self.assertEqual(v["flip"], str(F(v["net"]) * F(v["alternateNet"]) < 0))
        totals = {q["scope"]: q for q in rows["history.csv"]}
        self.assertEqual(totals["19/local/together/table"]["opposite-down"], "214")
        for who in ("Rogue", "Bard", "Cleric", "Bard/College of Lore/XPHB"):
            for mode in ("alone", "together"):
                part = [
                    q
                    for q in rows["partners.csv"]
                    if q["identity"] == who and q["measure"] == mode
                ]
                joint = next(
                    q
                    for q in rows["differences.csv.gz"]
                    if q["scope"] == "19/local/" + mode + "/trio"
                    and q["identity"] == who
                )
                self.assertEqual(len(part), 13)
                self.assertEqual(sum(F(t["net"]) for t in part), F(joint["netChange"]))
