import json
from fractions import Fraction as F
from unittest import TestCase

from strength.adventure import parent_review
from strength.adventure import review_budget as pool
from strength.adventure import road_prune as paths
from strength.adventure import scout_pruning as p


class PrunedDecisions(TestCase):
    def test_tie_for_the_lead_is_not_dominated(self):
        weaker = ((-1, False),) * 3
        higher = ((3, False),) * 3
        better = ((5, False),) * 3
        group = (higher, higher, weaker)
        rows = p.table([(group, F(1))])
        self.assertEqual(p.weights(rows, p.scout.aptitude(weaker))[1], 0)
        self.assertEqual(p.weights(rows, p.scout.aptitude(higher))[1], F(1, 3))
        self.assertEqual(p.weights(rows, p.scout.aptitude(better))[1], 1)
        for hero in (weaker, higher, better):
            self.assertEqual(
                p.score(rows, hero), p.scout.team(tuple(sorted((*group, hero))))
            )

    def test_small_chance_still_requires_replay(self):
        low, mid, high = (((v, False),) * 3 for v in (0, 4, 9))
        chance = F(1, 10000)
        table = p.table([((high, low, mid), 1 - chance), ((low, low, low), chance)])
        self.assertEqual(p.weights(table, p.scout.aptitude(mid))[1], chance)
        with self.assertRaises(ValueError):
            p.table([((mid, high, low), 1 - chance)])

    def test_guarded_menus(self):
        report = json.loads((parent_review.PUBLIC / "menu.json").read_bytes())
        comparison = json.loads((pool.PUBLIC / "events.json").read_bytes())
        result = paths.verify(report, comparison)
        self.assertEqual(result, {"events": 1143343, "total": 74774, "skipped": 33348})
        report["detail"]["rows"][1][3][0]["outcome"] = "7" * 64
        with self.assertRaises(ValueError):
            paths.verify(report, comparison)
