from math import fsum
from types import SimpleNamespace
import unittest

from dpr.resource_matrix.model import Route, dice, save
from dpr.resource_matrix.subclasses.catalog import catalog
from dpr.resource_matrix.subclasses.simulacrum_sources import methods,sim_deployment_weight
from dpr.simulacrum_funding import (
    SpellUse,arcana_allows,arcana_signature,funded_pair,funding_scopes,
    funding_tag,funding_weights,intervention_available,route_spells,snapshot_allows,
    tag_route,
)


def copy_plan(stage="fresh",slots=(),arcanum=(),spell=None):
    event=save(dice(1,6),17,"dex",castSpell=spell,simulacrumActor=True) if spell else None
    return SimpleNamespace(name="测试快照",stage=stage,slots=slots,arcanum=arcanum,
                           turns=[[event]] if event is not None else [[]],concentration="")


class SimulacrumFunding(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        records=catalog()
        cls.arc=next(s for s in records if s.name=="Arcana Domain")
        cls.thief=next(s for s in records if s.name=="Thief")
        cls.genie=next(s for s in records if s.name=="The Genie")

    def test_all_disjoint_sources_reproduce_previous_weights(self):
        for cls,spec in (("Wizard",None),("Bard",None),("Sorcerer",None),("Cleric",self.arc),
                         ("Cleric",None),("Rogue",self.thief),("Warlock",self.genie),("Paladin",None)):
            for level in (12,13,17,19,20):
                for opt in ("ordinary","ordinary+simulacrum","evocation+overload"):
                    for variant in ("base","scarce","rich","own_only","extreme"):
                        w=funding_weights(cls,level,spec,opt,variant)
                        self.assertTrue(set(w)<=set(methods(cls,level,spec,opt)))
                        self.assertTrue(all(x>=0 for x in w.values()))
                        self.assertAlmostEqual(fsum(w.values()),sim_deployment_weight(cls,level,spec,opt,variant),places=14)
        rolls=funding_weights("Rogue",17,self.thief,"ordinary")
        self.assertAlmostEqual(rolls["scroll"],.0525)
        self.assertAlmostEqual(rolls["wish_scroll"],.0075)
        self.assertEqual(funding_weights("Rogue",17,self.thief,"ordinary","own_only"),{})

    def test_scope_tags_and_separate_fresh_inventories(self):
        self.assertEqual(funding_tag("spell",("spell",)),"simulacrum")
        self.assertEqual(funding_tag("wish",("spell","wish")),"sim_wish")
        self.assertEqual(set(funding_scopes("Wizard",17,None,"ordinary")),{"sim_spell","sim_wish"})
        r=Route("同物理路线",[[]],deploy="simulacrum")
        self.assertEqual(tag_route(r,"spell",("spell","wish")).deploy,"sim_spell")
        spend9=copy_plan(slots=(9,))
        self.assertTrue(snapshot_allows("Wizard",17,None,"spell",spend9,"ranged_burst"))
        self.assertFalse(snapshot_allows("Wizard",17,None,"wish",spend9,"ranged_burst"))
        self.assertTrue(snapshot_allows("Wizard",17,None,"wish",copy_plan(slots=(7,)),"ranged_burst"))
        self.assertFalse(snapshot_allows("Wizard",17,None,"spell",spend9,"ranged_sustained"))

    def test_divine_intervention_only_consumed_by_its_actual_source(self):
        self.assertEqual(intervention_available("intervention"),0)
        self.assertEqual(intervention_available("wish"),1)
        self.assertEqual(intervention_available("spell"),1)
        self.assertEqual(intervention_available("intervention",2),1/16)
        self.assertEqual(intervention_available("intervention",5),10/16)
        self.assertEqual(intervention_available("intervention",8),1)
        self.assertEqual(intervention_available("intervention",8,replica=True),0)
        self.assertEqual(intervention_available("intervention",4,required_rests=6),0)

    def test_arcana_check_is_joint_by_printed_spell_level(self):
        allow=lambda source,own=(),cp=(),**kw:arcana_allows(20,self.arc,"ordinary",source,own,cp,**kw)
        self.assertFalse(allow("wish",["Meteor Swarm"]))
        self.assertFalse(allow("wish",[],["Meteor Swarm"]))
        self.assertTrue(allow("intervention",["Meteor Swarm"],["Meteor Swarm"]))
        self.assertTrue(allow("wish",["Mass Heal"],["Gate"]))
        self.assertTrue(allow("wish",[],["Meteor Swarm"],donor=True))
        self.assertTrue(allow("wish",[SpellUse("Meteor Swarm","item")]))
        self.assertFalse(allow("spell",["Finger of Death"]))
        self.assertTrue(allow("boon",["Finger of Death"]))
        self.assertFalse(allow("intervention",["Disintegrate"],["Chain Lightning"]))
        self.assertTrue(allow("intervention",["Disintegrate"],["Sunbeam"]))
        self.assertFalse(allow("intervention",["Mind Blank"],["Maze"]))
        self.assertIsNone(arcana_signature(16,self.arc,"ordinary",["Disintegrate"]))
        self.assertEqual(arcana_signature(20,self.arc,"ordinary",["Sunburst","Fire Storm","Mass Heal"]),())

    def test_genie_arcanum_is_not_a_pact_slot_or_free_ninth(self):
        legal=copy_plan(slots=(7,),arcanum=(7,))
        self.assertTrue(snapshot_allows("Warlock",17,self.genie,"wish",legal,"ranged_burst"))
        self.assertFalse(snapshot_allows("Warlock",17,self.genie,"wish",legal,"ranged_sustained"))
        self.assertFalse(snapshot_allows("Warlock",13,self.genie,"boon",copy_plan(slots=(8,),arcanum=(8,)),"ranged_burst"))
        self.assertFalse(snapshot_allows("Warlock",19,self.genie,"wish",copy_plan(slots=(9,),arcanum=(9,)),"ranged_burst"))
        self.assertFalse(snapshot_allows("Warlock",19,self.genie,"boon",copy_plan(slots=(7,7),arcanum=(7,7)),"ranged_burst"))
        self.assertTrue(snapshot_allows("Warlock",19,self.genie,"boon",copy_plan(slots=(9,),arcanum=(9,)),"ranged_burst"))
        own=Route("本体",[[]])
        self.assertFalse(funded_pair("Warlock",19,"ranged_burst",self.genie,"ordinary","wish",own,
                                     copy_plan(spell="Power Word Kill")))
        self.assertTrue(funded_pair("Warlock",19,"ranged_burst",self.genie,"ordinary","wish",own,
                                    copy_plan(stage="donor_caster",spell="Power Word Kill")))
        blade=Route("灾厄之刃＋武器戏法",[[]])
        self.assertIn(SpellUse("Blade of Disaster"),route_spells(blade))
        self.assertFalse(funded_pair("Warlock",19,"close_burst",self.genie,"ordinary","wish",blade,copy_plan()))

    def test_owner_form_and_provenance_tags_survive_preselection(self):
        r=Route("完全变形术·成年金龙（预警）",[[save(dice(12,10),21,"dex",selfForm=True)]])
        self.assertIn(SpellUse("True Polymorph"),route_spells(r))
        self.assertFalse(funded_pair("Cleric",20,"ranged_burst",self.arc,"ordinary","wish",r,copy_plan()))
        self.assertTrue(funded_pair("Cleric",20,"ranged_burst",self.arc,"ordinary","intervention",r,copy_plan()))
