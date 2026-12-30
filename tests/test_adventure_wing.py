"""Signed, matched openings. Keep a missing report distinct from a failed goal."""

import csv
import json
import unittest
from collections import Counter
from copy import deepcopy

from strength.adventure import grid_policy as grid
from strength.adventure import wing_count as review
from strength.adventure import wing_report as report

ROOT = report.PUBLIC
AU = report.staff.AU


def load(label, **test):
    with (ROOT / (label + ".csv")).open(encoding="utf-8-sig") as f:
        return [r for r in csv.DictReader(f) if all(r[k] == v for k, v in test.items())]


def lookup(n):
    # Use the true engine order. The public summary groups differently.
    _, table, pool = report.ledger.parse(ROOT, n)
    return table, pool


class Flight(unittest.TestCase):
    def test_original_checkers_and_results_remain_bound(self):
        from strength.adventure import study_sources

        signed = json.loads((ROOT / "summary.json").read_bytes())
        self.assertEqual(sorted(signed["checkers"]), list(report.CHECKERS))
        self.assertEqual(len(report.CHECKERS), 16)
        current = study_sources.verify_programs(signed, "checkers")
        replay = signed | {"checkers": current}
        study_sources.check_receipt(signed, replay, "checkers")
        for change in (
            {"checkers": current | {"wing_audit.py": "0" * 64}},
            {"checkers": current | {"wing_grip.py": "0" * 64}},
            {"records": signed["records"] - 1},
        ):
            with self.assertRaises(ValueError):
                study_sources.check_receipt(signed, replay | change, "checkers")

    def test_full_reconstruction(self):
        v = report.verify()
        self.assertEqual(v["grid"], {"primary": "square", "quarantined": {}})
        self.assertEqual(v["records"], 3776)
        self.assertFalse(v["rankEligible"])
        self.assertEqual(
            v["cases"],
            {
                "bard": 624,
                "muster": 1928,
                "transfer": 646,
                "sensor": 256,
                "reserve": 128,
                "care": 128,
                "posts": 66,
            },
        )

    def test_catalog_preserves_ceilings_and_variants(self):
        rows = load("leads")
        self.assertEqual(len({r["identity"] for r in rows}), 574)
        self.assertEqual(
            Counter(r["kind"] for r in rows),
            Counter(profile=3408, named=16, **{"outside-career": 4}),
        )
        school = [r for r in rows if r["identity"] == AU]
        self.assertEqual(len(school), 12)
        for r in school:
            self.assertIn("Polymorph", r["known"].split("|"))
            self.assertNotIn("Arcane Eye", r["known"].split("|"))
            self.assertIn("Arcane Eye", r["shortBook"].split("|"))
        builds = [r for r in rows if r["kind"] == "named"]
        self.assertEqual(len({r["identity"] for r in builds}), 15)
        self.assertEqual(
            len([r for r in builds if "Arcane Eye" in r["known"].split("|")]), 1
        )

    def test_saw_relay_and_actual_installation_are_separate(self):
        for kind, role, plan, expected in [
            ("transfer", "Druid", "quiet", [39, 24, 7]),
            ("transfer", report.staff.MOON, "quiet", [39, 33, 9]),
            ("transfer", AU, "survey", [10, 10, 4]),
            ("sensor", AU, "eye", [42, 42, 19]),
            ("sensor", "Wizard", "eye", [42, 42, 19]),
        ]:
            (row,) = load("summary", grid="square", study=kind, seat=role, plan=plan)
            self.assertEqual(
                [int(row[k]) for k in ("saw", "report", "installed")], expected
            )
        for row in load("cases", study="transfer", plan="missing"):
            self.assertEqual(
                [row[k] for k in ["saw", "marked", "report", "contact", "installed"]],
                ["1", "1", "1", "0", "0"],
            )
        self.assertEqual(len(load("pairs")), 896)
        self.assertEqual(len(load("pairs", grid="square", referenceInstall="1")), 7)

    def test_both_clocks_and_healing_cost(self):
        rows = load("recovery", grid="square")
        self.assertEqual(len(rows), 64)
        self.assertEqual(
            [
                sum(x[k] == "installed" for x in rows)
                for k in ("flight", "both", "withCare", "eye")
            ],
            [4, 13, 15, 19],
        )
        healed = [
            x for x in rows if x["both"] != "installed" and x["withCare"] == "installed"
        ]
        self.assertEqual(
            [(v["seed"], v["before"], v["after"]) for v in healed],
            [("316412009", "39", "49"), ("326412007", "41", "49")],
        )
        self.assertTrue(all(x["equalWait"] == x["both"] == "stranded" for x in healed))
        self.assertTrue(
            all(x["rank1"] == x["rank2"] == x["rank3"] == "installed" for x in healed)
        )
        self.assertEqual(len(load("cases", plan="without-known")), 4)
        for v in load("cases", study="muster"):
            if v["plan"].startswith("without-"):
                self.assertEqual(v["stage"], "no-grant")

    def test_broken_coordinates_and_repeated_steps_fail(self):
        _, pool = lookup("transfer")
        row = next(
            v
            for v in pool
            if isinstance(v, dict) and v.get("marks") and v["outcome"] == "reported"
        )
        review.budget("square", row)
        for bad in ("height", "missing", "dash", "body"):
            x = deepcopy(row)
            if bad == "height":
                x["marks"][0]["to"][2] += 5
            if bad == "missing":
                x["marks"].pop()
            if bad == "dash":
                next(a for a in x["actions"] if a[3] == "dash")[4] = "free"
            if bad == "body":
                x["legs"][3][3] += 5
            with self.assertRaises((ValueError, StopIteration, IndexError)):
                review.budget("square", x)

    def test_no_telepathy_or_unearned_retry(self):
        row = next(r for r in load("measurement", grid="square", plan="missing"))
        self.assertEqual((row["relay"], row["outcome"]), ("0", "reported"))
        for m in grid.MODES:
            v = report.vicinity(m)
            blocked = [x for x in v if x["fromSite"] == "cove" and x["otherBlocked"]]
            self.assertEqual(len(blocked), 2)
            exact = next(
                x
                for x in v
                if x["fromSite"] == "trail-30" and not x["east"] and not x["south"]
            )
            self.assertEqual(exact["feet"], 380 if m == "square" else 500)
            self.assertEqual(
                sum(x["outside"] for x in v if x["fromSite"] == "trail-30"),
                0 if m == "square" else 4,
            )

    def test_wrong_form_or_unseen_target_rejected(self):
        _, pool = lookup("muster")
        r = next(
            t
            for t in pool
            if isinstance(t, dict)
            and t.get("watch")
            and t["outcome"] == "reported"
            and t["report"]["role"] == "Druid"
        )
        # Stable first returning role for this particular block of the fixed schedule.
        self.assertEqual(r["join"]["at"], r["legs"][101][1])
        seed = 316412004
        cfg = report.ledger.roster.DEFAULT
        review.discipline("square", seed, r, cfg)
        for change in ("count", "evidence", "free", "mind", "see"):
            v = deepcopy(r)
            if change == "count":
                v["wild"] += 1
            if change == "evidence":
                v["report"]["state"]["source"] = "wild"
            if change == "free":
                v["watch"][0]["hit"]["amount"] -= 1
            if change == "mind":
                v["report"]["state"]["mental"][0] = -4
            if change == "see":
                v["watch"][0]["last"] = 17
            with self.assertRaises(ValueError):
                review.discipline("square", seed, v, cfg)

    def test_every_inward_contact_rechecked_without_picking_winners(self):
        peers = load("contacts")
        self.assertEqual(len(peers), 66)
        heard = [r for r in peers if r["control"] == "heard"]
        self.assertEqual(len(heard), 12)
        self.assertTrue(
            all(
                r["post"] == "B2"
                and r["scout"] == "seen-in-B6"
                and not int(r["contact"])
                for r in heard
            )
        )
        group = [
            r
            for r in peers
            if r["grid"] == "square" and r["seat"] == AU and r["control"] == "ordinary"
        ]
        self.assertEqual(len(group), 7)
        self.assertEqual(sum(int(v["saw"]) for v in group), 2)
        self.assertEqual(
            [v["seed"] for v in group if v["installed"] == "1"], ["316412012"]
        )

    def test_relay_requires_the_same_listener_and_source(self):
        table, pool = lookup("transfer")
        ids = next(x for x in table if x[2] is not None)
        item = report.ledger.restore(
            "transfer",
            ("Druid", "survey", {"world": {"seed": 316412004}, "label": "working"}),
            ids,
            pool.__getitem__,
        )
        entry = item["visit"].get("first", item["visit"])["prior"]["next"]
        report_entry = item["route"]["picture"]["report"]
        self.assertEqual(report_entry["id"], entry["shared"]["report"])
        self.assertEqual(entry["shared"]["feet"], [-215, -380, 0])
        entry["shared"]["report"] = "not-an-action"
        with self.assertRaisesRegex(ValueError, "lost messenger"):
            review.transfer("square", "Druid", {}, item)

    def test_range_and_recall_require_separate_evidence(self):
        rows = load("summary", study="bard", plan="far")
        self.assertEqual(
            [(v["grid"], int(v["contact"])) for v in rows],
            [("square", 10), ("square", 10), ("alternating", 0), ("alternating", 0)],
        )
        self.assertEqual(
            len(
                load(
                    "cases",
                    study="bard",
                    plan="far",
                    grid="alternating",
                    stage="no-jump",
                )
            ),
            20,
        )
        self.assertEqual(
            len(load("cases", study="bard", plan="glance", stage="insufficient")), 40
        )
        self.assertEqual(
            len(load("cases", study="bard", plan="unseen", stage="insufficient")), 40
        )
