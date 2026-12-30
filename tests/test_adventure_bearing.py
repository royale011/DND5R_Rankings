"""Matched comparison, not best case. Lock in the physical and information boundaries."""

import csv
import unittest
from copy import deepcopy

from strength.adventure import bearing_report as report
from strength.adventure import grid_policy


def rows(name, **criteria):
    with (report.PUBLIC / (name + ".csv")).open(encoding="utf-8-sig") as stream:
        return [
            r
            for r in csv.DictReader(stream)
            if all(r[k] == v for k, v in criteria.items())
        ]


def totals(records, *keys):
    return tuple(sum(int(r[k]) for r in records) for k in keys)


class Measurement(unittest.TestCase):
    def test_every_receipt(self):
        summary = report.verify()
        self.assertEqual(summary["grid"], {"primary": "square", "quarantined": {}})
        self.assertFalse(summary["rankEligible"])
        self.assertEqual(summary["records"], 2496)
        self.assertEqual(
            summary["cases"],
            {
                "track": 1390,
                "upper": 646,
                "loss": 150,
                "follow": 132,
                "posts": 96,
                "passage": 82,
            },
        )

    def test_missing_displacement_cannot_guide_the_bard(self):
        for m, n, sends, installs in [
            ("square", 60, (47, 47, 47), 14),
            ("alternating", 64, (48, 46, 48), 13),
        ]:
            sample = rows("matched", grid=m)
            self.assertEqual(len(sample), n)
            self.assertEqual(len({(r["seat"], r["seed"]) for r in sample}), n)
            self.assertEqual(
                totals(sample, "declared_relay", "confirmed_relay", "anchor_relay"),
                sends,
            )
            for arm in ("incidental", "strict", "direction", "distance"):
                self.assertEqual(
                    totals(sample, arm + "_relay", arm + "_installed"), (0, 0)
                )
            for arm in ("declared", "confirmed", "anchor"):
                self.assertEqual(totals(sample, arm + "_installed"), (installs,))
        self.assertEqual(
            sum(r["declared_installed"] != r["confirmed_installed"] for r in sample), 2
        )
        broken = rows("cases", study="track", plan="missing")
        self.assertEqual(
            (len(broken), totals(broken, "relay", "installed")), (6, (0, 0))
        )

    def test_height_and_ongoing_risk_are_different(self):
        for m, n1, n2 in [("square", 129, 0), ("alternating", 140, 140)]:
            self.assertEqual(
                totals(
                    rows("cases", study="upper", grid=m), "underPost", "stoppedAbove"
                ),
                (n1, n2),
            )
        for tag, dead, stable in [("wait", 41, 18), ("fire", 58, 1)]:
            sample = rows("cases", study="follow", arm=tag)
            self.assertEqual(len(sample), 66)
            self.assertEqual(
                totals(
                    sample,
                    "acid",
                    "impact",
                    "confirmedDead",
                    "stable",
                    "postDown",
                    "relay",
                ),
                (18, 13, dead, stable, 7, 0),
            )
            self.assertFalse(
                any(r["confirmedDead"] == "1" and r["postDown"] == "1" for r in sample)
            )
        self.assertEqual(
            totals(rows("cases", study="loss", arm="save"), "confirmedDead", "acid"),
            (18, 18),
        )

    def test_same_seven_encounters_and_no_retroactive_choice(self):
        for m, expected in [
            ("square", (19, 15, 17, 16)),
            ("alternating", (21, 16, 19, 17)),
        ]:
            selected = rows("recovery", grid=m)
            self.assertEqual(len(selected), 64)
            self.assertEqual(len({r["seed"] for r in selected}), 64)
            self.assertEqual(
                tuple(
                    sum(r[k] == "installed" for r in selected)
                    for k in ("eye", "before", "escape", "reserve")
                ),
                expected,
            )
            for tag in ("escape", "pass", "reserve"):
                self.assertTrue(
                    all(
                        r[tag] == r["before"]
                        for r in selected
                        if not r["first"].startswith("seen-in-")
                    )
                )
            acted = rows("cases", grid=m, study="posts", seat=report.AU, arm="escape")
            self.assertEqual((len(acted), totals(acted, "sensor")), (7, (4,)))
            self.assertEqual(sum(r["exit"] == "down" for r in acted), 3)

    def test_ledger_refuses_lost_evidence_before_ruler_selection(self):
        fields, table, pool = report.ledger.old.parse(report.PUBLIC, "track")
        amended = deepcopy(fields)
        amended["info"][0] = "0" * 64
        with self.assertRaises(ValueError):
            next(report.ledger.unpack("track", amended, table, pool))
        with self.assertRaises(ValueError):
            next(report.ledger.unpack("track", fields, table[:-1], pool))

    def test_one_ruler_per_batch(self):
        one = {m: {"flying": m, "walking": m} for m in grid_policy.MODES}

        def issue(m, k, v):
            grid_policy.consistent(m != "square" or k != "flying", "blocked")

        self.assertEqual(grid_policy.choose(one, issue)["primary"], "alternating")
        with self.assertRaises(grid_policy.RangeConflict):
            grid_policy.choose(
                one, lambda m, k, v: grid_policy.consistent(k != "flying", "not clear")
            )

    def test_an_allowed_scout_may_still_need_the_second_sensor(self):
        for m, counts in [
            ("square", [(5, 8), (7, 10), (5, 8), (9, 11), (17, 19)]),
            ("alternating", [(4, 7), (9, 11), (6, 9), (12, 14), (19, 19)]),
        ]:
            for (actor, arm), expect in zip(
                [
                    ("Druid", "survey"),
                    ("Druid", "quiet"),
                    ("Druid/Circle of the Moon/XPHB", "survey"),
                    ("Druid/Circle of the Moon/XPHB", "quiet"),
                    (report.AU, "survey"),
                ],
                counts,
                strict=True,
            ):
                group = rows("policies", grid=m, seat=actor, plan=arm)
                self.assertEqual(len({v["seed"] for v in group}), 64)
                self.assertEqual(
                    totals(group, "alertDelivery", "passageDelivery"), expect
                )
                self.assertTrue(
                    all(
                        v["alert"] == v["passage"] for v in group if v["exposed"] == "0"
                    )
                )
        outcome = rows("cases", study="passage", grid="alternating", seat=report.AU)
        self.assertEqual(totals(outcome, "relay", "sensor", "installed"), (2, 5, 3))
        by_seed = {r["seed"]: r for r in outcome}
        self.assertEqual(by_seed["326412024"]["ended"], "installed")
        self.assertEqual(by_seed["316412023"]["ended"], "empty")

    def test_records_have_independent_evidence_for_a_return_to_the_anchor(self):
        _, _, pool = report.ledger.old.parse(report.PUBLIC, "track")
        course = next(x for x in pool if isinstance(x, dict) and x.get("retraced"))
        self.assertEqual(
            course["book"]["fix"]["source"], course["book"]["anchor"]["id"]
        )
        self.assertNotEqual(course["pushed"]["id"], course["retraced"]["id"])
        self.assertNotIn(
            course["retraced"]["id"], [s[1] for s in course["book"]["log"]]
        )
