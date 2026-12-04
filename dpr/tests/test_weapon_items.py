from dataclasses import replace
import unittest

from dpr.resource_matrix.model import Access,Route,attack,dice
from dpr.resource_matrix.resources import equipment_routes
from dpr.resource_matrix.weapon_items import physical_weapon_items


def swing(obj,typ,hand="main",ability="str",mod=5,add=True,**kw):
    base=dice(2,6) if typ=="greatsword" else dice(1,8 if typ=="rapier" else 6)
    return attack(base+dice(1,8),mod if add else 0,6+mod,weapon=hand,weaponObject=obj,weaponType=typ,
                  attackAbility=ability,weaponAbilityMod=mod,usesAbilityDamage=add,**kw)


class PhysicalWeaponEquipment(unittest.TestCase):
    def test_one_real_weapon_on_return_to_main_and_switch_to_rapier(self):
        a=swing("main","shortsword",mastery="vex")
        b=swing("nick","scimitar","off",lightAttack="nick")
        c=swing("rapier","rapier","off",actionEconomy="bonus",lightAttack="dual")
        back=dict(a,actionEconomy="bonus",lightAttack="dual")
        r=Route("示例",[[a,b,c],[a,b,back]],loadout="双持")
        result=physical_weapon_items("Fighter",10,"close_sustained",r)
        main=next(x for x in result if x.access.gear==1 and "[主武器]" in x.name)
        self.assertEqual([e["bonus"] for e in main.turns[0]],[13,11,11])
        self.assertEqual([e["bonus"] for e in main.turns[1]],[13,11,13])
        nick=next(x for x in result if x.access.gear==1 and "[迅击副武器]" in x.name)
        self.assertEqual([e["bonus"] for e in nick.turns[0]],[11,13,11])

    def test_vorpal_conversion_and_two_distinct_attunements(self):
        a=swing("main","shortsword",mastery="vex")
        b=swing("nick","scimitar","off",lightAttack="nick")
        c=swing("rapier","rapier","off",actionEconomy="bonus",lightAttack="dual",mastery="vex")
        r=Route("示例",[[a,b,c]],loadout="双持")
        out=physical_weapon_items("Fighter",20,"close_burst",r)
        dual=next(x for x in out if x.name=="示例／升华龙怒[主武器]＋斩首[迅击副武器]＋血怒刺青")
        self.assertEqual([bool(e.get("vorpal")) for e in dual.turns[0]],[False,True,False])
        self.assertTrue(all(e.get("tattoo") for e in dual.turns[0]))
        plug=next(x for x in out if x.name=="示例／八环微元素插件＋升华龙怒[主武器]＋斩首[迅击副武器]（预警）")
        self.assertFalse(any(e.get("tattoo") for e in plug.turns[0]))
        self.assertTrue(all(e["dice"][-1]==[6,8,1] for e in plug.turns[0]))
        swap=next(x for x in out if x.name=="示例／斩首[另换刺剑]＋血怒刺青")
        self.assertEqual((swap.turns[0][-1]["weaponType"],swap.turns[0][-1]["dice"][0]),("scimitar",[1,6,1]))
        self.assertNotEqual(swap.turns[0][-1].get("mastery"),"vex")

    def test_potion_tripling_and_actual_ability_cost(self):
        a=swing("main","greatsword",mod=4,graze=4)
        b=swing("nick","scimitar","off",mod=4,add=False,lightAttack="nick")
        c=swing("rapier","rapier","off",ability="dex",mod=4,actionEconomy="bonus")
        r=Route("示例",[[a,b,c]],loadout="双持")
        out=physical_weapon_items("Fighter",20,"close_burst",r)
        giant=next(x for x in out if x.name=="示例／升华龙怒[主武器]＋血怒刺青＋巨化药水")
        aa,bb,cc=giant.turns[0]
        self.assertEqual(aa["dice"],[[6,6,1],[1,8,1],[3,6,1]])
        self.assertEqual((aa["bonus"],aa["flat"],aa["graze"]),(16,10,7))
        self.assertEqual((bb["dice"],bb["bonus"],bb["flat"]),([[3,6,1],[1,8,1]],13,0))
        self.assertEqual((cc["dice"],cc["bonus"],cc["flat"]),([[3,8,1],[1,8,1]],10,4))

    def test_nonreturning_throw_spends_one_physical_item_at_both_distances(self):
        for reach in (20,60):
            a=swing("main","handaxe",count=2)
            b=swing("nick","dagger","off",lightAttack="nick")
            r=Route("飞斧",[[a,b],[a,b],[a,b]],reach=reach,loadout="双持")
            rows=physical_weapon_items("Ranger",12,"ranged_sustained",r)
            for single in (v for v in rows if v.access.gear==1):
                self.assertEqual(sum(e.get("nat",0)==5 for t in single.turns for e in t),1)
            self.assertFalse(any("斩首" in v.name for v in rows))
            returning=replace(r,turns=[[dict(a,returningWeapon=True)] for _ in range(3)])
            enhanced=next(v for v in physical_weapon_items("Barbarian",12,"ranged_sustained",returning) if v.access.gear==1)
            self.assertTrue(all(t[0]["nat"]==5 and t[0]["count"]==2 for t in enhanced.turns))

    def test_cold_action_preserves_nick_and_bonus_once(self):
        a=swing("main","shortsword",mastery="vex")
        b=swing("nick","scimitar","off",lightAttack="nick")
        c=swing("rapier","rapier","off",actionEconomy="bonus",lightAttack="dual")
        r=Route("双持如潮",[[a]*8+[b,c]],Access(1),5,"真实两套四击。","双持")
        out=equipment_routes("Fighter",20,"close_burst",[r])
        cold=next(x for x in out if x.name=="双持如潮／八环微元素插件＋升华龙怒[主武器]＋血怒刺青（冷启）")
        self.assertEqual([e["weaponObject"] for e in cold.turns[0]],["main"]*4+["nick","rapier"])
        self.assertEqual(cold.access.spend,1)
        self.assertIsNone(physical_weapon_items("Sorcerer",20,"close_burst",r))
