from dataclasses import replace
from fractions import Fraction as F
from unittest import TestCase

from strength.adventure import giant_equal as e
from strength.adventure import local_mix as mix
from strength.adventure import matched_days as d
from strength.adventure import rotation_report
from strength.adventure.captive_report import data
from strength.adventure.validation import digest


class EqualRoads(TestCase):
    @classmethod
    def setUpClass(cls):
        starts = tuple(
            d.support.Start(*q) for q in rotation_report.control.pilot.draws()
        )
        cls.panel = d.support.Rotation((starts[:286], starts[286:]))
        cls.key = d.Coordinate("demo", "pure", "standard", 11, "3A", "two-roads")
        cls.schema = d.repeats.Design((d.ROAD_TEST,))
        cls.rows = []
        for side in ("actor", "replacement"):
            left, right = (
                ((F(9, 20), F(11, 20)), (1, 1)) if side == "actor" else ((1, 1), (0, 0))
            )
            cls.rows.append(
                tuple(
                    (
                        t,
                        d.both_roads(
                            f"{side}/{t.seed}",
                            same=d.repeats.Leaf(f"{side}/{t.seed}/a", *left, True),
                            split=d.repeats.Leaf(f"{side}/{t.seed}/b", *right, True),
                        ),
                    )
                    for t in starts
                )
            )

    def test_pair(self):
        own, ref = self.rows
        measurement = d.measure(self.key, self.panel, self.schema, own, ref)
        self.assertEqual(measurement.total, d.Span(F(9, 40), F(11, 40)))
        token = digest("before")
        menu = mix.Menu(self.key, digest("issued"), ((token, F(1)),))
        observed = mix.Observations(menu.binding(token), token, own)
        result = d.collect(
            menu, self.panel, self.schema, [observed], ref, registered=menu.signature
        )
        self.assertEqual(result, measurement)
        self.assertRaises(ValueError, list, d.validated([result.measurement]))
        self.assertRaises(
            ValueError, d.Enrolled, result.measurement, d.repeats.Design(())
        )
        self.assertEqual(list(d.validated([result])), [result.measurement])
        for cap in (1, 10, 11, 13, 20):
            self.assertEqual(d.verify_schedule(cap), list(d.legacy.days(cap)))
        self.assertEqual(
            d.road_effect(d.Span.point(-1), d.Span.point(1)), d.Span.point(0)
        )
        self.assertEqual(
            d.road_effect(d.Span.point(1), d.Span.point(-1), split_share=F(1, 4)),
            d.Span.point(F(1, 2)),
        )
        self.assertRaises(
            ValueError, d.road_effect, d.Span.point(1), d.Span.point(1), split_share=1.5
        )

    def test_incomplete_or_post_hoc(self):
        own, ref = self.rows
        start, first = own[0]
        a, b = first.children
        for tree in (
            a.result,
            replace(first, children=(a,)),
            replace(first, children=(b, a)),
            replace(first, children=(a, replace(b, route="default"))),
            replace(first, children=(a, replace(b, origin="a different loadout"))),
            replace(
                first,
                children=(a, replace(b, result=replace(b.result, rank_eligible=False))),
            ),
            replace(first, children=(a, replace(b, result=a.result))),
        ):
            self.assertRaises(
                ValueError,
                d.measure,
                self.key,
                self.panel,
                self.schema,
                ((start, tree), *own[1:]),
                ref,
            )
        self.assertRaises(
            ValueError, d.measure, self.key, self.panel, d.repeats.Design(()), own, ref
        )
        self.assertRaises(
            ValueError,
            d.measure,
            self.key,
            self.panel,
            d.repeats.Design((replace(d.ROAD_TEST, probabilities=(F(1, 4), F(3, 4))),)),
            own,
            ref,
        )
        self.assertRaises(
            ValueError,
            d.measure,
            replace(self.key, level=1, day="1A"),
            self.panel,
            self.schema,
            own,
            ref,
        )
        self.assertRaises(
            ValueError, d.measure, self.key, self.panel, self.schema, own, ref[:-1]
        )

    def test_coverage(self):
        e.build()
        table = data(e.tactics.PUBLIC / "sessions.csv")
        self.assertRaises(ValueError, e.panel, table[:-1])
        self.assertRaises(ValueError, e.panel, table + [table[0]])
        self.assertRaises(ValueError, e.panel, [{**table[0], "low": "99"}] + table[1:])
        profiles = data(e.PUBLIC / "design.csv")
        main = [q for q in profiles if q["benchmark"] == "True"]
        self.assertEqual(len(main), 9)
        for t in profiles:
            self.assertEqual(F(t["splitWeight"]) + F(t["sameWeight"]), F(1, 12))
            self.assertEqual(t["rankEligible"], "False")
        for t in main:
            self.assertEqual(t["version"], "XMM")
            self.assertEqual(F(t["splitWeight"]), F(1, 24))
        self.assertEqual(
            [
                (F(t["low"]), F(t["high"]))
                for t in main
                if t["plan"] == "rotate" and t["batch"] == "both"
            ],
            [(F(1245, 16), F(1285, 16))],
        )
