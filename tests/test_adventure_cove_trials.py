"""The field observations are available only after matching the whole transaction."""

import json
import subprocess
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from strength.adventure import cove_trials as trials


class CoveStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        work = Path(temp.name)
        folder = trials.storm_cove_edition.build(work)
        trials.verify_bundle(folder, trials.ADDRESS)
        trials.verify_bundle(work / trials.NATIVE, trials.NATIVE)
        keys = {"swap", "substitute", "scout-spell", "scout-tools", "spell-silent", "visit-side-room", "rain"}
        cases = [
            dict(c, world={**c["world"], "seed": 1})
            for c in trials.cases()[: len(trials.design())]
            if c["label"] in keys
        ]
        raw = subprocess.check_output(
            ["node", "--v8-pool-size=1", str(trials.NODE), str(folder), trials.encode(cases).decode()],
            cwd=trials.ROOT,
            timeout=110,
        )
        cls.rows = {r["label"]: (c, r) for c, r in zip(cases, map(json.loads, raw.splitlines()), strict=True)}
        cls.scores = {name: trials.check(*pair) for name, pair in cls.rows.items()}

    def test_swap_payer_and_on_site_noise(self):
        self.assertEqual(self.scores["swap"]["caster"], "wizard")
        self.assertEqual(self.scores["substitute"]["caster"], "warlock")
        self.assertIsNone(self.scores["substitute"]["swap"])
        self.assertTrue(self.scores["scout-spell"]["knock"])
        self.assertIsNone(self.scores["scout-spell"]["vane"])
        self.assertEqual(self.scores["scout-spell"]["lower"], "13/20")
        self.assertFalse(self.scores["spell-silent"]["knock"])
        self.assertEqual(self.scores["visit-side-room"]["stop"], "B4")
        self.assertIsNone(self.scores["visit-side-room"]["vane"])
        self.assertEqual(len(self.rows["rain"][1]["proof"]["payments"]), 3)

    def test_holding_two_eyes_is_not_installation(self):
        score = self.scores["scout-tools"]
        self.assertTrue(score["b6"] and score["b13"])
        self.assertFalse(score["vane"])
        proof = self.rows["scout-tools"][1]["proof"]
        self.assertEqual(len(proof["interrupted"]), 4)
        self.assertGreater(proof["observedAt"], proof["deadline"])
        self.assertFalse(proof["installed"])

    def test_mismatched_actions_or_resource_receipts_fail(self):
        for label in ["swap", "substitute", "scout-spell"]:
            with self.subTest(label=label), self.assertRaises(ValueError):
                request, row = deepcopy(self.rows[label])
                proof = row["proof"]
                if label == "swap":
                    proof["study"][-1]["readable"] = False
                elif label == "substitute":
                    proof["slots"]["warlock"][-1] = 0
                else:
                    proof["report"]["at"] = proof["study"][-1]["at"] + 1
                trials.check(request, row)
