"""Remote pickup, withdrawal, measurement and evidence integrity."""

import json
import tempfile
import unittest
from copy import deepcopy
from itertools import product
from pathlib import Path

from strength.adventure import grid_policy as guard
from strength.adventure import reach_audit as audit
from strength.adventure import reach_edition as ed
from strength.adventure import reach_report as report


class Reach(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runs = report.storage.restore(report.PUBLIC, {})
        cls.index = json.loads((report.PUBLIC / "inputs.json").read_bytes())
        cls.cases, _, cls.rules = report.inspect(cls.index, cls.runs)

    def find_case(self, when, mode="square"):
        for job in self.cases[mode].values():
            if when(job[-1]):
                return deepcopy(job)
        self.fail("missing control")

    def test_replay_and_workflow(self):
        data = report.verify()
        self.assertFalse(data["rankEligible"])
        self.assertEqual(data["plays"], 1496)
        self.assertEqual(data["rules"], {"primary": "square", "quarantined": {}})
        self.assertEqual(data["coverage"]["acquired"], 4)
        for side in ed.MODES:
            self.assertEqual(sum(data["outcomes"][side].values()), 748)
        self.assertEqual(len(self.cases["square"]), 748)

    def test_slot_and_interaction(self):
        job = self.find_case(lambda r: r["vane"] and r["reach"]["hand"])
        _, selected, q, r = job
        role = r["reach"]["pilot"]
        hand = r["reach"]["hand"]
        self.assertEqual(hand["control"]["at"], hand["at"] + 6)
        r["witness"]["stocks"][role][0] -= 1
        with self.assertRaisesRegex(ValueError, "expenditure"):
            audit.result(r, q, selected)
        r["witness"]["stocks"][role][0] += 1
        r["port"]["items"][1]["custody"][1][2] = "take"
        with self.assertRaisesRegex(ValueError, "interrupted"):
            audit.result(r, q, selected)

    def test_cannot_grant_or_retrieve_from_name(self):
        _, selected, q, r = self.find_case(
            lambda r: r["reach"]["hand"] and r["team"]["partner"] == ed.REF
        )
        r["reach"]["builds"][0][2].remove("Mage Hand")
        with self.assertRaisesRegex(ValueError, "selection"):
            audit.result(r, q, selected)
        trial = self.find_case(
            lambda r: r["label"] == "target"
            and r["reach"]["discovery"]["finding"] == "heavy"
        )
        trial[-1]["reach"]["discovery"]["finding"] = "loose"
        with self.assertRaisesRegex(ValueError, "false observation"):
            audit.inspect("square", None, trial)

    def test_exposure_does_not_give_a_free_action(self):
        job = self.find_case(
            lambda r: r["reach"]["alert"]
            and r["reach"]["alert"]["decision"] == "intervention"
        )
        job[-1]["reach"]["alert"]["decision"] = "first-withdrawal"
        with self.assertRaisesRegex(ValueError, "free turn"):
            audit.inspect("square", None, job)
        job = self.find_case(lambda r: r["label"] == "expired")
        _, _, _, r = job
        self.assertEqual(r["reach"]["hand"]["ended"]["cause"], "timeout")
        self.assertFalse(r["vane"])
        self.assertIsNone(r["port"]["items"][1]["mounted"])
        job = self.find_case(
            lambda r: r["reach"]["alert"]
            and r["reach"]["alert"]["decision"] == "first-withdrawal"
            and r["reach"]["hand"]
        )
        self.assertEqual(job[-1]["reach"]["hand"]["ended"]["cause"], "out-of-range")

    def test_whole_batch_fallback_and_cutoff(self):
        runs = deepcopy(self.cases)
        job = next(row for row in runs["square"].values() if row[-1]["reach"]["hand"])
        job[-1]["reach"]["hand"]["signals"][0]["voice"] += 5
        selected = guard.choose(runs, audit.inspect)
        self.assertEqual(selected["primary"], "alternating")
        self.assertEqual(len(selected["quarantined"]["square"]), 1)
        other = next(
            row for row in runs["alternating"].values() if row[-1]["reach"]["budgets"]
        )
        other[-1]["reach"]["budgets"][0][-1] += 5
        with self.assertRaises(guard.RangeConflict):
            guard.choose(runs, audit.inspect)

    def test_actor_first_exact(self):
        for m in (2, 3):
            values = range(1, 21)
            total = sum(
                c + m > max(a + 12, b + 3) and c + m >= d + 3
                for a, b, c, d in product(values, repeat=4)
            )
            self.assertEqual(audit.opening_count(m), {"first": total, "outOf": 160000})

    def test_sensory_separation_and_timing(self):
        typical = []
        for key, job in self.cases["square"].items():
            place, tag, pick, partner, chosen, method, cover, seed, *_ = key
            if (place, tag, pick, partner, chosen, cover, seed) != (
                "original",
                "paired",
                ed.WIZARD,
                ed.REF,
                True,
                "total",
                8191266,
            ):
                continue
            r = job[-1]
            self.assertTrue(r["vane"])
            typical.append(
                (
                    method,
                    r["port"]["items"][1]["departure"]
                    - r["route"]["transits"][0]["at"],
                )
            )
        self.assertEqual(dict(typical), {"walk": 30, "pace": 12, "consider": 24})
        for mode, n in zip(ed.MODES, [26, 15], strict=True):
            counts = [
                r["reach"]["hand"]["signals"][0]["heard"]
                for key, (_, _, q, r) in self.cases[mode].items()
                if key[1] == "audibility"
                and key[0] == "original"
                and key[2] == ed.WIZARD
                for _ in range(6 - abs(q["world"]["situation"]["noise"] - 7))
            ]
            self.assertEqual((len(counts), sum(counts)), (36, n))


class CantripInputs(unittest.TestCase):
    def test_two_original_spell_lists(self):
        with tempfile.TemporaryDirectory() as root:
            for chosen in (True, False):
                packet = ed.packet(Path(root), chosen)
                self.assertEqual(packet.name, ed.PACKS[chosen])
                selections = json.loads((packet / "packet.json").read_bytes())[
                    "selections"
                ]
                for person, entry in selections.items():
                    self.assertEqual(
                        ed.HAND in entry["access"]["classCantrips"], chosen
                    )
                    self.assertEqual(
                        entry["sourceId"].split(":")[1].split("#")[0],
                        audit.SOURCES[chosen][person],
                    )
