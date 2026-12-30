"""Boundaries in the Life Domain review, with no dependency on private caches."""

import json
import subprocess
import unittest
from copy import deepcopy
from fractions import Fraction
from pathlib import Path

from strength.adventure import convoy_policy
from tools.adventure_life.bell_ledger import reconcile
from tools.adventure_life.fork_options import junction, planning
from tools.adventure_life.history_forms import conditions, physical, scenario

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "docs/work-notes/life-20261230"


def source(file):
    return json.loads((DATA / file).read_bytes())


def fork():
    crew = [
        {
            "id": str(i),
            "able": True,
            "hp": 10,
            "max": 10,
            "word": None,
            "slots": [1],
            "hd": 1,
            "kit": 0,
            "support": None,
        }
        for i in range(4)
    ]
    return {
        "phase": "road",
        "at": 140,
        "location": True,
        "dragged": True,
        "volunteer": False,
        "members": crew,
    }


class Readiness(unittest.TestCase):
    def test_unknown_is_not_a_roll(self):
        self.assertEqual(conditions(), tuple(range(9)))
        self.assertEqual(conditions(first_twenty=True), (0, 1))
        self.assertEqual(conditions(first_twenty=True, elapsed=1), (0,))
        self.assertEqual(conditions(elapsed=1), tuple(range(8)))
        self.assertEqual(conditions(known=1, first_twenty=True), (1,))
        for bad in (-1, True, "1", 9):
            with self.assertRaises(ValueError):
                conditions(known=bad)
        with self.assertRaises(ValueError):
            conditions(known=2, first_twenty=True)

    def test_only_real_long_rests_reduce_cooldown(self):
        for due in range(9):
            for rests in range(11):
                self.assertEqual(
                    conditions(known=due, elapsed=rests), (max(due - rests, 0),)
                )
                self.assertEqual(
                    scenario(due, rests), "ready" if rests >= due else "cooling"
                )

    def test_readiness_only_is_not_a_build(self):
        sample = {"hp": 130, "slots": [1], "readyDI": True, "greater": True}
        self.assertEqual(physical(sample), physical({**sample, "greater": False}))
        self.assertNotEqual(physical(sample), physical({**sample, "slots": [0]}))
        self.assertNotEqual(physical(sample), physical({**sample, "hp": 131}))

    def test_earliest_fork_changes_before_a_rest(self):
        state = fork()
        self.assertEqual(junction(state, True), "deliver")
        state["members"][1]["support"] = ["Cure Wounds", 1, "evidence"]
        self.assertEqual(junction(state, False), "deliver")
        self.assertEqual(junction(state, True), "short")
        state.update(phase="rested", at=3740)
        self.assertEqual(junction(state, True), "pursue")
        state["members"][3]["hp"] = 5
        self.assertEqual(junction(state, True), "regroup")

    def test_contact_does_not_displace_an_available_ranged_assignment(self):
        state = fork()
        state.update(phase="rested", at=3740)
        crew = state["members"]
        sheet = {
            v["id"]: {
                "hp": 10,
                "armor": 14,
                "stealth": 2,
                "perception": 1,
                "persuasion": 3,
                "missile": False,
            }
            for v in crew
        }
        crew[0]["word"] = 1
        crew[1]["support"] = ["Lay on Hands", 5, "1"]
        self.assertEqual(planning(state, sheet, True), planning(state, sheet, False))
        crew[0]["word"] = None
        pool = convoy_policy.candidates(planning(state, sheet, True), "regular")
        self.assertEqual(set(pool), {"0", "2", "3"})
        self.assertEqual(
            convoy_policy.candidates(planning(state, sheet, False), "regular"), {}
        )

    def test_ready_character_can_decline(self):
        output = subprocess.check_output(
            ["node", ROOT / "tools/adventure_life/check_decision.mjs"], text=True
        )
        self.assertIn("12 conditional actions", output)


