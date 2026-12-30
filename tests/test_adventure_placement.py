import csv
import unittest
from collections import Counter, defaultdict
from copy import deepcopy
from unittest.mock import patch

from strength import table_preview
from strength.adventure import placement_audit as audit
from strength.adventure import placement_follow as follow
from strength.adventure import placement_report as report


def read(table):
    with (report.PUBLIC / (table + ".csv")).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def start(tag):
    data = report.controls.signed(report.PUBLIC, tag)
    return next(report.archive.restore(data, tag))


class Placement(unittest.TestCase):
    def test_every_published_byte(self):
        self.addCleanup(report.trial.inputs.cache_clear)
        header = report.verify()
        self.assertEqual(header["fixed"], {"square": 257, "alternating": 262})
        self.assertEqual(header["grid"], {"primary": "square", "quarantined": {}})
        self.assertFalse(header["rankEligible"])
        self.assertEqual(sum(header["runs"].values()), 3712)

    def test_a_real_point_is_required(self):
        self.assertEqual(len(read("positions")), 175)
        for h in (0, 5):
            for p in ((170, 85, h), (165, 90, h)):
                self.assertEqual(audit.corners(p, audit.STONE), ())
                self.assertEqual(len(audit.corners(p, audit.EDGE)), 1)
            self.assertEqual(len(audit.corners((165, 95, h), audit.STONE)), 2)
        self.assertEqual(len(audit.corners((160, 90, 0), audit.STONE)), 2)

    def test_unchanged_decision_and_paired_denominators(self):
        for table, n in (("episodes", 1024), ("walkers", 512)):
            grouped = defaultdict(dict)
            for x in read(table):
                k = report.prior.key(x)
                self.assertNotIn(x["site"], grouped[k])
                grouped[k][x["site"]] = x
            self.assertEqual(len(grouped), n)
            for k, items in grouped.items():
                self.assertEqual(
                    set(items),
                    {"center", "edge", "in", "out"}
                    if k[2] == audit.moon.staff.MOON
                    else {"center", "edge"},
                )
                self.assertEqual(
                    len({(x["early"], x["choice"], x["left"]) for x in items.values()}),
                    1,
                )
                self.assertEqual(items["edge"]["miss"], "0")
                for a, x in items.items():
                    self.assertEqual(
                        int(x["miss"]), int(a != "edge" and x["early"] == "1")
                    )
                    self.assertGreaterEqual(
                        int(x["paid"]), int(x["miss"]) + int(x["checked"])
                    )
                    self.assertEqual(
                        int(x["jump"]), int(x["arrived"]) if a in report.STEP else 0
                    )
                    if table == "episodes":
                        self.assertEqual(
                            int(x["installed"]) - int(x["guard"]), int(x["netGuard"])
                        )
                        self.assertEqual(
                            int(x["installed"]) - int(x["guide"]), int(x["netGuide"])
                        )
                        self.assertEqual(
                            int(x["watched"]),
                            int(x["timed"]) + int(x["sightGain"]) - int(x["sightLoss"]),
                        )

    def test_no_free_or_hidden_knowledge(self):
        k, _, r = start("air")
        x = deepcopy(r)
        plan = next(a for a in x["carrierTest"]["room"]["events"] if a["op"] == "plan")
        plan["facts"]["location"] = audit.STONE
        with self.assertRaises(ValueError):
            audit.decision(k[0], x, True)
        e = next(
            a for a in r["carrierTest"]["room"]["events"] if a["op"] == "inside-check"
        )
        receipt = next(a for a in r["carrierTest"]["timeline"] if a[1] == e["token"])
        receipt[4] = "free"
        with self.assertRaises(ValueError):
            audit.observation(k[0], r, True, plan, k[-1])

    def test_no_unpaid_jump(self):
        k, j, r = start("moon")
        leap = next(e for e in r["carrierTest"]["room"]["events"] if e["op"] == "leap")
        leap["charges"] = leap["old"]
        with self.assertRaises(ValueError):
            audit.check_step(k[0], j, r, k[-1])

    def test_no_extra_turn_or_better_stealth_roll(self):
        k, _, r = start("window")
        follow.appointment(k, r)
        x = deepcopy(r)
        x["route"]["clockPlan"]["due"] += 6
        with self.assertRaises(ValueError):
            follow.appointment(k, x)
        r["route"]["hides"][-1]["dc"] = None
        with self.assertRaises(ValueError):
            follow.hide(r, "window")

    def test_real_clock_complete_contacts(self):
        banks = read("clock")
        self.assertEqual(len({x["seed"] for x in banks}), 23)
        self.assertEqual(len(banks), 161)
        self.assertTrue(
            all(
                2 < int(x["tries"]) <= int(x["budget"])
                and int(x["pass"]) <= int(x["due"])
                for x in banks
            )
        )
        self.assertEqual(len(read("sightings")), 176)
        self.assertTrue(
            all(int(x["action"]) >= int(x["at"]) for x in read("sightings"))
        )
        tx = read("exits")
        self.assertEqual(Counter(x["attempt"] for x in tx), {"dash": 161, "hide": 161})
        self.assertEqual(sum(int(x["ready"]) - int(x["relay"]) for x in tx), 8)
        self.assertEqual(sum(int(x["readySplit"]) for x in tx), 42)
        self.assertTrue(
            all((x["readySplit"] == "1") == bool(x["marginIfSafe"]) for x in tx)
        )

    def test_only_actual_self_rescues(self):
        f = read("falls")
        outcomes = Counter(x["pressure"] for x in f if x["condition"] == "awake")
        self.assertEqual(outcomes, {"quiet": 84, "spores": 35})
        w = read("wake")
        self.assertEqual(Counter(x["pressure"] for x in w), outcomes)
        self.assertEqual(sum(int(x["trade"]) for x in w), 38)
        self.assertFalse(any(int(x["again"]) and int(x["installed"]) for x in w))
        k, _, r = start("revive")
        r["route"]["second"]["clockAtWake"] += 6
        with self.assertRaises(ValueError):
            follow.rise(k, r)

    def test_real_handoffs_cover_and_contact(self):
        k, j, r = start("witness")
        follow.transfer(k[0], r)
        follow.volley(k[0], j, r)
        r["escape"]["log"][0]["cover"] += 2
        with self.assertRaises(ValueError):
            follow.volley(k[0], j, r)
        r["route"]["lookout"]["windows"][-1]["dc"] = 22
        with self.assertRaises(ValueError):
            follow.witness(k, r)

    def test_projection_is_not_a_best_of(self):
        page = table_preview.dataset()
        self.assertEqual(len(page["placement"]), 16)
        self.assertEqual(sum(map(len, page["placement"].values())), 48)
        with (
            patch.object(table_preview, "sha", return_value="stale"),
            self.assertRaises(ValueError),
        ):
            table_preview.placement(report.PUBLIC, page["recognition"])

    def test_moving_less_still_allows_an_enemy_turn(self):
        rows = read("movement")
        self.assertEqual(len(rows), 650)
        self.assertEqual(sum(int(x["hold"]) for x in rows), 280)
        self.assertEqual(sum(bool(x["closeFeet"]) for x in rows), 41)
        for x in rows:
            if not x["closeFeet"]:
                self.assertTrue(
                    all(
                        x[n] == x["pursuit" + n.title()]
                        for n in ("end", "strikes", "installed", "uses", "down")
                    )
                )
        (row,) = [
            x
            for x in rows
            if x["site"] == "pace"
            and x["seed"] == "326412014"
            and x["plan"] == "plain"
            and x["grid"] == "square"
        ]
        self.assertEqual(
            [row[k] for k in ("stop", "plannedEnd", "remaining", "closeFeet")],
            ["22", "26", "20", "10"],
        )
        self.assertEqual(
            [
                row[k]
                for k in ("reachBank", "installed", "pursuitDown", "pursuitInstalled")
            ],
            ["1", "1", "1", "0"],
        )

    def test_fallback_requires_one_complete_other_grid(self):
        def see(m, k, error):
            report.grid.consistent(not error, "contradictory ray")

        sample = {"square": {0: True, 1: False}, "alternating": {0: False, 1: False}}
        result = report.grid.choose(sample, see)
        self.assertEqual(result["primary"], "alternating")
        self.assertEqual(list(result["quarantined"]), ["square"])
        sample["alternating"][1] = True
        with self.assertRaises(report.grid.RangeConflict):
            report.grid.choose(sample, see)

    def test_early_cutoffs_are_visible_and_do_not_authorize_retries(self):
        rows = read("episodes")
        for grid, second in (("square", 18), ("alternating", 21)):
            base = [
                r
                for r in rows
                if r["grid"] == grid
                and r["site"] == "center"
                and r["seat"] == audit.moon.staff.MOON
            ]
            for plan in ("plain", "aura"):
                starts = [r for r in base if r["plan"] == plan]
                self.assertEqual(len(starts), 128)
                for event, n in (("first-hide-window", 24), ("declined", second)):
                    cases = [r for r in starts if r["end"] == event]
                    self.assertEqual(len(cases), n if plan == "plain" else 0)
                    self.assertTrue(
                        all(
                            r["choice"] == "earlier"
                            and r["arrived"] == "0"
                            and r["paid"] == "0"
                            for r in cases
                        )
                    )
