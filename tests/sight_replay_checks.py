"""The independent measurement engine must decline a stale or incomplete request."""

import sys
import unittest
from copy import deepcopy
from pathlib import Path

import invalidate
import last_slot
import reconcile
import review_map


class Signals(unittest.TestCase):
    def setUp(self):
        self.hand = (0, 0, 0, 0)
        self.alternative = (0, 1, 0, 0)
        self.trace = {
            "side": "mage",
            "anchor": self.hand,
            "opening": 514,
            "reads": [],
            "final": True,
        }

    def check(self, **change):
        return invalidate.decision(
            invalidate.VERIFIED,
            "mage",
            self.hand,
            self.alternative,
            {**self.trace, **change},
            opening=514,
        )

    def test_image_alone_is_not_knowledge(self):
        self.assertEqual(self.check(), "restore")
        self.assertEqual(self.check(opening=515), "other")
        self.assertEqual(self.check(side="scout"), "other")
        self.assertEqual(self.check(anchor=(3, 0, 0, 0)), "other")
        self.assertEqual(self.check(final=False), "absent")
        self.assertEqual(self.check(reads=None), "absent")
        self.assertEqual(self.check(reads=[[9748, [0] * 7, False]]), "new-read")

    def test_changed_recipient_and_new_program(self):
        for t in [(3, 1, 0, 0), (0, 1, 1, 0), (0, 1, 0, 1), (0, 4, 0, 0), (0, 0, 0, 0)]:
            self.assertEqual(
                invalidate.decision(
                    invalidate.VERIFIED, "mage", self.hand, t, self.trace, opening=514
                ),
                "other",
            )
        self.assertEqual(
            invalidate.decision(
                "new", "mage", self.hand, self.alternative, self.trace, opening=514
            ),
            "unknown",
        )


class ClosedEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = reconcile.unpack(root / "returns.xz")

    def test_every_tally(self):
        review_map.verify(root)

    def test_partner_and_unused_slot(self):
        data = self.record["requested"]
        result = review_map.counterexamples(data)
        case = {(r["lead"], r["wizard"]): r for r in result if r["index"] == 514}
        self.assertEqual(case["mage", 0]["path"], "restore")
        self.assertEqual(case["mage", 1]["path"], "restore")
        for choice in (("mage", 3), ("scout", 0)):
            row = case[choice]
            self.assertEqual(
                (
                    row["path"],
                    row["first"],
                    row["second"],
                    row["firstHp"],
                    row["secondHp"],
                ),
                ("new-read", 100, 55, 47, 9),
            )
        self.assertTrue(
            any(r["path"] == "new-read" and not r["changed"] for r in result)
        )
        corrupt = deepcopy(data)
        changed = next(r for r in corrupt["mage0"] if r[3] == "new-read")
        changed[3] = "restore"
        self.assertRaises(ValueError, review_map.counterexamples, corrupt)

    def test_foreign_event_and_moved_charge(self):
        bad = deepcopy(self.record["requested"])
        bad["mage0"][0][-1] = "a" * 64
        self.assertRaises(ValueError, review_map.counterexamples, bad)
        spare = deepcopy(self.record["spare"])
        spare[-1]["arms"][0]["aid"][0][-1] += 1
        self.assertRaises(ValueError, last_slot.verify, spare)

    def test_replayed_chamber(self):
        bad = deepcopy(self.record["crown"])
        bad["reuse"]["checked"][0][-1] += 1
        self.assertRaises(ValueError, review_map.verify_crown, bad)


if __name__ == "__main__":
    root = (
        Path(sys.argv.pop(1))
        if len(sys.argv) > 1 and sys.argv[1].startswith("/")
        else review_map.DEST
    )
    unittest.main()
