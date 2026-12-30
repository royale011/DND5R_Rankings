"""Positive and negative controls for local reuse. No raw party archive needed."""

import json
import lzma
import sys
import unittest
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import questions as study


class PriorStudy(unittest.TestCase):
    def test_hold_every_team(self):
        roster = json.loads(lzma.decompress((SOURCE / "skills.json.xz").read_bytes()))
        report = study.brief(roster)
        self.assertEqual(study.encode(report), (SOURCE / "queries.json").read_bytes())
        scores = report["skills"]["counts"]
        self.assertEqual(scores["fullRoster"], 439 * 286)
        self.assertEqual(scores["newInputs"] * 4, scores["reuseFaces"] + scores["newFaces"])
        equipment = report["equipment"]["observed"]
        self.assertEqual(equipment["unchangedControl"], 2 * 572)
        self.assertGreater(equipment["sameRecordWithTrigger"], 0)

    def test_assignment_and_check_are_separate(self):
        a = ((13, True), (10, True), (10, True))
        b = ((12, True), (10, True), (10, True))
        self.assertEqual(study.signature(a), study.signature(b))
        self.assertNotEqual(study.scout.aptitude(a), study.scout.aptitude(b))
        self.assertNotEqual(study.faces(9, True, 20), study.faces(10, True, 20))
        self.assertNotEqual(study.faces(9, True, 15), study.faces(9, False, 15))

    def test_next_attack_is_not_a_saving_throw(self):
        class First:
            def advantage(self, key, good=False, bad=False, faces=20):
                return bad

            def on_hit(self, *args):
                return 0

            def round_turn(self, uid):
                return None

        class Duel(study.sword.Mastery, First):
            pass

        g = Duel()
        g.slot = g.owner = 0
        g.effects = Counter()
        g.sapped = set()
        g.bonus = False
        g.once = set()
        fighter = SimpleNamespace(
            i=0,
            level=lambda name: 13 if name == "Fighter" else 0,
            card=SimpleNamespace(school="Viking"),
        )
        enemy = SimpleNamespace(i=5, card=None)
        g.frame = (enemy, None, "foe")
        g.on_hit(fighter, enemy, "attack", study.sword.SWORD, False, 1, 0)
        self.assertFalse(g.advantage("foe/save"))
        self.assertTrue(g.advantage("foe/hit"))
        self.assertFalse(g.advantage("foe/hit"))
        g.on_hit(fighter, enemy, "attack2", study.sword.SWORD, False, 1, 0)
        g.round_turn(0)
        self.assertFalse(g.advantage("foe/hit"))
        g.bonus = True
        g.owner = 1
        self.assertEqual(g.on_hit(fighter, enemy, "away", study.sword.SWORD, False, 1, 0), 0)
        g.owner = 0
        self.assertEqual(g.on_hit(fighter, enemy, "first", study.sword.SWORD, False, 1, 0), 5)
        self.assertEqual(g.on_hit(fighter, enemy, "second", study.sword.SWORD, False, 1, 0), 0)


if __name__ == "__main__":
    SOURCE = Path(sys.argv.pop()) if len(sys.argv) == 2 else study.PUBLIC
    unittest.main()