class Ledger(unittest.TestCase):
    def test_cannot_repay_a_known_blocked_heal_without_a_new_turn(self):
        def aid(t, pre):
            return {
                "kind": "companion-touch",
                "at": t,
                "id": "Paladin",
                "old": pre,
                "pool": pre - 50,
                "hp": 0,
                "left": 0,
                "amount": 50,
                "k": "Bard",
                "barred": True,
            }

        def mark(t):
            return {
                "kind": "observed-no-recovery",
                "at": t,
                "id": "Bard",
                "kindOfAid": "Lay on Hands",
            }

        view = {
            "id": "Ref",
            "window": {
                "grid": {},
                "end": 0,
                "first": [["Wizard"], ["Bard"], ["Paladin"]],
            },
            "final": {
                "Bard": {
                    "level": 20,
                    "maxHp": 20,
                    "maxSlots": [],
                    "slots": [],
                    "resources": {},
                },
                "Paladin": {
                    "level": 20,
                    "maxHp": 20,
                    "maxSlots": [],
                    "slots": [],
                    "resources": {"lay": 0},
                },
            },
            "seen": [
                mark(1),
                aid(1, 100),
                {"kind": "death-save", "at": 1, "id": "Bard", "hp": 0, "dead": False},
                {"kind": "review-at-turn", "at": 1, "id": "Bard", "hp": 0, "round": 2},
                mark(7),
                aid(7, 50),
            ],
        }
        # No balcony transition in this minimal test. The full opening is
        # checked independently in episode_negatives.py. Supply only its stocks.
        state = [
            ["Wizard", None, None, None, None, [], 0, 0],
            ["Bard", None, None, None, None, [], 0, 0],
            ["Paladin", None, None, None, None, [], 0, 100],
        ]
        view["window"].update(first=state, last=state, turns=[])
        view["final"]["Wizard"] = {
            "level": 20,
            "maxHp": 20,
            "maxSlots": [],
            "slots": [],
            "resources": {},
        }
        view["seen"].insert(0, {"kind": "balcony-conclusion", "at": 0})
        self.assertEqual(reconcile(view)["patientWindows"], 1)
        for indices in ([3], [4], [3, 4, 5]):
            broken = deepcopy(view)
            for j in reversed(indices):
                del broken["seen"][j]
            with self.assertRaises(ValueError):
                reconcile(broken)

    def test_paired_starts_and_payer_conservation(self):
        a = source("fork.json")
        self.assertFalse(a["eligible"])
        for kind, edition, ruler, wave, k in a["pairs"]:
            self.assertEqual(k["starts"], 572 if wave == "all" else 286)
            for tag in ("signed", "partnerKO", "roadKO", "robbed"):
                self.assertEqual(
                    sum(k.get(tag + "-" + s, 0) for s in ("11", "10", "01", "00")),
                    k["starts"],
                )
        for who, delay, peer, mode, wave, item in source("riddle.json")["tables"]:
            if who == "Ref" or delay:
                self.assertEqual(item["own"], "0")
            if peer:
                self.assertEqual(item["companionDI"], "0")
            self.assertEqual(
                sum(Fraction(item[k]) for k in ("own", "ninth", "companionDI")),
                Fraction(item["asked"]),
            )
            self.assertLessEqual(Fraction(item["arrived"]), Fraction(item["starts"]))
        for part in source("crown.json").values():
            self.assertFalse(part["rankEligible"])
            self.assertEqual(part["cases"], 42328)
        a = source("ritual.json")
        self.assertEqual(a["series"]["trace"], a["controls"]["trace"])
        self.assertFalse(a["series"]["rankEligible"])
        for (name, delay, wave), k in a["series"]["results"]:
            self.assertLessEqual(Fraction(k["ended"]), Fraction(k["entered"]))
            self.assertLessEqual(Fraction(k["entered"]), Fraction(k["started"]))
            uses = sum(
                Fraction(k.get(key, 0)) for key in ("grand", "intervention", "held")
            )
            self.assertEqual(
                uses, Fraction(k["started"]) if not delay and name != "Ref" else 0
            )

    def test_recovery_was_observed_and_only_accounted_once(self):
        r = source("rest.json")
        self.assertEqual(r["final"]["trace"], r["geometry"]["trace"])
        self.assertEqual(
            r["comparison"]["proof"]["chapter-care"], r["earlier"]["trace"]
        )
        self.assertEqual(r["comparison"]["proof"]["chapter-self"], r["final"]["trace"])
        self.assertEqual(r["faults"]["rejected"], 10)
        for stage, role, delay, wave, row in r["comparison"]["cases"]:
            points = {k: Fraction(v) for k, v in row.items()}
            n = 144 if wave == "all" else 72
            self.assertEqual(points["n"], n)
            self.assertEqual(
                sum(
                    points[k]
                    for k in (
                        "notCleared",
                        "noParty",
                        "ended",
                        "horizon",
                        "ejectedStable",
                    )
                ),
                n,
            )
            if stage != "chapter-window":
                self.assertEqual(points["unusedHour"], 0)
            if role == "Ref" or delay:
                self.assertEqual(points["greater"] + points["held"], 0)
            self.assertLessEqual(points["single"], points["opportunity"])

    def test_historical_report_is_not_an_admission(self):
        r = source("decision.json")
        self.assertFalse(r["analysis"]["eligible"])
        self.assertEqual(r["geometry"]["trace"], r["series"]["trace"])
        self.assertEqual(r["analysis"]["proof"]["chapter-plan"], r["series"]["trace"])
        for role, cold, batch, x in r["analysis"]["summary"]:
            n = 144 if batch == "all" else 72
            self.assertEqual(Fraction(x["starts"]), n)
            self.assertEqual(
                Fraction(x["claimedEarlier"])
                + Fraction(x["gained"])
                - Fraction(x["lost"]),
                Fraction(x["ended"]),
            )
        self.assertFalse(r["series"]["rankEligible"])


if __name__ == "__main__":
    unittest.main()
