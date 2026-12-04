import unittest

from dpr.resource_matrix.model import Route, dice, save
from dpr.resource_matrix.subclasses.planar import planar_actor_turn, planar_routes, planar_weights
from dpr.resource_matrix.subclasses.planar_examples import spirit_turn, witness
from dpr.resource_matrix.subclasses.planar_opportunity import unit_opportunity
from dpr.resource_matrix.subclasses.planar_weights import binding_chance, capabilities


class PlanarDeploymentTests(unittest.TestCase):
    def test_actual_spell_lists_and_subclass_choices(self):
        self.assertEqual(capabilities("Cleric",9),(True,False,False,False))
        self.assertEqual(capabilities("Cleric",11),(True,True,False,False))
        self.assertEqual(capabilities("Druid",20),(True,False,False,False))
        self.assertEqual(capabilities("Sorcerer",11,"Divine Soul"),(True,True,False,False))
        self.assertEqual(capabilities("Warlock",14,"The Genie"),(True,False,False,False))
        self.assertTrue(capabilities("Warlock",17,"The Genie")[3])
        self.assertFalse(any(capabilities("ValorTurret",20)))

    def test_save_accounts_for_type_of_advantage_and_legendary_resistance(self):
        self.assertAlmostEqual(binding_chance("Salamander",17),.75)
        self.assertAlmostEqual(binding_chance("Felguard",17),.80)
        self.assertAlmostEqual(binding_chance("Planetar",19),.09)
        self.assertEqual(binding_chance("Solar",19),0.)
        self.assertAlmostEqual(binding_chance("Solar",19,resistances=0),.16)
        self.assertEqual(binding_chance("Solar",19,willing=True),1.)

    def test_probabilities_exclusive_gate_needs_a_relationship_and_di_saves_a_real_cost(self):
        for cls in ("Cleric","Druid","Warlock","Wizard","Bard","Sorcerer","Fighter"):
            for level in range(1,21):
                for env in ("scarce","base","rich","extreme","own_only","no_build","double_build"):
                    w=planar_weights(cls,level,None,env)
                    self.assertGreaterEqual(min(w.values()),0.)
                    self.assertLessEqual(sum(w.values()),1.)
        self.assertGreater(planar_weights("Cleric",10)["binding"],planar_weights("Cleric",9)["binding"])
        self.assertEqual(planar_weights("Cleric",20)["gate"],0)
        self.assertGreater(planar_weights("Cleric",20,None,"rich")["gate"],0)
        self.assertGreater(planar_weights("Warlock",9)["binding"],planar_weights("Warlock",9,None,"no_build")["binding"])

    def test_no_free_mortal_burst_no_two_singletons_as_area(self):
        for lane in ("close_burst","ranged_burst"):
            self.assertEqual(planar_routes("Cleric",20,lane,None,[]),[])
        self.assertEqual(planar_actor_turn("binding","Warlock","ranged_aoe"),[])
        self.assertEqual(planar_actor_turn("ally","Cleric","ranged_aoe",species="Deva"),[])
        deva_dao=planar_actor_turn("ally","Cleric","ranged_aoe")
        self.assertEqual(sum(x["kind"]=="save" for x in deva_dao),2)
        self.assertTrue(all(e["pet"] and e["deployedActor"] for e in deva_dao))
        self.assertEqual({e["tableFace"] for e in deva_dao},{2})
        self.assertTrue(all("npcInitiative" in e for e in deva_dao))

    def test_aoe_owner_and_ally_pay_separate_costs(self):
        lane="ranged_aoe"
        r=Route("法术",[[save(dice(8,6),17,"dex",targets=3)]],reach=150,loadout="施法")
        ways=planar_routes("Cleric",20,lane,None,[r])
        for w in ways:
            self.assertIsNotNone(w.unit_opportunity)
            self.assertGreaterEqual(w.unit_opportunity,0)
            if "保留本人行动" in w.name:self.assertEqual(w.occupied,0)
            else:self.assertFalse(w.turns[0][0].get("deployedActor",False))
        self.assertEqual(unit_opportunity("binding",20,lane),0)
        self.assertGreater(unit_opportunity("gate",20,lane),unit_opportunity("ally",20,lane))
        short=r.variant(reach=5)
        self.assertFalse(any(w.deploy=="ally" for w in planar_routes("Cleric",20,"close_aoe",None,[short])))

    def test_concrete_stat_blocks_and_supplementary_spirits(self):
        for name,rank in (("Battle Familiar",4),("Celestial Spirit",5),("Elemental Spirit",4)):
            self.assertEqual(spirit_turn(name,rank,10)[0]["count"],2)
        samples=witness(20,"ranged_aoe",4096)
        self.assertAlmostEqual(samples["Salamander"][1],21,places=8)
        self.assertGreater(samples["Planetar"][1],100)
        self.assertLess(samples["Dao"][1],80)
