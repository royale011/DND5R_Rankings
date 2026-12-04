import unittest

from dpr.resource_matrix.model import CASES, spell_data
from dpr.resource_matrix.subclasses.catalog import catalog
from dpr.tarrasque_spells import (
    MELEE, SAVE_HALF, Hit, Packet, attack_sequence, monster,
    packet_result, reroll_gain, source_rank, spell_candidates,
)


def find(cls,name,lane="ranged_burst",spec=None):
    return next(r for r in spell_candidates(cls,spec,lane) if r.name==name)


def subclass(name):
    return next(s for s in catalog() if s.name==name)


class TarrasqueSpellTests(unittest.TestCase):
    def test_real_monster_and_referenced_spells(self):
        m=monster()
        self.assertEqual((m["hp"]["average"],m["ac"][0]),(697,25))
        self.assertEqual(set(m["immune"]),{"fire","poison"})
        self.assertEqual(set(m["resist"]),{"piercing","bludgeoning","slashing"})
        self.assertTrue(any("6/Day" in t["name"] for t in m["trait"]))
        for name,*_ in (*SAVE_HALF,*MELEE):
            self.assertIn(name,spell_data())
        for name,*_ in SAVE_HALF:
            self.assertIn("half",str(spell_data()[name][0]["entries"]).lower(),name)
        self.assertEqual(find("Wizard","魔法飞弹").raw,0)
        self.assertEqual(find("Warlock","魔能爆").kill,0)
        self.assertAlmostEqual(find("Wizard","律令死亡").effective,78.)
        self.assertAlmostEqual(find("Wizard","律令死亡／咒能爆发之恩惠").effective,81.)
        self.assertAlmostEqual(find("Wizard","流星爆").effective,packet_result(Packet(20,6,"bludgeoning"),True)[0])

    def test_genuine_melee_spell_roll_and_distance(self):
        self.assertAlmostEqual(attack_sequence((Hit((Packet(10,6,"force"),),11,crit=18),)*2)[0],35)
        self.assertAlmostEqual(attack_sequence((Hit((Packet(10,6,"force"),),11,crit=18),)*2,boon=True)[0],65.7125)
        self.assertFalse(any(r.name.startswith("致伤术") for r in spell_candidates("Cleric",None,"ranged_burst")))
        self.assertTrue(any("灵体武器" in r.name and r.raw>0 for r in spell_candidates("Cleric",None,"ranged_burst")))
        self.assertEqual(find("Wizard","毕格比之手／英勇战斗之恩惠").slot,9)

    def test_real_spell_lists_and_mutually_exclusive_arcanum(self):
        self.assertEqual(source_rank("Ranger",None,"Power Word Kill"),(0,""))
        self.assertEqual(source_rank("ValorTurret",None,"Power Word Kill"),(0,""))
        self.assertEqual(source_rank("Warlock",None,"Fractured Awareness")[0],7)
        self.assertEqual(source_rank("Cleric",subclass("Arcana Domain"),"Power Word Kill")[0],9)
        self.assertEqual(source_rank("Fighter",subclass("Eldritch Knight"),"Blight")[0],4)
        self.assertFalse(any(r.name=="律令死亡／咒能爆发之恩惠" for r in spell_candidates("Warlock")))
        self.assertFalse(any("律令死亡" in r.name and "灾厄之刃" in r.name for r in spell_candidates("Warlock")))
        self.assertAlmostEqual(find("Druid","学派宗师之恩惠／破碎神识＋Moonfire").raw,55.)

    def test_no_retroactive_surge_or_extra_slot(self):
        self.assertAlmostEqual(reroll_gain(12,12,5),16.3396117764351)
        r=find("Sorcerer","强效律令死亡＋定向狂涌额外动作／免位破碎神识",
               spec=subclass("Wild Magic Sorcery"))
        self.assertAlmostEqual(r.raw,78+16.3396117764351+32.75)
        self.assertEqual(r.kill,0)
        self.assertNotIn("迅捷",r.name)
        self.assertAlmostEqual(find("Warlock","律令死亡＋五环灵体武器／英勇战斗之恩惠",
                              spec=subclass("Vestige Patron")).raw,101.9)

    def test_discipline_is_a_feature_not_a_spell_and_the_tail_is_not_zero(self):
        sub=subclass("Discipline Domain")
        far=find("Cleric","神圣干预光耀易伤＋圣光箭十发／英勇战斗之恩惠",spec=sub)
        close=find("Cleric","神圣干预光耀易伤＋圣光箭十发／英勇战斗之恩惠","close_burst",sub)
        self.assertAlmostEqual(far.raw,123+(1-.35**10)*32)
        self.assertGreater(far.kill,0)
        self.assertLess(far.kill,1e-15)
        self.assertGreater(far.raw,close.raw)
        self.assertEqual(far.maximum,900)
        self.assertAlmostEqual(find("Cleric","干预死灵易伤／死亡之触＋九环灵体武器／塑能专家／英勇战斗之恩惠",
                                    spec=subclass("Death Domain")).effective,141.8)

    def test_all_subjects_and_lanes_return_finite_position_legal_records(self):
        cases=[(c,None) for c in CASES]+[(s.cls,s) for s in catalog()]
        for cls,spec in cases:
            for lane,dist in (("close_burst",5),("ranged_burst",60)):
                for r in spell_candidates(cls,spec,lane):
                    self.assertGreaterEqual(r.reach,dist)
                    self.assertLessEqual(r.effective,r.raw+1e-9)
                    self.assertTrue(0<=r.kill<=1 and 0<=r.effective<=697)
