"""Damage totals, cost of optional deployments and physical damage sources."""
import unittest
from dpr.resource_matrix.attribution import actor_job, measured
from dpr.resource_matrix.engine import node, solve_class_level
from dpr.resource_matrix.model import Route, Access, auto, attack, dice, LANES
from dpr.resource_matrix.subclasses.deployment import EMPTY, VARIANTS, relevant_scopes

class OwnershipTests(unittest.TestCase):
    target={"hp":10,"count":1,"ac":10,"saves":{}}

    def value(self,route,**kwargs):
        job=actor_job(dict(target=self.target,turns=route.turns,boon=False,salt=1,**kwargs))
        return measured(route,node([job],64,123)[0])

    def test_effective_hp_is_allocated_in_action_order(self):
        hero=auto([],7);unit=auto([],8,deployedActor=True)
        for turn,expected in (([hero,unit],3),([unit,hero],8)):
            value=self.value(Route("两个行动者",[turn]))
            self.assertEqual((value.raw,value.hp,value.unit_raw,value.unit_hp),(15,10,8,expected))
        changed=self.value(Route("本人形态",[[dict(unit,pet=True,selfForm=True)]]))
        self.assertEqual((changed.hp,changed.unit_hp),(8,0))

    def test_independent_initiative_and_cold_first_turn(self):
        hero=auto([],7)
        unit=auto([],8,deployedActor=True,npcInitiative=30,ownerInitiative=0)
        fast=self.value(Route("已到场",[[hero,unit]]))
        cold=self.value(Route("刚登场",[[hero,dict(unit,npcCold=True)]]))
        self.assertEqual((fast.hp,fast.unit_hp),(10,8))
        self.assertEqual((cold.hp,cold.unit_hp),(7,0))
        self.assertEqual(self.value(Route("迟到的群攻",[[dict(unit,npcCold=True)]])).hp,0)

    def test_two_creatures_do_not_share_one_initiative(self):
        first=auto([],4,deployedActor=True,npcId="first",npcInitiative=30,ownerInitiative=0)
        last=auto([],8,deployedActor=True,npcId="last",npcInitiative=-30,ownerInitiative=0)
        v=self.value(Route("各自先攻",[[auto([],7),last,first]]))
        self.assertEqual((v.raw,v.hp,v.unit_raw,v.unit_hp),(19,10,12,4))

    def test_form_keeps_only_the_features_it_actually_retains(self):
        from dpr.resource_matrix.resources import assistance
        from dpr.resource_matrix.subclasses.other_resources import overload
        from dpr.resource_matrix.subclasses.transformation import transformation_routes
        retained=next(r for r in transformation_routes("Wizard",13,"close_burst") if "谭森" in r.name)
        self.assertTrue(any("队友加速" in r.name for r in assistance("Wizard",13,"close_burst",retained)))
        bodies=[r for r in transformation_routes("Wizard",19,"close_aoe")
                if "Fireball" in r.name and r.loadout=="本职形态" and not r.boon]
        self.assertTrue(bodies)
        self.assertEqual(len(overload(19,bodies)),len(bodies))

    def test_scopes_do_not_give_a_unit_to_every_encounter(self):
        scope=frozenset(("binding",));mix={k:{EMPTY:.8,scope:.2} for k in VARIANTS}
        route=Route("本人固定",[[auto([],1)]]*3)
        combined=Route("已有绑定者",[[auto([],1),auto([],2,deployedActor=True)]]*3,deploy="binding")
        portfolios={l:[] for l in LANES};lane="close_sustained";portfolios[lane]=[route,combined]
        row=solve_class_level("Wizard",1,64,128,portfolios=portfolios,lanes=[lane],deployments=mix)[2][lane]
        hp=row["target"]["hp"]
        self.assertAlmostEqual((row["base"]-row["unit"])*hp/100,1)
        self.assertAlmostEqual(row["unit"]*hp/100,.4)
        self.assertAlmostEqual(row["base"]-row["noLongPrep"],row["unit"])
        self.assertEqual(relevant_scopes(mix,{""})["base"],{EMPTY:1.})

    def test_unit_rider_does_not_take_the_weapon_credit(self):
        body=attack([],2,100,onceBonus={"key":"drake","flat":3,"deployedActor":True})
        v=self.value(Route("武器加灌注",[[body]]))
        self.assertGreater(v.unit_hp,0)
        self.assertAlmostEqual(v.unit_hp/v.hp,.6)
