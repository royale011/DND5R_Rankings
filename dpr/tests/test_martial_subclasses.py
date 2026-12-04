"""Regression checks for subclass damage timing and the optional Monk progression."""
import unittest

from dpr.resource_matrix.engine import native, node
from dpr.resource_matrix.model import attack, auto, dice, save
from dpr.resource_matrix.subclasses.catalog import catalog
from dpr.resource_matrix.subclasses.martial_classes import routes
from dpr.resource_matrix.subclasses.martial_fury import fury_routes


TARGET = dict(hp=10000, ac=10, count=1, saves=dict.fromkeys(("str","dex","con","int","wis","cha"),0))


def measure(turns,count=1,samples=40000):
    job=dict(target=dict(TARGET,count=count),turns=turns,salt=45)
    return node([job],samples,1745)[0][0]


class MartialSubclassTests(unittest.TestCase):
    def test_fury_prior_hits_by_target_and_turn(self):
        # Clockwork-style floor removes random misses in this isolated test.
        attack_a=attack([],2,20,rollFloor=10,furyMelee=True)
        fist=dict(attack_a,furyCombo=True)
        self.assertEqual(measure([[attack_a,fist,fist]],samples=64),9)
        self.assertEqual(measure([[attack_a,dict(fist,target=1),fist]],2,64),7)
        self.assertEqual(measure([[attack_a,fist],[fist]],samples=64),3.5)
        self.assertEqual(measure([[attack_a,dict(fist,newOwnerTurn=True),fist]],samples=64),7)

    def test_failed_save_riders_and_shared_roll(self):
        # Both auto-fail, only the first receives 2 extra, both receive 3.
        aoe=save([[1,1,1]],99,"dex",targets=2,failExtra=[[3,1]],firstFailExtra=[[2,1]])
        self.assertEqual(measure([[aoe]],2,64),10)
        self.assertEqual(measure([[dict(aoe,firstSaveFailProbability=0)]],2,64),4)
        missile=auto([],flat=1,oneRollRider=[[5,1]])
        self.assertEqual(measure([[missile,missile]],samples=64),7)

    def test_once_hit_vulnerability_and_hit_dice(self):
        strike=attack([],1,50,rollFloor=10,onceBonus=dict(key="one",flat=3))
        self.assertEqual(measure([[strike,strike,strike]],samples=64),6)
        self.assertEqual(measure([[strike,dict(strike,newOwnerTurn=True)]],samples=64),8)
        wounded=dict(strike,onceBonus=dict(key="wounded",flat=3,wounded=True))
        self.assertEqual(measure([[wounded]],samples=64),1)
        self.assertEqual(measure([[wounded,wounded]],samples=64),5)
        ray=attack([],1,50,rollFloor=10,oneRollRider=[[5,1]],oneRollRiderCrit=False)
        self.assertEqual(measure([[ray,ray]],samples=64),7)

    def test_save_disadv_first_reroll_penalty_and_event_gate(self):
        # DC 11 against +0 means 1/2 fail, disadvantage gives 3/4.
        base=save([],11,"dex",half=False,targets=2,flat=10)
        self.assertAlmostEqual(measure([[base]],2,64),10)
        self.assertAlmostEqual(measure([[dict(base,saveDisadv=True)]],2,64),15)
        self.assertAlmostEqual(measure([[dict(base,saveReroll=True)]],2,64),12.5)
        self.assertAlmostEqual(measure([[dict(base,savePenaltyDie=4)]],2,64),11.25)
        self.assertAlmostEqual(measure([[dict(base,triggerChance=.4)]],2,64),4)

    def test_mutually_exclusive_surge(self):
        table=[auto([],flat=8,tableFace=n,tableSides=8,tableKey="test") for n in range(1,9)]
        self.assertEqual(measure([table],samples=512),8)

    def test_fury_never_keeps_displaced_feat_attacks(self):
        for level in (4,11,12,16,20):
            for lane in ("close_sustained","ranged_sustained"):
                candidates=fury_routes(level,lane,native("Monk",level,lane))
                for r in candidates:
                    if r.loadout!="匕首／徒手":continue
                    for turn in r.turns:
                        self.assertLessEqual(sum(e.get("weapon")=="off" for e in turn),int(level>=12))
                        self.assertFalse(any(e.get("elf") for e in turn))
                        if lane.startswith("ranged"):
                            self.assertFalse(any(e.get("furyCombo") for e in turn))
        prior=native("Monk",3,"close_burst")
        self.assertEqual(fury_routes(3,"close_burst",prior),prior)

    def test_thief_second_turn_isnt_first_turn_burst(self):
        thief=next(s for s in catalog() if s.name=="Thief")
        for lane in ("close_burst","ranged_burst","close_sustained","ranged_sustained"):
            result=routes(thief,17,lane,native("Rogue",17,lane))
            second=any(e.get("newOwnerTurn") for r in result for t in r.turns for e in t)
            self.assertEqual(second,lane.endswith("sustained"))


if __name__=="__main__":
    unittest.main()
