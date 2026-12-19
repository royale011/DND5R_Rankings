import csv
import unittest
from collections import Counter
from fractions import Fraction
from unittest.mock import patch

from strength import table_preview
from strength.adventure import cavern_archive as archive
from strength.adventure import cavern_audit as audit
from strength.adventure import cavern_crossing as bank
from strength.adventure import cavern_fall as fall
from strength.adventure import cavern_metrics as metrics
from strength.adventure import cavern_report as study
from strength.adventure import cavern_sound as sound


def read(name):
    with (study.PUBLIC / (name + ".csv")).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


class ScoutPolicy(unittest.TestCase):
    def test_first_chance(self):
        event = {
            "hp": 70,
            "buffer": 0,
            "charges": 2,
            "boost": 10,
            "homeward": False,
            "marked": False,
            "seen": 390,
            "path": 510,
            "peak": 13,
        }
        policy = {"call": "judged", "reserve": 1, "caution": 1}
        first, when = audit.decision(event, policy, (600, False))
        self.assertTrue(first["renew"])
        self.assertFalse(first["retreat"])
        self.assertIsNone(when)
        event.update(marked=True, homeward=True, hp=10, peak=70, charges=1)
        last, when = audit.decision(event, policy, (455, True))
        self.assertTrue(last["urgent"] and last["renew"])
        self.assertEqual(when, "end")

    def test_no_phantom_hearing(self):
        r = sound.sound("square", 366412002, 42, 41204, True)
        self.assertEqual((r["range"], r["home"]), (550, 455))
        self.assertTrue(sound.heard(r, "home"))
        r = sound.sound("square", 326412018, 42, 41204, True)
        self.assertFalse(sound.heard(r, "home"))
        self.assertTrue(sound.heard(r, "vault-assassin/0"))
        c = sound.chances("square", 42, 5)
        self.assertGreater(c["vaultOnlyVsShore"], c["toShore"])
        self.assertEqual(c["toShore"] + c["vaultOnlyVsShore"], c["toVault"])

    def test_death_and_stability_are_distinct(self):
        self.assertEqual(
            fall.survival(2, 2, False),
            (Fraction(9, 20), Fraction(10, 20), Fraction(1, 20)),
        )
        self.assertEqual(
            fall.survival(2, 2, True), (Fraction(9, 20), Fraction(11, 20), 0)
        )
        for a in range(4):
            for b in range(3):
                self.assertEqual(sum(fall.survival(a, b, True)), 1)

    def test_signed_changes_can_cancel(self):
        data = []
        for i in range(64):
            for arms in metrics.INFO.values():
                for arm in arms:
                    x = dict.fromkeys(metrics.METRICS, 0)
                    if i in (5, 6) and arm == "open-first":
                        x["slots"] = 1 if i == 5 else 0
                    elif i == 6 and arm == "open":
                        x["slots"] = 1
                    data.append(
                        dict(
                            x,
                            team="fixed",
                            seat="Druid",
                            plan="survey",
                            grid="square",
                            batch="check",
                            seed=i,
                            arm=arm,
                        )
                    )
        table, details = metrics.interactions(data)
        row = next(r for r in table if r["from"] == "B" and r["metric"] == "slots")
        self.assertEqual(
            [row[k] for k in ("positive", "negative", "magnitude", "sum")], [1, 1, 2, 0]
        )
        self.assertEqual({v["seed"] for v in details}, {5, 6})

    def test_history_hash_is_not_a_wildcard(self):
        history = {"initial": {"prior": "a" * 64, "hp": 7}}
        x = {
            "first": history,
            "visit": {"prior": {"initial": dict(history["initial"])}},
        }
        y = bank.receipt(x)[0]
        self.assertEqual(
            y, bank.receipt({"first": history, "visit": {"prior": history}})[0]
        )
        self.assertIn("prior", history["initial"])
        x["first"]["initial"]["hp"] = 8
        self.assertNotEqual(y, bank.receipt(x)[0])
        x["first"]["initial"]["prior"] = "b" * 64
        with self.assertRaises(ValueError):
            bank.receipt(x)


class CaveRecords(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = study.verify()

    def test_roster(self):
        self.assertFalse(self.s["rankEligible"])
        self.assertEqual(self.s["grid"], {"primary": "square", "quarantined": {}})
        self.assertEqual(
            (self.s["openings"], self.s["exposed"], self.s["controls"]),
            (128, 1226, 122),
        )
        self.assertEqual(
            [self.s["runs"][n] for n in ("ordinary", "paired", "muted", "bank")],
            [1226, 2056, 402, 122],
        )
        self.assertEqual(self.s["runs"]["watch"], len(read("watch")))
        rows = read("cases")
        self.assertEqual(len(rows), self.s["rows"])
        self.assertEqual(Counter(r["used"] for r in rows)["ran"], len(read("windows")))
        self.assertTrue(all(r["installed"] == "" for r in rows if r["team"] == "mixed"))
        self.assertEqual(sum(r["arm"] == "quiet" for r in rows), 2048)

    def test_no_free_movement(self):
        rows = read("motion")
        self.assertEqual(
            Counter((v["grid"], v["priorUnused"], v["fixedUnused"]) for v in rows),
            {("square", "0", "0"): 570, ("alternating", "55", "0"): 656},
        )
        self.assertFalse(
            any(r["control"] != "replay" for r in rows if r["grid"] == "alternating")
        )
        for v in read("crossing"):
            if v["arrived"] == "1":
                self.assertEqual(int(v["stopped"]), int(v["need"]) > int(v["budget"]))
                self.assertEqual(
                    v["after"], "31" if v["stopped"] == "1" else v["before"]
                )

    def test_pairing(self):
        for r in read("matched"):
            self.assertEqual(
                int(r["gain"]) - int(r["loss"]),
                int(r["ordinary"]) - int(r["reference"]),
            )
            self.assertEqual(
                int(r["protectionChange"]) + int(r["callChange"]),
                int(r["decisionChange"]),
            )
        for r in read("reuse"):
            self.assertFalse(r["samePolicyPath"] == "1" and r["sameReceipt"] != "1")
        self.assertEqual(len(read("reuse")), 1464)
        self.assertEqual(len(read("matched")), 1024)
        self.assertTrue(all(int(r["n"]) == 64 for r in read("cross")))

    def test_scout_and_substitute_are_separate(self):
        data = table_preview.dataset()
        self.assertEqual(len(data["scout"]), 32)
        for k, v in data["scout"].items():
            if "/mixed/" in k:
                self.assertNotIn("net", v)
            else:
                self.assertEqual(
                    v["reference"], data["groups"][k]["standard"]["reference"]
                )
        v = [r for r in read("windows") if r["arm"] == "ordinary"]
        self.assertEqual(sum(int(r["urgentNoUses"]) for r in v), 22)
        self.assertTrue(all(not int(r["furtherHits"] or 0) for r in v))
        self.assertTrue(all(not int(r["heardBeforeDown"]) for r in v))
        self.assertTrue(all(x["paidEscape"] == "0" for x in read("falls")))
        self.assertTrue(
            all(x["orderOpen"] == "0" for x in read("falls") if x["arm"] == "ordinary")
        )

    def test_reject_corrupt_or_incomplete_input(self):
        data = archive.read(study.PUBLIC, "bank")
        f = next(k for k in data if k.startswith("bank-"))
        data[f] += b" "
        with self.assertRaises(ValueError):
            next(archive.restore(data, "bank"))
        with (
            patch.object(table_preview, "sha", return_value="tampered"),
            self.assertRaises(ValueError),
        ):
            table_preview.scout_results({}, study.PUBLIC)
