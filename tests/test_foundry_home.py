from dataclasses import replace
from fractions import Fraction as F
from unittest import TestCase

from strength.adventure import foundry_home as h
from strength.adventure.captive_report import data
from strength.score_ranges import Span


class Return(TestCase):
    def setUp(self):
        self.visit = h.situation("watched")
        self.event = h.COMMISSION(
            0, None, separated=55, destroyed=70, outside_observed=True
        )

    def finish(self, *, informed=100, street=h.TRIP, proof=None, limit=10, visit=None):
        return h.home(
            45698011,
            visit or self.visit,
            self.event,
            knocked=45,
            informed=informed,
            street=street,
            limit=limit,
            family_proof=proof,
        )

    def test_destination_must_be_earned(self):
        self.assertIsNone(self.finish(informed=None)[0].delivered)
        self.assertIsNone(self.finish(limit=0)[0].delivered)
        self.assertIsNone(self.finish(limit=0, proof=101)[0].delivered)
        self.assertIsNone(
            self.finish(limit=0, proof=35, visit=h.situation("stranger"))[0].delivered
        )
        self.assertEqual(self.finish(limit=0, proof=35)[0].delivered, 1900)
        self.assertRaises(ValueError, self.finish, informed=69)
        self.assertRaises(ValueError, self.finish, proof=True)
        self.assertRaises(ValueError, h.Street, 10, True, True, None)
        self.assertRaises(ValueError, self.finish, limit=11)

    def test_living_witness_and_late_statement(self):
        visit = h.situation("stranger")
        t, how, checks, wake, departure = self.finish(visit=visit)
        self.assertEqual(how, "directions")
        self.assertEqual(wake, 100 + 6 * checks)
        self.assertEqual(departure, wake + 6)
        self.assertEqual(t.delivered, departure + 1800)
        self.assertEqual(visit.receipt(t.delivered - 1, t), Span(F(1, 2), 1))
        self.assertEqual(visit.receipt(t.delivered, t), Span.point(1))
        self.assertEqual(self.finish(street=replace(h.TRIP, until=t.delivered))[0], t)
        for facts in (
            {"until": t.delivered - 1},
            {"answers": False},
            {"escort_free": False},
            {"clear": False},
            {"received": False},
        ):
            u, _, n, when, _ = self.finish(street=replace(h.TRIP, **facts))
            self.assertIsNone(u.delivered)
            self.assertEqual((n, when), (checks, wake))
        future = replace(visit, address=180, met=185, asked=189)
        self.assertEqual(self.finish(visit=visit), self.finish(visit=future))
        self.assertEqual(
            self.finish(street=replace(h.TRIP, rest_verified=True), limit=0)[3:],
            (3645, 3651),
        )

    def test_care_and_two_sides(self):
        h.build()
        records = data(h.PUBLIC / "recovery.csv.gz")
        self.assertEqual(
            len(records),
            len(
                {
                    tuple(t[k] for k in ("entry", "mode", "seed", "arm", "lifted"))
                    for t in records
                }
            ),
        )
        for t in records:
            self.assertTrue(0 <= int(t["won"]) - int(t["cast"]) < 300)
            self.assertLessEqual(int(t["dying"]), int(t["secondDown"]))
            self.assertLessEqual(int(t["moreDead"]), int(t["dying"]))
            self.assertLess(int(t["won"]), int(t["learned"]))
            self.assertEqual(t["rankEligible"], "False")
        groups = {}
        for t in data(h.PUBLIC / "delivery.csv"):
            self.assertEqual(
                F(t["confirmed"]), F(int(t["won"]) + int(t["returned"]), 2)
            )
            self.assertEqual(int(t["open"]) + int(t["returned"]), int(t["n"]))
            self.assertEqual(t["rankEligible"], "False")
            if t["lifted"] == "True":
                key = tuple(t[k] for k in ("entry", "ruling", "mode", "batch"))
                groups.setdefault(key, {})[t["case"]] = int(t["returned"])
        for counts in groups.values():
            self.assertEqual(counts["accepted"], counts["declined"])
            self.assertEqual(counts["watched"], counts["stranger"])
            self.assertEqual(counts["matched"], counts["accepted"])
            self.assertEqual(
                counts["refuses"] + counts["absent"] + counts["blocked"], 0
            )
            for a, b in (
                ("once", "twice"),
                ("twice", "three"),
                ("three", "stranger"),
                ("noSplit", "stranger"),
                ("brief", "briefKnown"),
            ):
                self.assertLessEqual(counts[a], counts[b])
        one = groups["ranged", "separate", "square", "2"]
        self.assertEqual(
            [one[k] for k in ("once", "three", "accepted", "stranger")],
            [355, 459, 467, 467],
        )
