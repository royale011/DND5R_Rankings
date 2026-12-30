import unittest
from pathlib import Path
from unittest.mock import patch

from strength.adventure import current_openings as fresh
from strength.adventure import (
    foundry_landing,
    foundry_reach,
    nightsea_terms,
    pangil_window,
)
from strength.adventure.captive_report import data


class Current(unittest.TestCase):
    def test_signed_choices(self):
        fresh.build()
        log = data(fresh.PUBLIC / "builds.csv")
        changed = [x for x in log if x["changed"] == "True"]
        self.assertEqual({x["identity"] for x in changed}, {fresh.career.celestial.KEY})
        self.assertEqual({int(x["level"]) for x in changed}, set(range(2, 21)))
        self.assertEqual(len(log), 200)
        rows = data(fresh.PUBLIC / "levels.csv")
        self.assertEqual(sum(int(t["n"]) for t in rows), 11160)
        by = {int(t["level"]): t["signature"] for t in rows}
        self.assertEqual(
            (by[4], by[10], by[12]),
            (foundry_landing.LEVEL, pangil_window.LEVEL, nightsea_terms.LEVEL),
        )
        self.assertTrue(all(t["rankEligible"] == "False" for t in log + rows))

    def test_cross_version(self):
        record = next(
            t
            for t in data(fresh.PUBLIC / "builds.csv")
            if t["identity"] == foundry_reach.CHAIN and t["level"] == "4"
        )
        c = {
            "proof": record["current"],
            "levels": {"Paladin": 1, "Warlock": 3},
            "free": ["Find Familiar"],
            "known": ["Find Familiar", "Lesser Restoration"],
            "slots": [2],
            "pact": {"rank": 2, "count": 2},
            "skill": [0] * 13,
            "stat": [0] * 6,
        }
        self.assertEqual(foundry_reach.mark(c, record["identity"])[0], "chain")
        self.assertRaises(
            ValueError,
            foundry_reach.mark,
            dict(c, proof=record["old"]),
            record["identity"],
        )
        with (
            patch.object(fresh.index.named_cards, "card", return_value="original"),
            patch.object(
                fresh.index, "sheet", side_effect=lambda q, named: {"proof": q}
            ),
            patch.object(fresh.career, "current", return_value="reviewed"),
        ):
            args = (Path("."), "test", 4, "main")
            good = [[1, [{"proof": "original"}]]]
            self.assertEqual(fresh.revise(*args, good), [[1, [{"proof": "reviewed"}]]])
            self.assertRaises(
                ValueError, fresh.revise, *args, [[1, [{"proof": "wrong"}]]]
            )
            self.assertRaises(ValueError, fresh.revise, *args, good + good)
            self.assertRaises(ValueError, fresh.revise, *args, [[0.5, good[0][1]]])

    def test_no_silent_partial_read(self):
        with (
            patch.object(fresh.index, "records", return_value=iter(())),
            self.assertRaises(ValueError),
        ):
            list(fresh.records(Path("."), 4))
        for lv in (0, False, 21):
            with self.assertRaises(ValueError):
                list(fresh.records(Path("."), lv))
