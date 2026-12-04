"""Named L20 weapon audit: independent dice checks and real same-turn gates."""
import unittest

from dpr.resource_matrix.model import CASES, read
from dpr.resource_matrix.subclasses.catalog import catalog
from dpr.tarrasque_weapons import (PHYSICAL,Plan,Strike,block,expected,t,tarrasque,
                                   weapon,weapon_candidates)


def subclass(name):
    return next(s for s in catalog() if s.name==name)


class TarrasqueWeaponTests(unittest.TestCase):
    def test_actual_stat_block_and_resistance_by_damage_type(self):
        m=tarrasque()
        self.assertEqual((m["ac"][0],m["hp"]["average"]),(25,697))
        self.assertEqual(set(m["resist"]),PHYSICAL)
        self.assertEqual(block((t("piercing",1,6,5),t("force",1,8)),False,False)[0],8.5)
        self.assertEqual(block((t("fire",18,6),t("poison",1,20)),True,False),(0,0))
        self.assertAlmostEqual(block((t("piercing",1,6,5),),False,True)[0],8.5)

    def test_boons_are_exclusive_and_resolved_after_actual_misses(self):
        a=weapon("piercing",6,5)
        plan=Plan("对照",(a,),5,"XPHB","")
        # +11 vs AC25: faces 14–19 normal, 20 critical. Each individual
        # physical hit floors the half (4 ordinary, 5.75 crit).
        self.assertAlmostEqual(expected(plan)[0],.30*4+.05*5.75)
        self.assertAlmostEqual(expected(Plan("保命中",(a,),5,"XPHB","",boon="prowess"))[0],.95*4+.05*5.75)
        self.assertAlmostEqual(expected(Plan("绕抗",(a,),5,"XPHB","",boon="irresistible",score=21))[0],
                               .30*8.5+.05*(12+21))

    def test_studied_is_next_roll_only_and_doesnt_stack_with_existing_advantage(self):
        s=Strike((t("force",flat=10),),11,study=True)
        plan=Plan("研究",(s,s),5,"XPHB","")
        base=.35;adv=1-.65**2
        self.assertAlmostEqual(expected(plan)[0],10*(base+base*base+(1-base)*adv))
        stable=Strike((t("force",flat=10),),11,study=True,advantage=True)
        self.assertAlmostEqual(expected(Plan("恒优",(stable,stable),5,"XPHB",""))[0],20*adv)

    def test_shining_and_stunning_grant_only_the_correct_attack_window(self):
        first=Strike((t("force",flat=10),),11,first=(t("radiant",flat=0),),shining=True)
        plain=Strike((t("force",flat=10),),11)
        # At most two events: an advantage can only be used after a prior hit.
        self.assertAlmostEqual(expected(Plan("闪耀",(first,plain),5,"XPHB",""))[0],
                               10*(.35+.35*(1-.65**2)+.65*.35))
        forced=Strike((t("cold",3,8),),fixed="half")
        self.assertAlmostEqual(expected(Plan("传奇抗性",(forced,),60,"XPHB",""))[0],6.5)

    def test_weapon_sources_and_distance(self):
        f={p.name:p for p in weapon_candidates("Fighter",None,"ranged_burst")}
        self.assertTrue(all(p.reach>=60 for p in f.values()))
        e=weapon_candidates("Fighter",subclass("Eldritch Knight"),"close_burst")
        self.assertTrue(any("双攻击动作各换一次轰雷剑" in p.name and p.reach==5 for p in e))
        self.assertTrue(any("冷开四环CME" in p.name and p.slot==4 for p in e))
        m=weapon_candidates("Monk",None,"close_burst")
        self.assertTrue(any("五次力场徒手" in p.name for p in m))
        fixed=weapon_candidates("ValorTurret",None,"close_burst")
        self.assertTrue(any("八环CME" in p.name for p in fixed))
        self.assertFalse(any("恩惠" in p.name or "轰雷" in p.name for p in fixed))

    def test_actual_companions_and_direct_concentration(self):
        primal=weapon_candidates("Ranger",subclass("Beast Master"),"ranged_burst")
        self.assertTrue(any("换击指挥" in p.name for p in primal))
        drake=weapon_candidates("Ranger",subclass("Drakewarden"),"close_burst")
        self.assertTrue(any("幼龙自己的撕咬" in p.note for p in drake))
        steel=weapon_candidates("Artificer",subclass("Battle Smith"),"ranged_burst")
        self.assertFalse(any("指令钢铁守卫" in p.name for p in steel))
        self.assertTrue(any("魔化" in p.name and "奥能震荡" in p.name for p in steel))

    def test_all_registered_identities_have_nonzero_deliverable_and_hard_no_kill(self):
        cases=[(k,None) for k in CASES]+[(s.cls,s) for s in catalog()]
        self.assertEqual(len(cases),153)
        current={s.key for _,s in cases if s}
        self.assertIn("Fighter/Banneret/FRHoF",current)
        self.assertNotIn("Fighter/Purple Dragon Knight (Banneret)/SCAG",current)
        for cls,spec in cases:
            for lane in ("close_burst","ranged_burst"):
                values=weapon_candidates(cls,spec,lane)
                with self.subTest(cls=cls,sub=getattr(spec,"name",""),lane=lane):
                    self.assertTrue(any(v.effective>0 for v in values))
                    self.assertTrue(all(v.raw==v.effective and v.kill==0 for v in values))
                    self.assertTrue(all(v.source and v.note and v.start and v.reach>=(60 if lane=="ranged_burst" else 5) for v in values))
                    self.assertTrue(all("至多" in v.note for v in values))


if __name__=="__main__":
    unittest.main()
