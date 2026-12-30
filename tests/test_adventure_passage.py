"""Negative evidence tests and end-to-end reproduction of the two-room study."""

import csv
import unittest
from copy import deepcopy
from fractions import Fraction

from strength.adventure import passage_audit as audit
from strength.adventure import passage_choices as choices
from strength.adventure import passage_evidence as bank
from strength.adventure import passage_futures as futures
from strength.adventure import passage_report as report
from strength.adventure import passage_score as score
from strength.adventure import passage_timing as timing
from strength.adventure import passage_trials as run
from strength.adventure.validation import digest


def rows(name):
    with (bank.PUBLIC / name).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


class Passage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sample = {}
        for q, pair in bank.restore():
            if (
                "plain" in pair
                and not q["control"]
                and q["plan"] == "care"
                and (
                    (q["seed"] == 22146125 and q["layout"] == "apart")
                    or (
                        q["seed"] in [24430127, 24932440, 25977207]
                        and q["layout"] == "near"
                    )
                )
            ) or (
                q["seed"] == 22146110
                and not q["control"]
                and q["plan"] == "mass"
                and q["layout"] == "apart"
            ):
                cls.sample[q["seed"]] = q, pair
            elif "with" in pair and q["layout"] == "near" and not q["control"]:
                if "bonus" not in cls.sample and any(
                    e.get("extra")
                    for e in pair["with"]["main"]["base"]["observation"]["events"]
                ):
                    cls.sample["bonus"] = q, pair
                if "shut" not in cls.sample and q["blocked"]:
                    cls.sample["shut"] = q, pair
            if len(cls.sample) == 7:
                break

    def item(self, seed=22146125, order="hold", arm="plain"):
        q, pair = deepcopy(self.sample[seed])
        x = pair[arm]
        b = x["main"]
        _, refs = run.select(b)
        return q, b, x["result"].get(refs.get(order))

    def test_all_programmes_rebuild(self):
        meta = report.verify()
        self.assertIs(meta["rankEligible"], False)
        self.assertIsNone(meta["formalScore"])
        self.assertEqual(meta["routes"], (1568 + 800) * 2 * 8)
        self.assertEqual(meta["counts"]["plainReplays"], 3824)
        self.assertEqual(len(rows("net.csv")), (4 * 2 + 3 * 2) * 2 * 2 * 8)
        pairs = rows("pairs.csv")
        self.assertTrue(
            all(
                int(r["stopRollChanged"]) == 0
                for r in pairs
                if r["streams"] == "window"
            )
        )
        self.assertEqual(
            sum(
                int(r["gainedStop"]) + int(r["lostStop"])
                for r in pairs
                if r["streams"] == "shared" and r["cohort"] != "blocked"
            ),
            924,
        )

    def test_paid_achievement_remains_but_no_resurrection(self):
        for name in ("hold", "insist", "signal"):
            q, b, alt = self.item(order=name)
            before = digest(b)
            award = score.evaluate(q, name, b, alt)
            self.assertEqual(award.actual, 85 if name == "signal" else Fraction(85, 2))
            self.assertEqual(award.verified, 85)
            self.assertEqual(
                award.source, "actual" if name == "signal" else "immediate"
            )
            self.assertEqual(bool(award.proof), name != "signal")
            self.assertTrue(b["hold"]["observation"]["end"][0][3])
            self.assertEqual(alt["observation"]["end"][0][2], 3)
            self.assertEqual(before, digest(b))

    def test_full_price_of_later_care_survives(self):
        q, b, alt = self.item(25977207)
        a = score.evaluate(q, "hold", b, alt)
        self.assertEqual(a.verified - a.actual, score.DOOR)
        self.assertEqual(a.history, digest(b["hold"]["observation"]))
        self.assertEqual(
            b["hold"]["observation"]["paid"][-1][1:], ["cleric", 18, 1, "Healing Word"]
        )
        self.assertNotEqual(
            b["hold"]["observation"]["end"][1][7], alt["observation"]["end"][1][7]
        )

    def test_later_suppression_is_not_inherited(self):
        q, b, alt = self.item(22146110, "base")
        a = score.evaluate(q, "base", b, alt)
        self.assertTrue(alt["observation"]["objective"]["disabled"])
        self.assertFalse(b["base"]["observation"]["objective"]["disabled"])
        self.assertEqual(a.actual, 0)
        self.assertEqual(a.verified, score.DOOR)
        self.assertEqual(a.source, "last-attempt")

    def test_last_cast_cannot_share_a_dash(self):
        q, b, alt = self.item(24430127, "insist")
        a = score.evaluate(q, "insist", b, alt)
        self.assertEqual(a.actual, a.verified)
        self.assertEqual(a.actual, score.DOOR)
        self.assertEqual(a.source, "unproved")
        self.assertTrue(b["hold"]["observation"]["withdrawal"]["all"])
        with self.assertRaises(ValueError):
            score.evaluate(q, "insist", b, b["hold"])

    def test_no_cross_policy_union_or_other_party(self):
        q, b, alt = self.item(24932440, "base", "vessel")
        award = score.evaluate(q, "base", b, alt)
        self.assertEqual(award.verified, Fraction(115, 2))
        self.assertTrue(alt["observation"]["withdrawal"]["all"])
        self.assertTrue(alt["observation"]["objective"]["mageFree"])
        q["control"] = True
        with self.assertRaises(ValueError):
            score.evaluate(q, "base", b, alt)

    def test_bad_proof_or_arrival_cannot_earn(self):
        for key in (
            "sum",
            "now",
            "dash",
            "paid",
            "late",
            "different",
            "missing",
            "invented",
        ):
            q, b, alt = self.item()
            p = run.anchor("hold", alt)
            r = alt["observation"]
            if key == "sum":
                p["post"]["checksum"] = "f" * 64
            if key == "now":
                p["pre"] = "0" * 64
            if key == "dash":
                p["post"]["dash"] = True
            if key == "paid":
                r["paid"] = []
            if key == "late":
                r["withdrawal"]["arrivals"][-1]["at"] = 30
            if key == "different":
                r["orders"][p["n"]][4] = "other"
            if key == "missing":
                alt = None
            if key == "invented":
                r["withdrawal"]["arrivals"].append(r["withdrawal"]["arrivals"][0])
            with self.subTest(key=key), self.assertRaises(ValueError):
                score.evaluate(q, "hold", b, alt)

    def test_shut_door_and_foreign_goal(self):
        q, b, alt = self.item("shut", arm="with")
        self.assertFalse(score.evaluate(q, "hold", b, alt).proof)
        q["day"] = "1E"
        with self.assertRaises(ValueError):
            score.evaluate(q, "hold", b, alt)

    def test_both_stream_and_class_effect_are_audited(self):
        q, b, _ = self.item("bonus", "base", "with")
        r = b["base"]["observation"]
        audit.vessel(q, "with", r)
        e = next(x for x in r["events"] if x.get("extra"))
        e["extra"][0] += 1
        with self.assertRaises(ValueError):
            audit.vessel(q, "with", r)
        e["extra"][0] -= 1
        r["events"][0]["slot"] += 1
        with self.assertRaises(ValueError):
            audit.vessel(q, "with", r)

    def test_diagnostic_uses_the_whole_denominator(self):
        c = rows("futures.csv")
        self.assertEqual(len(c), len(futures.CASES) * (futures.SAMPLES + 2))
        fresh = [r for r in c if r["continuation"].isdigit()]
        for name in futures.CASES:
            self.assertEqual(len([r for r in fresh if r["case"] == name]), 64)
        self.assertTrue(all(r["walkCrossed"] == "1" for r in fresh if r["case"] == "A"))
        self.assertTrue(all(r["walkCrossed"] == "0" for r in fresh if r["case"] == "B"))
        self.assertTrue(
            all(r["walkMage"] == r["mainMage"] for r in fresh if r["case"] == "C")
        )
        self.assertEqual([r["walkMage"] for r in c if r["case"] == "C"][:2], ["0", "1"])


