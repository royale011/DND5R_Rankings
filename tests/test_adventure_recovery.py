import copy
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from strength.adventure import recovery_followup as follow
from strength.adventure import recovery_patron as patron
from strength.adventure import recovery_report as review
from strength.adventure import recovery_run as run


class RescueReceipts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.info = review.verify()
        cls.rows = {
            (q["policy"], q["plan"], q["choice"], q["seed"]): q
            for k in ("scenes", "network", "outcomes")
            for q in run.read(run.PUBLIC / (k + ".jsonl"))
        }

    def test_no_score_from_crossing_in_custody(self):
        r = self.rows["observe", "low", "react", 2255123]
        self.assertTrue(r["after"]["proof"][0]["earned"])
        self.assertEqual(list(r["entry"]), ["rogue"])
        self.assertIsNone(r["credit"]["withdrawal"])
        bad = copy.deepcopy(r)
        bad["credit"]["withdrawal"] = True
        with self.assertRaises(ValueError):
            review.check_scene(bad)

    def test_actor_agent_and_inventory(self):
        a, b, c = (
            self.rows["observe", p, "react", 2255029] for p in ("low", "high", "donor")
        )
        self.assertEqual(a["after"]["cash"], 1060)
        self.assertEqual(a["after"]["released"], ["rogue"])
        self.assertTrue(a["credit"]["withdrawal"])
        self.assertEqual(a["after"]["deposited"], b["after"]["deposited"])
        self.assertEqual(b["after"]["held"], ["rogue"])
        self.assertEqual(b["after"]["cash"], 1560)
        self.assertEqual(c["after"]["released"], ["rogue"])
        self.assertIsNone(c["credit"]["withdrawal"])
        self.assertEqual(c["after"]["paid"], 0)
        for key, value in [
            ("deposited", []),
            ("bridge", False),
            ("deadline", 1500),
            ("paid", 0),
        ]:
            wrong = copy.deepcopy(a)
            wrong["after"][key] = value
            with self.assertRaises(ValueError):
                review.check_scene(wrong)

    def test_conditional_contacts(self):
        a = self.rows["observe", "camp", "react", 2255084]
        self.assertEqual(a["after"]["relation"]["amount"], 440)
        self.assertEqual(a["after"]["paid"], 1560)
        self.assertEqual(a["after"]["relation"]["remaining"], 560)
        self.assertEqual(len(a["after"]["released"]), 2)
        for k in ("declined", "stranger", "town"):
            r = self.rows["observe", k, "react", 2255084]
            self.assertFalse(r["after"]["released"])
            self.assertEqual(r["after"]["paid"], 0)
        wrong = copy.deepcopy(a)
        wrong["after"]["grant"]["established"] = 10000
        with self.assertRaises(ValueError):
            review.check_scene(wrong)

    def test_wake_and_teleport_are_not_a_safe_return(self):
        r = self.rows["observe", "wake", "react", 2255029]
        self.assertEqual(r["resumed"][0]["due"], 3655)
        self.assertEqual(r["dead"], ["rogue"])
        self.assertEqual(r["credit"]["halfUnits"], [1, 1])
        dark, lit = (self.rows["observe", p, "react", 2255057] for p in ("dark", "lit"))
        self.assertIsNone(dark["after"]["wakes"][0]["spell"])
        self.assertEqual(lit["after"]["wakes"][0]["spell"]["rank"], 2)
        self.assertIsNone(lit["credit"]["withdrawal"])
        self.assertEqual(lit["final"][2][1], "cave5")
        self.assertEqual(lit["final"][2][-1], [0, 1])

    def test_no_double_count_on_rescue(self):
        self.assertEqual(self.info["patients"]["observe/low"]["clear"], 11)
        self.assertEqual(self.info["patients"]["medic/stand"]["clear"], 3)
        self.assertEqual(self.info["patients"]["medic/low"]["clear"], 13)
        self.assertEqual(self.info["patients"]["observe/wake"]["clear"], 9)
        self.assertEqual(self.info["relations"]["camp"]["added"], 5)
        self.assertEqual(self.info["relations"]["stranger"]["added"], 0)
        for mode in run.MODES:
            x = self.info["alternatives"]["confirmation"][mode]
            self.assertEqual(x["nearby"]["n"], 128)
            self.assertEqual(
                x["nearby"]["n"],
                sum(
                    self.info["alternatives"][t][mode]["nearby"]["n"]
                    for t in ("confirmationA", "confirmationB")
                ),
            )

    def test_replay_from_the_frozen_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = run.build(root)["react"]
            inputs = json.loads((run.PUBLIC / "inputs.json").read_bytes())
            self.assertEqual(folder.name, inputs["base"]["versions"]["react"])
            nearby = follow.child(folder, folder.name, root)
            self.assertEqual(nearby.name, inputs["more"]["packages"]["react"])
            helper = patron.build(root, folder, folder.name)
            for pack, policy, plan, seed in [
                (folder, "prior", "stand", 2255029),
                (folder, "observe", "wake", 2255029),
                (folder, "observe", "low", 2255029),
                (folder, "observe", "lit", 2255057),
                (folder, "medic", "stand", 2255074),
                (helper, "observe", "camp", 2255084),
            ]:
                req = [
                    {
                        "policy": policy,
                        "plan": plan,
                        "choice": "react",
                        "seed": seed,
                        "detail": True,
                    }
                ]
                v = json.loads(
                    subprocess.check_output(
                        [*run.batch.NODE, run.SCRIPT, pack, json.dumps(req)]
                    )
                )
                self.assertEqual(v, self.rows[policy, plan, "react", seed])
