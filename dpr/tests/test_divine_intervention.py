import unittest
from types import SimpleNamespace

from dpr.resource_matrix.engine import node
from dpr.resource_matrix.model import Route, attack, budget, dice, save, targets
from dpr.resource_matrix.subclasses.intervention import (
    cleric_recovery, cleric_routes, prayer_routes, prayer_witness, war_divine_strike,
)


WAR=SimpleNamespace(name="War Domain")


def route(name,lane,spec=None,level=10,spend=1):
    return next(r for r in cleric_routes("Cleric",level,lane,spec)
                if r.name==name and r.access.spend==spend)


class DivineInterventionTests(unittest.TestCase):
    def test_level_ten_four_published_control_values(self):
        # Synthetic AC 18.5 is equally split between AC 18 and AC 19.
        # Critical weapon/spell dice double. Guided Strike cannot rescue a 1.
        sword=.95*7.5+.05*4.5
        rider=(.95+.05)*4.5
        spell=.5*33+.5*16.25
        expected=[2*(.575*23+.05*18),2*(.95*23+.05*18),2*sword+rider,spell+sword+rider]
        self.assertEqual([round(n,3) for n in expected],[28.25,45.5,19.2,36.475])
        routes=[route("神圣干预圣居／力场易伤·灵体武器","ranged_burst"),
                route("神圣干预圣居／力场易伤·灵体武器","ranged_burst",WAR),
                route("神圣干预圣居／挥砍易伤·战争祭司","close_burst",WAR),
                route("致伤术／战争祭司＋神圣打击","close_burst",WAR)]
        jobs=[dict(target=targets()[10,"close_burst"],turns=r.turns,salt=99) for r in routes]
        for value,exp in zip(node(jobs,65536,84203),expected):
            self.assertAlmostEqual(value[1],exp,delta=.24)

    def test_physical_weapon_and_its_rider_have_different_types(self):
        r=route("神圣干预圣居／挥砍易伤·战争祭司","close_burst",WAR)
        hit,rider=r.turns[0]
        self.assertEqual((hit["damageType"],hit["damageMultiplier"]),("slashing",2))
        self.assertEqual((rider["damageType"],rider["damageMultiplier"]),("radiant",1))
        self.assertTrue(rider["ifHit"] and rider["followHitCrit"])
        unrelated=Route("普通施法",[[]])
        spell=route("神圣干预圣居／力场易伤·灵体武器","ranged_burst",WAR)
        self.assertFalse(war_divine_strike(10,[r,spell,unrelated]))
        leg=Route("致伤术／战斗祭司",[[save(dice(6,10),17,"con"),attack(dice(1,8),3,7,weapon="main")]])
        self.assertEqual(war_divine_strike(10,[leg])[0].turns[0][-1]["dice"],dice(1,8))

    def test_war_gods_minimum_cast_is_not_the_upcast_and_is_nonconcentration(self):
        regular=route("灵体武器＋本人无位动作","ranged_burst",WAR)
        blessing=route("战神祝福／免专注二环灵体武器","ranged_burst",WAR)
        self.assertEqual(regular.turns[0][0]["dice"],dice(4,8))
        self.assertEqual(blessing.turns[0][-1]["dice"],dice(1,8))
        self.assertTrue(regular.conc)
        self.assertFalse(blessing.conc)
        self.assertNotIn("boostMissDie",blessing.turns[0][-1])
        self.assertTrue(all(r.name!="战神祝福／免专注二环灵体武器／导引" for r in
                            cleric_routes("Cleric",10,"ranged_sustained",WAR)))

    def test_real_precast_and_slot_paid_before_switch(self):
        pool=budget("Cleric",10,True)
        self.assertEqual(pool[:2],(5,4))
        keep=route("原专注保留／干预圣居＋天界魂灵","ranged_sustained")
        switch=route("改换原专注／干预圣居＋灵体武器","ranged_sustained")
        self.assertTrue(all(any(e.get("pet") for e in tr) for tr in keep.turns))
        self.assertFalse(any(e.get("pet") for tr in switch.turns for e in tr))
        self.assertEqual(switch.turns[0][0]["dice"],dice(3,8))
        self.assertEqual(switch.access.special,1)
        inside=route("预施灵体卫士／当轮干预圣居·移动触发","close_burst",WAR)
        self.assertEqual(len(inside.turns[0]),3)
        self.assertTrue(inside.turns[0][0]["ongoingTick"])
        cold=route("冷启动干预圣居／次轮灵体卫士","close_aoe")
        self.assertEqual(cold.turns[0],[])
        self.assertEqual([len(t) for t in cold.turns],[0,1,1])

    def test_restocking_never_adds_an_extra_turn(self):
        f=prayer_witness("Fighter",20,"close_sustained")
        self.assertEqual((f.restocked,f.extra_uses),(2,2))
        self.assertEqual([tr[0]["count"] for tr in f.before],[4,4,4])
        self.assertEqual([tr[0]["count"] for tr in f.after],[8,8,4])
        for opts in ({"spent":0},{"turns_left":0},{"already_blessed":True},
                     {"safe_minutes":10},{"safe_minutes":60,"ordinary_prepared":False}):
            self.assertEqual(prayer_witness("Fighter",20,"close_sustained",**opts).extra_uses,0)
        self.assertEqual(prayer_witness("Fighter",17,"close_burst",turns_left=1).extra_uses,1)
        self.assertEqual(prayer_witness("Fighter",17,"close_burst",turns_left=1,
                         safe_minutes=10,ordinary_slot=False).extra_uses,1)
        self.assertFalse(prayer_routes("Fighter",20,"ranged_aoe",None))

    def test_foregone_natural_recovery_and_war_priest_self(self):
        self.assertEqual(prayer_witness("Monk",15,"close_sustained",new_initiative=True).extra_uses,0)
        self.assertEqual(prayer_witness("Monk",13,"close_sustained",new_initiative=True,class_recovery_ready=True).extra_uses,0)
        monk=prayer_witness("Monk",13,"close_sustained")
        self.assertEqual((monk.restocked,monk.extra_uses),(13,3))
        self.assertEqual([monk.before[0][0]["count"],monk.after[0][0]["count"]],[3,5])
        self.assertEqual(prayer_witness("Warlock",20,"ranged_sustained",safe_minutes=1,class_recovery_ready=True).extra_uses,0)
        pact=prayer_witness("Warlock",11,"ranged_sustained",turns_left=2)
        self.assertEqual((pact.restocked,pact.extra_uses),(3,2))
        self.assertTrue(all(t[0]["castSpell"]=="Synaptic Static" for t in pact.after))
        selfcast=route("自己治疗祷言／当轮战争祭司","close_burst",WAR)
        self.assertTrue(selfcast.turns[0][0].get("weapon"))
        self.assertEqual(selfcast.access.allies,0)
        self.assertEqual(selfcast.deploy,"intervention")
        self.assertEqual(cleric_recovery(10,3,5),(1,5))
        self.assertEqual(cleric_recovery(10,0,0),(0,0))