class Appointment(unittest.TestCase):
    def test_timing_rebuild_and_same_baseline(self):
        info = timing.verify()
        self.assertFalse(info["rankEligible"])
        self.assertEqual(info["appointments"], 2400)
        with (timing.PUBLIC / "cases.csv").open(encoding="utf-8-sig") as f:
            clocks = list(csv.DictReader(f))

        def key(row):
            return tuple(row[k] for k in ["cohort", "layout", "care", "seat", "seed"])

        zero = {key(row): row for row in clocks if row["waitRounds"] == "0"}
        base = {
            key(row): row
            for row in rows("cases.csv")
            if row["arm"] == "with" and row["plan"] == "joint"
        }
        self.assertEqual(zero.keys(), base.keys())
        self.assertEqual(len(base), 800)
        for k, r in zero.items():
            for i, j in [
                ("physical", "observed"),
                ("verified", "verified"),
                ("deaths", "deaths"),
                ("crossed", "crossed"),
                ("mage", "mage"),
            ]:
                self.assertEqual(float(r[i]), float(base[k][j]), (k, i))
        self.assertFalse(
            any(int(r["eligible"]) for r in clocks if r["cohort"] == "blocked")
        )

    def test_earlier_action_breaks_the_appointment(self):
        trial = next(timing.restore(timing.PUBLIC))
        one = trial["result"][0]
        first = next(p for p in one["main"]["points"] if p["t"] == 0)
        first["decision"] = "work"
        with self.assertRaisesRegex(ValueError, "ignored commitment"):
            timing.check(trial["input"], 1, one["main"], one["probe"], one["wait"])


class LockedChoices(unittest.TestCase):
    def test_frozen_comparison(self):
        result = choices.verify()
        self.assertFalse(result["rankEligible"])
        self.assertEqual(result["rosterPairs"], 768)
        controls = choices.study()
        self.assertEqual(controls["near", "care", "Cleric"][4], 1)
        self.assertEqual(controls["near", "care", "Ref"][4], 0)
        with (choices.PUBLIC / "plans.csv").open(encoding="utf-8-sig") as handle:
            pairs = list(csv.DictReader(handle))
        self.assertEqual(len(pairs), 56)
        for r in pairs:
            self.assertEqual(sum(int(r[k]) for k in ("wins", "ties", "losses")), 32)
            i = choices.LABELS.index(r["rule"])
            for seat in ("Cleric", "Ref"):
                self.assertEqual(
                    controls[r["layout"], r["care"], seat][i],
                    int(r[seat.lower() + "Wait"]),
                )
            self.assertEqual(
                float(r["Cleric_verified"]) - float(r["Ref_verified"]),
                float(r["verifiedNet"]),
            )
