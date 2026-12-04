"""Paired control conditions must price AoE and its displaced action together."""
import unittest

from dpr.resource_matrix.engine import node
from dpr.resource_matrix.model import LANES, Route, attack, auto, dice, save
from dpr.resource_matrix.opportunity import deployment
from dpr.resource_matrix.subclasses.team_opportunity import TeamOpportunity


class OpportunityTests(unittest.TestCase):
    def setUp(self):
        # Equal targets. 3x10 or 1x10, 50% hit. Spell alternative is 13 guaranteed.
        self.target=dict(count=3,hp=100,ac=11,saves={"dex":0,"con":0})
        hit=attack([],10,0)
        rows=[(Route("三击",[[dict(hit,count=3)]],reach=90),False),
              (Route("一击",[[hit]],reach=90),True),
              (Route("近距保底",[[auto([],flat=18)]],reach=20),False),
              (Route("定值",[[auto([],flat=13)]],reach=90),False)]
        high={i:(0,hp,0,0) for i,hp in enumerate((15,5,18,13))}
        baseline={(0,False):(18,"近距保底"),(0,True):(5,"一击"),
                  (60,False):(15,"三击"),(60,True):(5,"一击")}
        items=[(r,kind,i) for i,(r,kind) in enumerate(rows)]
        self.c=TeamOpportunity("Fighter",7,"ranged_aoe",self.target,items,high,baseline,node,24000,1421,
                               ["shining","web","stun","hold","grave","guiding"])
        self.aoe=Route("群伤",[[save(dice(6,6),11,"dex",targets=3)]],reach=90)

    def test_pure_fireball_still_loses_value_against_supported_shots(self):
        base=self.c.table(None)[60,False][0]
        key=self.c.key("shining",(1,),(0,),False,self.aoe)
        supported=self.c.table(key)[60,False][0]
        self.assertEqual(base,15)
        self.assertAlmostEqual(supported,22.5,delta=.30)
        self.assertAlmostEqual(self.c.table(key)[60,True][0],7.5,delta=.18)
        self.assertEqual(deployment(15,base),.5)
        self.assertEqual(deployment(15,supported),0)

    def test_guiding_applies_only_to_first_roll(self):
        key=self.c.key("guiding",(1,),(0,),False,self.aoe)
        self.assertAlmostEqual(self.c.table(key)[60,False][0],17.5,delta=.3)
        triple=self.aoe.variant(turns=self.aoe.turns*3)
        window=self.c.key("guiding",(1,),(0,1,2),False,triple)
        self.assertEqual((window.active,window.paid),(1,3))

    def test_pay_only_setup_or_actual_replaced_rounds(self):
        triple=self.aoe.variant(turns=self.aoe.turns*3)
        half=self.c.key("shining",(0,),(1,),False,triple)
        self.assertAlmostEqual(self.c.table(half)[0,False][0],18+(22.5-18)/3,delta=.18)
        setup=triple.variant(occupied=1/3,conc=True)
        self.assertIsNone(self.c.key("shining",(0,),(1,2),False,setup))
        first=self.c.key("shining",(0,),(0,),False,setup)
        self.assertAlmostEqual(self.c.table(first)[0,False][0],22.5,delta=.30)
        free=self.aoe.variant(occupied=0)
        self.assertIsNone(self.c.key("hold",(0,),(0,),False,free))

    def test_grave_does_not_boost_weapon_attacks(self):
        key=self.c.key("grave",(0,),(0,),False,self.aoe)
        self.assertEqual(self.c.table(key)[60,False][0],15)
        self.assertEqual(self.c.table(key)[0,False][0],18)


if __name__=="__main__":
    unittest.main()
