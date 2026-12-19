import csv
import json
import unittest
from collections import defaultdict
from copy import deepcopy
from fractions import Fraction
from unittest.mock import patch

from strength import table_preview
from strength.adventure import retry_audit as audit
from strength.adventure import retry_report as report
from strength.adventure import retry_review as checks


def read(name):
    with (report.PUBLIC / (name + ".csv")).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def records(name):
    with (report.PUBLIC / (name + ".jsonl")).open(encoding="utf8") as f:
        yield from map(json.loads, f)


class Retry(unittest.TestCase):
    def test_full_replay(self):
        self.addCleanup(report.run.prior.inputs.cache_clear)
        summary = report.verify()
        self.assertEqual(summary["grid"], {"primary": "square", "quarantined": {}})
        self.assertFalse(summary["rankEligible"])
        self.assertEqual(sum(summary["runs"].values()), 4149)
        self.assertEqual(
            sum(summary["field"].values()) + summary["field"]["immediatePairs"], 7417
        )

    def test_exact_first_success_including_remaining_time(self):
        for n in (1, 2, 3, 5):
            row = report.geometric(7, 15, 6, n)
            p = 1 - Fraction(7, 20) ** n
            self.assertEqual(Fraction(row["success"]), p)
            self.assertEqual(
                Fraction(row["time"]), 6 * sum(Fraction(7, 20) ** i for i in range(n))
            )
            self.assertEqual(sum(map(Fraction, row["totals"].values())), p)
            self.assertEqual(Fraction(row["totals"]["15"]), p / 13)
        self.assertEqual(report.geometric(-1, 20, 6)["status"], "impossible")
        self.assertEqual(report.geometric(7, 15, 6)["time"], "120/13")
        self.assertEqual(report.geometric(17, 15, 6)["time"], "6")
        with self.assertRaises(ValueError):
            report.geometric(3, 15, 0)

    def test_complete_parties_and_paired_starts(self):
        rows = read("openings")
        by = defaultdict(dict)
        for x in rows:
            self.assertNotIn(
                x["mode"],
                by[
                    tuple(
                        x[n] for n in ("grid", "team", "seat", "plan", "seed", "kind")
                    )
                ],
            )
            by[tuple(x[n] for n in ("grid", "team", "seat", "plan", "seed", "kind"))][
                x["mode"]
            ] = x
        self.assertEqual(len(by), 3328)
        self.assertEqual(len(rows), 6656)
        self.assertEqual(sum(a["short"]["reused"] == "0" for a in by.values()), 802)
        for block in by.values():
            a, b = block["usual"], block["short"]
            self.assertEqual(b["fork"], a["fork"])
            self.assertLessEqual(int(b["lead"]), 2)
            self.assertLessEqual(int(b["depart"]), 2)
            if b["reused"] == "1":
                self.assertTrue(
                    all(b[k] == v for k, v in a.items() if k not in ("mode", "reused"))
                )
            else:
                self.assertTrue(max(int(a["lead"]), int(a["depart"])) >= 3)
                self.assertIn(b["end"], ("first-hide-window", "not-hidden", "declined"))
        foot = [x for x in rows if x["kind"] == "foot" and x["mode"] == "usual"]
        self.assertEqual(len(foot), 512)
        self.assertEqual(sum(int(x["reached"]) for x in foot), 244)
        self.assertEqual(max(int(x["depart"]) for x in foot), 10)
        self.assertEqual(sum(int(x["afterRelay"]) for x in foot), 0)

    def test_no_roll_shopping_or_unpaid_time(self):
        files = report.controls.signed(report.PUBLIC, "foot")
        k, j, r = next(
            (k, j, r)
            for k, j, r in report.archive.restore(files, "foot")
            if r["route"] and len(r["route"]["hideLog"]) >= 3
        )
        audit.audit(k, j, r)
        for bad in ("sequence", "at", "signal"):
            v = deepcopy(r)
            e = next(x for x in v["retry"] if x["target"] == "foot")
            e[bad] = "success" if bad == "signal" else e[bad] + 1
            with self.assertRaises(ValueError):
                audit.audit(k, j, v)

    def test_held_out_and_shared_delivery(self):
        g = read("groups")
        for batch in ("prior", "check"):
            a = {
                (r["plan"], r["mode"]): r
                for r in g
                if r["grid"] == "square"
                and r["kind"] == "air"
                and r["batch"] == batch
                and "Moon" in r["seat"]
            }
            self.assertEqual(a["plain", "usual"]["installed"], "17")
            self.assertEqual(a["plain", "short"]["installed"], "10")
            self.assertEqual(a["aura", "usual"]["installed"], "23")
            self.assertEqual(a["aura", "short"]["installed"], "23")
        continued = [
            x for x in read("openings") if x["relay"] == "1" and x["mode"] == "usual"
        ]
        self.assertEqual(len(continued), 3)
        self.assertEqual({x["seed"] for x in continued}, {"356412031"})
        self.assertTrue(
            all(x["installed"] == "0" and x["afterRelay"] == "1" for x in continued)
        )

    def test_ambiguous_search_and_visible_latch(self):
        sample = list(records("trained"))
        self.assertTrue(
            all(
                sum(e[2] == "investigate" for e in x["checks"]) == 1
                for x in sample
                if x["search"] == "unknown"
            )
        )
        x = next(x for x in sample if sum(a[2] == "unlatch" for a in x["checks"]) > 1)
        y = deepcopy(x)
        y["checks"][-1][5] = 3
        with self.assertRaises(ValueError):
            checks.museum("trained", y)
        self.assertTrue(any(row["received"] for row in sample))
        self.assertTrue(
            any(row["state"] == "followed" and not row["received"] for row in sample)
        )

    def test_impossible_door_does_not_draw_dice(self):
        rows = list(records("bar"))
        self.assertEqual(len(rows), 7)
        self.assertTrue(
            all(
                len(row["attempts"]) == 4 and all(e[3] is None for e in row["attempts"])
                for row in rows
            )
        )
        rows[0]["attempts"][0][3] = 20
        with self.assertRaises(ValueError):
            checks.door(rows[0])

    def test_physical_consequences(self):
        v = next(
            x for x in records("2E") if any(len(a["rows"]) > 1 for a in x["phases"])
        )
        q = next(a for a in v["phases"] if len(a["rows"]) > 1)
        q["rows"][0][2] = q["rows"][0][1]
        with self.assertRaises(ValueError):
            checks.gate(v)
        r = next(x for x in records("4E") if len(x["attempts"]) > 10)
        checks.rod(r)
        r["checks"][0][-2] = 1
        with self.assertRaises(ValueError):
            checks.rod(r)
        self.assertTrue(any(x["denied"] for x in records("treaty")))

    def test_leaving_on_time_is_not_death_credit(self):
        blocks = defaultdict(dict)
        for x in read("workshop"):
            k = tuple(x[n] for n in ("seed", "layout", "control", "plan"))
            blocks[k][x["policy"]] = x
        self.assertEqual(len(blocks), 768)
        for b in blocks.values():
            self.assertEqual(len(b), 6)
            for frozen in ("usual", "short"):
                actual, quick = b[frozen], b["move-" + frozen]
                self.assertEqual(
                    int(actual["moved"]) + int(actual["proof"]), int(quick["moved"])
                )
                self.assertEqual(actual["verified"], quick["observed"])
                self.assertEqual(actual["slots"], quick["slots"])
        self.assertEqual(sum(int(x["usual"]["proof"]) for x in blocks.values()), 50)
        self.assertEqual(
            sum(
                int(x["usual"]["dead"]) - int(x["move-usual"]["dead"])
                for x in blocks.values()
            ),
            52,
        )

    def test_page_separates_plans_and_both_substitutes(self):
        data = table_preview.dataset()
        trial = data["retry"]
        self.assertEqual(set(trial["cove"]), set(data["groups"]))
        self.assertEqual(len(trial["shop"]), 5)
        for key, arms in trial["cove"].items():
            self.assertEqual(
                len(arms["base"]["usual"]["ref"]), 1 if "/fixed/" in key else 2
            )
            self.assertEqual("step" in arms, "/mixed/moon/" in key)
        with (
            patch.object(table_preview, "sha", return_value="stale"),
            self.assertRaises(ValueError),
        ):
            table_preview.retry_results(report.PUBLIC, data["groups"])
