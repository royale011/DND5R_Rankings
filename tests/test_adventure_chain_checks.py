"""Guard the source boundary, same-die thresholds, helper costs and personal retries."""

import unittest
from copy import deepcopy
from fractions import Fraction as F

from strength.adventure import chain_catalog as catalog
from strength.adventure import chain_checks as chain
from strength.adventure.field_challenges import Check


class ChainControls(unittest.TestCase):
    def test_chapter_names_are_not_level_evidence(self):
        rows = catalog.catalog()
        self.assertEqual(len(rows), 30)
        self.assertEqual({r["level"] for r in rows}, {4, 7, 8, 12, 13})
        self.assertEqual(next(r["stage"] for r in rows if r["id"] == "lurue"), "反例")
        altered = deepcopy(rows)
        altered[0]["level"] = 12
        with self.assertRaisesRegex(ValueError, "level"):
            catalog.check_candidates(altered)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            catalog.check_candidates(rows[:1] * 2)
        altered = deepcopy(rows)
        altered[0]["events"][1] = altered[1]["events"][1]
        with self.assertRaisesRegex(ValueError, "event"):
            catalog.check_candidates(altered)

    def test_no_free_bribe_or_second_opportunity(self):
        unpaid = chain.guard((Check(0), False), 9)
        self.assertEqual(
            unpaid, {"cost": 0, "left": 9, "lost": F(11, 20), "basicOnly": F(5, 20), "extra": F(4, 20)}
        )
        paid = chain.guard((Check(0), False), 10)
        self.assertEqual(
            (paid["cost"], paid["left"], paid["lost"], paid["extra"]), (10, 0, F(6, 20), F(9, 20))
        )

    def test_nested_detection_and_an_easier_second_attempt(self):
        # Exactly 20 spots both. A second Perception roll would lower this.
        spot = (Check(0), False)
        arc = (Check(0), False)
        r = chain.wards(spot, arc)
        self.assertEqual(r["bothDisabled"], F(1, 20) * F(3, 20) * F(8, 20))
        self.assertEqual(r["outerAlarm"], F(14, 20) + F(6, 20) * F(13, 20))
        self.assertEqual(r["innerAlarm"], F(5, 20) * F(3, 20) + F(1, 20) * F(3, 20) * F(8, 20))
        self.assertEqual(sum(r.values()), 1)
        self.assertTrue(chain.independently_check((Check(7, 10), True), arc))
        self.assertEqual(chain.wards((Check(10, 10), False), (Check(8, 10), False))["bothDisabled"], 1)

    def test_helper_cannot_help_self_or_stack_advantage(self):
        trained = Check(5, trained=True)
        ordinary = Check(2)
        self.assertFalse(chain.assign([{"x": trained}], ["x"], True)[1])
        party = [{"x": ordinary}, {"x": trained}]
        self.assertEqual(chain.assign(party, ["x"], True), (ordinary, True, 0, "x", 1))
        self.assertEqual(
            chain.assign(party, ["x"], True, prefer_modifier=True), (trained, False, 1, "x", None)
        )
        gifted = Check(4, advantage=True)
        self.assertEqual(chain.faces(gifted, False), chain.faces(gifted, True))
        self.assertEqual(chain.faces(gifted, False), chain.faces(Check(4), True))

    def test_stair_capacity_and_three_personal_attempts(self):
        self.assertEqual(
            chain.stairs(25),
            {"speed": 25, "rounds": 6, "path": 200, "cost": 400, "minimumTurns": 8, "remainingFeet": 50},
        )
        self.assertEqual(chain.stairs(25, 8)["remainingFeet"], 0)
        self.assertEqual(chain.stairs(30)["remainingFeet"], 20)
        self.assertEqual(
            chain.dig(F(1, 2)),
            {"first": F(1, 2), "second": F(1, 4), "third": F(1, 8), "stillBuried": F(1, 8)},
        )
        self.assertEqual(sum(chain.dig(F(9, 20)).values()), 1)
