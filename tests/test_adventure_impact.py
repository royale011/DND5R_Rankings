import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from strength.adventure.impact import Cause, Change, Decision, plan

ROOT = Path(__file__).resolve().parents[1]


class ImpactTests(unittest.TestCase):
    def test_strategy_only_reopens_claims_not_previous_facts(self):
        new = Change("alternate preparation", Cause.STRATEGY, frozenset({"option"}))
        group = frozenset({"owner", "standby", "replacement"})
        steps = (
            Decision(
                "who leads",
                "assignment",
                frozenset({"spare"}),
                frozenset({"speaker"}),
                group,
            ),
            Decision(
                "reserve", "reserve", frozenset({"option"}), frozenset({"spare"}), group
            ),
            Decision(
                "prepare",
                "preparation",
                frozenset({"speaker"}),
                frozenset({"spell"}),
                group,
            ),
            Decision(
                "other", "build", frozenset({"unrelated"}), frozenset({"slot"}), group
            ),
        )
        info = plan([new], steps, complete=True)["groups"][0]
        self.assertEqual(info["first"], "preparation")
        self.assertEqual(info["decisions"], ["prepare", "reserve", "who leads"])
        self.assertEqual(info["participants"], sorted(group))
        self.assertTrue(info["retainLegalObservations"] and info["reopenAlternatives"])
        self.assertTrue(plan([new], steps)["groups"][0]["wholeScope"])
        self.assertEqual(plan([new], [], complete=True)["groups"][0]["first"], "build")
        missing = Change("new", Cause.RULING, frozenset({"unknown", "option"}))
        self.assertTrue(
            plan([missing], steps, complete=True)["groups"][0]["wholeScope"]
        )

    def test_aggregate_only_and_coupled(self):
        steps = [
            Decision(
                x, "action", frozenset({x}), frozenset({"one stand-in"}), frozenset({x})
            )
            for x in ("a", "b")
        ]
        weight = Change("weights", Cause.SCORE, frozenset({"score"}))
        group = plan([weight], steps, complete=True)["groups"][0]
        self.assertEqual(group["first"], "aggregate")
        self.assertFalse(group["reopenAlternatives"])
        coupled = plan(
            [Change(x, Cause.SOURCE, frozenset({x})) for x in ("a", "b")] + [weight],
            steps,
            complete=True,
        )
        self.assertEqual(len(coupled["groups"]), 2)
        self.assertTrue(coupled["groups"][0]["joint"])
        self.assertFalse(coupled["groups"][0]["retainLegalObservations"])
        with self.assertRaises(ValueError):
            plan([weight, weight], steps)

    def test_same_card_and_truce(self):
        prior = json.loads(
            (ROOT / "docs/work-notes/structures-20261229/strategy.json").read_bytes()
        )
        with TemporaryDirectory() as root:
            result = Path(root) / "study.json"
            env = dict(
                os.environ,
                PYTHONPATH=os.pathsep.join(
                    map(str, [ROOT, ROOT / "tools/adventure_panel"])
                ),
                PYTHONDONTWRITEBYTECODE="1",
            )
            subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(ROOT / "tools/adventure_structures/strategy.py"),
                    str(result),
                ],
                cwd=ROOT,
                env=env,
                check=True,
                stdout=subprocess.PIPE,
                timeout=100,
            )
            actual = json.loads(result.read_bytes())
        for k in (
            "truce",
            "windows",
            "oldPolicy",
            "newPolicy",
            "sourceCard",
            "scope",
            "skippedByFilter",
            "sameAndUnspent",
            "changedRoles",
            "changedTerminal",
        ):
            self.assertEqual(prior[k], actual[k], k)
        self.assertEqual(actual["compared"], 69120)
        self.assertEqual(actual["touched"] + actual["reused"], 6912)
        self.assertEqual(actual["scope"]["groups"][0]["first"], "assignment")
        self.assertEqual(actual["truce"]["paired"], 288)
        for v in actual["truce"]["cases"]:
            self.assertGreater(v["additive"], 0)
            self.assertLess(v["netPP"]["talk"], 0)
