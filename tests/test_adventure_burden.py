import csv
import gzip
import json
import math
import unittest
from collections import Counter
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from strength.adventure import burden_audit as audit
from strength.adventure import burden_report as report
from strength.adventure import burden_room as rooms
from strength.adventure import burden_sheets as stock
from strength.adventure import burden_shield as reactions
from strength.adventure import grid_policy as grid
from strength.adventure import life_trial
from strength.adventure.validation import digest


def records(name):
    with (report.PUBLIC / (name + ".csv")).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def saved(name):
    return json.loads(
        gzip.decompress((report.PUBLIC / (name + ".json.gz")).read_bytes())
    )


class Equipment(unittest.TestCase):
    def test_no_virtual_armor_or_cash(self):
        for cls in (*stock.HELPERS, *stock.stats()):
            for lv in stock.LEVELS:
                b = stock.kit(cls, lv)
                self.assertEqual(b["normal100"], b["strength"] * 1500)
                self.assertGreaterEqual(b["unissuedCp"], 0)
                self.assertEqual(
                    b["openingCp"] + b["extraCp"],
                    sum(e[1] for e in b["spent"]) + b["coins"] * 100 + b["unissuedCp"],
                )
                self.assertEqual(
                    b["load100"], sum(e[-1] for e in b["items"]) + b["coins"] * 2
                )
                self.assertLessEqual(b["load100"], b["normal100"])
        self.assertEqual(stock.kit("Ref", 4)["armor"], "Scale Mail")
        self.assertEqual(stock.kit("Ref", 5, higher=False)["armor"], "Scale Mail")
        self.assertEqual(stock.kit("Ref", 5)["armor"], "Breastplate")
        self.assertEqual(stock.kit("Ref", 5)["baseAC"], 16)
        self.assertEqual(
            stock.kit("Ref", 17, "scale")["load100"] - stock.kit("Ref", 17)["load100"],
            2500,
        )
        self.assertEqual(
            stock.kit("Fighter", 17)["load100"]
            - stock.kit("Fighter", 17, "cache")["load100"],
            5500,
        )
        self.assertEqual(stock.kit("Wizard", 17)["baseAC"], 13)
        self.assertEqual(stock.item("Burglar's Pack")["hundredths"], 4200)
        with self.assertRaises(ValueError):
            stock.kit("Fighter", 17, "winners")

    def test_original_choices_survive_deduplication(self):
        lines = records("variants")
        self.assertEqual(len(lines), 1202)
        self.assertEqual(len({(r["role"], r["level"], r["hash"]) for r in lines}), 1065)
        amounts = Counter()
        for row in lines:
            amounts[row["role"], row["level"]] += float(row["familyWeight"])
            if row["unweighedItems"]:
                self.assertIn("unknown-weight", row["activation"])
        self.assertEqual(len(amounts), 280)
        self.assertTrue(all(math.isclose(n, 1) for n in amounts.values()))
        different = [
            r
            for r in lines
            if r["role"] == "Paladin" and r["level"] == "17" and r["family"] == "1"
        ]
        self.assertEqual({r["strength"] for r in different}, {"18", "19"})
        self.assertEqual(len({r["hash"] for r in different}), 1)
        self.assertEqual({r["carryLb"] for r in different}, {"270.0", "285.0"})

    def test_fixed_terms_and_outcomes(self):
        self.assertEqual(life_trial.SHARES, (5, 10, 15))
        fresh = records("fresh-teams")
        self.assertEqual(len(fresh), 12)
        cases = {(r["cost"], r["class"]): r for r in fresh}
        self.assertEqual(cases["normal", "Wizard"]["prepaid"], "1024")
        self.assertEqual(cases["normal", "Ref"]["hold"], "80")
        self.assertEqual(cases["normal", "Fighter"]["surge"], "80")
        self.assertEqual(cases["normal", "Barbarian"]["carry"], "80")
        self.assertEqual(cases["strict", "Fighter"]["hold"], "0")
        self.assertTrue(all(r["extraChecks"] == "0" for r in fresh))
        self.assertTrue(
            any(int(r["extraChecks"]) > 0 for r in records("initial-teams"))
        )
        self.assertTrue(
            all(int(r["extraChecks"]) == 0 for r in records("observed-teams"))
        )
        for day in ("fresh", "observed", "reactions"):
            for row in records(day + "-net"):
                for edge in ("Low", "High"):
                    expected = (
                        float(row["self" + edge]) + 3 * float(row["allies" + edge])
                    ) / 4
                    self.assertAlmostEqual(
                        expected, float(row["survival" + edge]), delta=0.000002
                    )
        gs = {(r["party"], r["cost"]): r for r in records("gate")}
        self.assertEqual(gs["reference", "normal"]["returned"], "50")
        self.assertEqual(gs["reference", "strict"]["returned"], "33")

    def test_paid_slots_and_reach(self):
        data = saved("fresh")[1]
        pick = next(x for x in data if x[0]["q"]["who"] == "Fighter")
        original = next(
            r for r in pick if any(e["type"] == "surge-dash" for e in r["effects"])
        )
        audit.room_result(original, "travel", "normal")
        for field, val in (("epoch", 0), ("prepaid", [])):
            changed = deepcopy(original)
            changed[field] = val
            with self.assertRaises(ValueError):
                audit.room_result(changed, "travel", "normal")
        for kind, field in (
            ("aid-lift", "equipment"),
            ("surge-dash", "remaining"),
            ("aid-route", "spent"),
        ):
            changed = deepcopy(original)
            next(z for z in changed["effects"] if z["type"] == kind)[field] += 1
            with self.assertRaises(ValueError):
                audit.room_result(changed, "travel", "normal")
        with self.assertRaises(ValueError):
            audit.room_result(original, "travel", "strict")
        with self.assertRaises(ValueError):
            audit.room_result(original, "cache", "normal")

    def test_fallback_is_for_an_entire_grid(self):
        s = saved("street")
        replay = next(
            t
            for t in s
            if t[1]["input"]["mode"] == "square"
            and any(m[-1] for m in t[1]["observation"]["geo"]["moves"])
        )
        move = next(m for m in replay[1]["observation"]["geo"]["moves"] if m[-1])
        move[10][0] -= 5
        _, audit0 = report.street_day(s)
        self.assertEqual(audit0["ruling"]["primary"], "alternating")
        alternate = next(t for t in s if t[1]["input"]["mode"] == "alternating")
        alternate[1]["observation"]["geo"]["ranges"][0][3] += 5
        with self.assertRaises(grid.RangeConflict):
            report.street_day(s)

    def test_sealed_report(self):
        meta = report.run(report.PUBLIC)
        self.assertFalse(meta["rankEligible"])
        self.assertEqual(
            meta["stats"]["street"]["ruling"], {"primary": "square", "quarantined": {}}
        )
        self.assertEqual(meta["stats"]["reactions"]["episodes"], 12288)
        self.assertEqual(meta["stats"]["fresh"]["episodes"], 6144)

    def test_cold_start_live_inventory_and_reaction(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "new"
            groups, runner = rooms.room.prepare(root)
            runner = rooms.room.base.seal(root, rooms.driver()) / "driver.mjs"
            verified = rooms.apply(
                groups["mass", "Cleric"], "Cleric", "travel", "normal"
            )
            base = rooms.requests("Cleric", 256, True)[:2]
            play = rooms.room.stone_days
            cold = play.jobs([*play.NODE, str(runner), str(verified)], base, 1, 2)
            meta, rows = saved("fresh")
            self.assertEqual(meta["batches"][0][3], verified.name)
            self.assertEqual(rows[0][:2], cold)
            del rows
            fired = reactions.version(verified, "hit")
            src = rooms.room.base.seal(root, reactions.driver()) / "driver.mjs"
            probe = play.jobs([*play.NODE, str(src), str(fired)], base, 1, 2)
            bundle = saved("reactions")[0][0]
            self.assertEqual(bundle[:3], ["hit", "Cleric", fired.name])
            self.assertEqual(probe, bundle[-1][:2])
            good = next(
                b
                for b in bundle[-1]
                if any(
                    e["type"] == "shield-response" and e["paid"] for e in b["effects"]
                )
            )
            audit.room_result(good, "travel", "normal", "hit")
            for field, value in [("paid", 0), ("disclosure", {"total": 19})]:
                b = deepcopy(good)
                event = next(
                    e
                    for e in b["effects"]
                    if e["type"] == "shield-response" and e["paid"]
                )
                event[field] = value
                with self.assertRaises(ValueError):
                    audit.room_result(b, "travel", "normal", "hit")
            self.assertEqual(digest(bundle[-1]), bundle[-2])
