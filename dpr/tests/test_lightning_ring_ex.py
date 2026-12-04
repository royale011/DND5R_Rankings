from collections import Counter
from fractions import Fraction
import unittest

from dpr.lightning_ring_ex import damage_bound, ex_witnesses, initiative_bound, white_dragon_without_haste, witness
from dpr.resource_matrix.subclasses.deployment_ex import COLUMNS


class RingCertificateTests(unittest.TestCase):
    def test_published_vampire_certificate_matches_the_independent_counts(self):
        r=witness(15)
        self.assertEqual(r["crossings"],(22,22))
        self.assertEqual(r["feet"],220)
        self.assertEqual(r["group_initiative"],Fraction(2205749,3200000))
        self.assertAlmostEqual(float(r["both_damage_lower"]),.9897501096393868)
        self.assertAlmostEqual(float(r["joint_lower"]),.6822313483084275)
        self.assertAlmostEqual(float(r["effective_lower"]),268.799867225)
        self.assertGreater(r["separate_joint_lower"],Fraction(1,2))
        self.assertLess(damage_bound(6,195,all_fail=True)["one"],Fraction(1,10**12))

    def test_white_dragons_are_full_sized_with_all_saves_conceded(self):
        r=witness(20)
        self.assertEqual(r["crossings"],(44,44))
        self.assertEqual(r["feet"],440)
        self.assertEqual(r["hp"],333)
        self.assertEqual(r["group_initiative"],Fraction(107901,160000))
        self.assertGreater(r["joint_lower"],Fraction(67,100))
        self.assertLess(r["joint_lower"],r["group_initiative"])
        self.assertLess(r["separate_joint_lower"],Fraction(1,2))
        self.assertEqual(r["first_raw_lower"],880)
        self.assertEqual(r["mount_damage"],0)
        self.assertFalse(r["phase_ex"])
        self.assertAlmostEqual(float(r["effective_lower"]),449.1379125)

    def test_resource_and_defense_counterexamples(self):
        reduced=white_dragon_without_haste()
        self.assertAlmostEqual(float(reduced["single"]),.11466683404650774)
        self.assertLess(reduced["same_initiative_upper"],Fraction(8,100))
        self.assertEqual(damage_bound(44,333,frozenset(("lightning","thunder")))["effective"],0)
        # Granting every failed save still cannot kill the dragon on foot when
        # the main action is spent on six real crossings.
        self.assertEqual(damage_bound(6,333,all_fail=True)["one"],0)
        self.assertLess(initiative_bound(11,12,2,False),initiative_bound(11,12,3,False))

    def test_only_eligible_core_characters_and_actual_subclasses_inherit(self):
        direct=ex_witnesses(include_inherited=False);all_rows=ex_witnesses()
        self.assertEqual({(r["身份"],r["等级"]) for r in direct},{(c,l) for c in ("Bard","Wizard") for l in (15,20)})
        self.assertEqual(Counter(r["记录"] for r in all_rows),{"具名路线":4,"本职见证继承":42})
        self.assertEqual(len({(r["身份"],r["等级"]) for r in all_rows}),len(all_rows))
        for row in all_rows:
            self.assertEqual(tuple(row),COLUMNS)
            self.assertIn(row["身份"].split("/")[0],("Bard","Wizard"))
            self.assertNotIn("EGW",row["身份"])
            self.assertEqual((row["分项"],row["判定"]),("近距范围","条件EX"))
            self.assertEqual((row["阶段下界"],row["阶段上界"],row["部署对余血的有效HP"]),("","",0.))
            self.assertEqual(row["本体先手有效HP"]+row["部署对余血的有效HP"],row["期望有效HP"])
            if row["记录"]=="本职见证继承":self.assertIn("原证人",row["依据"])
