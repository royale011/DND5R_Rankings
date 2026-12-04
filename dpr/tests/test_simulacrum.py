"""Verify named resources, manufacture, actor identity, caps and deployment."""
import unittest

from dpr.resource_matrix.engine import native,node
from dpr.resource_matrix.model import LANES,Route,dice, read, save, spell_data
from dpr.resource_matrix.subclasses.catalog import catalog
from dpr.resource_matrix.subclasses.simulacrum import (
    _caster_donor, _donor_plan, sim_boon_weight, sim_deployment_weight, simulacrum_routes,
    turret_replacement_witness)
from dpr.resource_matrix.subclasses.simulacrum_copy import CopyPlan,as_copy,free_plans
from dpr.simulacrum_funding import arcana_allows, funded_pair, route_spells, source_weights
from dpr.resource_matrix.subclasses.simulacrum_sources import copy_budget,methods,snapshot


def sub(name):
    return next(s for s in catalog() if s.name==name)


class SimulacrumTests(unittest.TestCase):
    def test_exact_unlocks_and_no_origin_shortcut(self):
        for cls in ("Wizard","Bard"):
            self.assertFalse(methods(cls,12,None,"ordinary"))
            self.assertEqual(methods(cls,13,None,"ordinary"),("spell",))
        self.assertFalse(methods("Sorcerer",16,None,"ordinary"))
        self.assertEqual(methods("Sorcerer",17,None,"ordinary"),("wish",))
        self.assertFalse(methods("Cleric",19,None,"ordinary"))
        self.assertEqual(methods("Cleric",20,None,"ordinary"),("intervention",))
        self.assertEqual(methods("Cleric",17,sub("Arcana Domain"),"ordinary"),("spell","wish"))
        self.assertEqual(methods("Warlock",17,sub("The Genie"),"ordinary"),("wish",))
        self.assertFalse(methods("Warlock",16,sub("The Genie"),"ordinary"))
        self.assertEqual(methods("Rogue",13,sub("Thief"),"ordinary"),("scroll","wish_scroll"))
        for cls in ("Fighter","Monk","Rogue","Barbarian","ValorTurret"):
            self.assertEqual(sim_boon_weight(cls,20),0.)
            self.assertEqual(methods(cls,20,None,"ordinary+simulacrum"),())

    def test_boon_prerequisite_and_sensitivity(self):
        for cls,s in (("Fighter","Eldritch Knight"),("Rogue","Arcane Trickster"),("Monk","Warrior of the Mystic Arts")):
            spec=sub(s)
            self.assertEqual(sim_boon_weight(cls,18,spec),0)
            self.assertGreater(sim_boon_weight(cls,19,spec),.1)
        for cls in ("Cleric","Druid","Paladin","Ranger"):
            self.assertLess(sim_boon_weight(cls,19),sim_boon_weight(cls,19,variant="loose"))
        self.assertGreater(sim_boon_weight("Artificer",19),sim_boon_weight("Paladin",19))
        p=[sim_deployment_weight("Wizard",17,None,"ordinary",v) for v in ("scarce","base","rich")]
        self.assertTrue(0<p[0]<p[1]<p[2]<1)
        self.assertAlmostEqual(sim_deployment_weight("Wizard",13,None,"ordinary"),.68*.45*.48)
        with self.assertRaises(ValueError):methods("Wizard",20,None,"ordinary+overload+simulacrum")

    def test_maker_slot_is_removed_from_its_self_copy(self):
        self.assertNotIn(7,snapshot("Wizard",17,None,"spell"))
        self.assertIn(9,snapshot("Wizard",17,None,"spell"))
        self.assertNotIn(9,snapshot("Wizard",17,None,"wish"))
        self.assertIn(7,snapshot("Wizard",17,None,"wish"))
        self.assertIn(9,snapshot("Cleric",20,None,"intervention"))
        self.assertLessEqual(max(snapshot("Rogue",20,sub("Arcane Trickster"),"boon")),4)
        r=copy_budget("Sorcerer",17,None,"wish","used",True)
        self.assertLess(max(r),8)
        self.assertFalse(copy_budget("Bard",13,None,"spell","empty",True))

    def test_limit_an_attuned_copy_and_cold_start(self):
        for cls in ("Wizard","Sorcerer"):
            r=simulacrum_routes(cls,17,"ranged_aoe",None,"ordinary",native(cls,17,"ranged_aoe"))
            self.assertTrue(r)
            for row in r:
                copied=[e for tr in row.turns for e in tr if e.get("simulacrumActor")]
                self.assertTrue(copied)
                self.assertTrue(all(e["pet"] and e["ownTurn"] for e in copied))
                self.assertIn(row.deploy,("sim_spell","sim_wish") if cls=="Wizard" else ("simulacrum",))
                self.assertFalse(any(e.get("tattoo") or e.get("vorpal") or e.get("weapon") in ("main","off") for e in copied))
                self.assertGreater(row.unit_opportunity,0.)
                if row.name.startswith("临战祈愿"):
                    self.assertTrue(all(e.get("simulacrumActor") for e in row.turns[0]))
            double=[x for x in r if all(any(bool(e.get("simulacrumActor"))==side and e.get("castSpell")=="Meteor Swarm"
                           for e in x.turns[0]) for side in (False,True))]
            if cls=="Wizard":
                self.assertTrue(double)
                self.assertTrue(all(x.access.special and x.deploy=="sim_spell" for x in double))
            else:self.assertFalse(double)

    def test_each_funding_route_keeps_its_own_snapshot_and_outside_donor(self):
        base=native("Wizard",17,"ranged_aoe")
        rr=simulacrum_routes("Wizard",17,"ranged_aoe",None,"ordinary",base)
        for source in ("spell","wish"):
            group=[r for r in rr if r.deploy=="sim_"+source]
            self.assertTrue(group)
            self.assertTrue(any("实名法师／四环火球术" in r.name for r in group))
            if source=="wish":
                self.assertFalse(any("Meteor Swarm" in {x.name for x in route_spells(r,replica=True)} for r in group))
        weights=source_weights("Wizard",17,None,"ordinary")
        self.assertAlmostEqual(weights["spell"],.236096)
        self.assertAlmostEqual(sum(weights.values()),.55311616)
        # The normal caster with one origin retains the ordinary persisted tag.
        one=simulacrum_routes("Wizard",13,"ranged_aoe",None,"ordinary",native("Wizard",13,"ranged_aoe"))
        self.assertEqual({r.deploy for r in one},{"simulacrum"})

    def test_arcana_top_choice_is_filtered_before_pruning_and_fixed_for_both_actors(self):
        spec=sub("Arcana Domain")
        def r(name,damage):
            return Route(name,[[save([],19,"dex",flat=damage,targets=3,castSpell=name)]],reach=150,loadout="施法")
        # Deliberately offer an illegal top pick for each manufacture branch.
        base=[r("Meteor Swarm",150),r("Finger of Death",120),r("Flame Strike",50)]
        rr=simulacrum_routes("Cleric",20,"ranged_aoe",spec,"ordinary",base)
        self.assertEqual({p.deploy for p in rr},{"sim_spell","sim_wish","sim_intervention"})
        def spells(q,copy):return {x.name for x in route_spells(q,replica=copy)}
        groups={k:[p for p in rr if p.deploy=="sim_"+k] for k in ("spell","wish","intervention")}
        for k,rs in groups.items():
            for p in rs:
                owner=route_spells(p,replica=False);copy=route_spells(p,replica=True)
                self.assertTrue(arcana_allows(20,spec,"ordinary",k,owner,copy,donor="实名" in p.name),p.name)
            self.assertTrue(any("实名法师" in p.name for p in rs))
        self.assertTrue(any("Meteor Swarm" in spells(p,False) for p in groups["spell"]))
        self.assertFalse(any("Finger of Death" in spells(p,False) for p in groups["spell"]))
        self.assertFalse(any("Meteor Swarm" in spells(p,False)|spells(p,True) for p in groups["wish"]))
        self.assertTrue(any("Finger of Death" in spells(p,False) for p in groups["wish"]))
        self.assertTrue(any("Meteor Swarm" in spells(p,False) and "Meteor Swarm" in spells(p,True) for p in groups["intervention"]))

    def test_one_mystic_arcanum_per_rank_even_with_an_independently_funded_copy(self):
        from dpr.resource_matrix.subclasses.simulacrum import _fixed_sheet
        spec=sub("The Genie")
        self.assertIsNone(_fixed_sheet("Warlock",19,spec,"ordinary","wish",("Blade of Disaster",)))
        self.assertIsNone(_fixed_sheet("Warlock",19,None,"ordinary+simulacrum","boon",("Blade of Disaster","Power Word Kill")))
        self.assertIsNotNone(_fixed_sheet("Warlock",19,None,"ordinary+simulacrum","boon",("Blade of Disaster","Blade of Disaster")))
        for lane in ("close_burst","ranged_burst","ranged_aoe"):
            base=native("Warlock",17,lane)
            rr=simulacrum_routes("Warlock",17,lane,spec,"ordinary",base)
            for r in rr:
                self.assertEqual(r.deploy,"simulacrum")
                used=route_spells(r,replica=False)
                self.assertFalse(any(x.via=="class" and spell_data()[x.name][0]["level"]==9 and x.name!="Wish" for x in used),r.name)
        # The outsider, unlike the matching self copy, possesses its own sheet.
        actual=sub("Arcana Domain")
        own=Route("母体",[[save([],19,"dex",castSpell="Meteor Swarm")]])
        stranger=CopyPlan("实名供体",[[as_copy(save([],19,"con",castSpell="Finger of Death"))]],60,"donor_caster")
        self.assertTrue(funded_pair("Cleric",20,"ranged_aoe",actual,"ordinary","spell",own,stranger))

    def test_two_actors_distinct_turn_actions_and_shared_victim_hp(self):
        giant=next(m for m in read("bestiary/bestiary-xmm.json")["monster"] if m["name"]=="Stone Giant")
        group=dict(hp=giant["hp"]["average"],ac=giant["ac"][0],saves={"dex":int(giant["save"]["dex"])},count=3)
        fire=save(dice(8,6),16,"dex",targets=3,castSpell="Fireball")
        one,two=node([dict(target=group,turns=[tr],salt=19) for tr in ([fire],[fire,as_copy(fire)])],32000,522021)
        self.assertAlmostEqual(one[1],62.625)
        self.assertAlmostEqual(two[1],125.25,delta=.5)
        weak=dict(group,hp=10)
        capped=node([dict(target=weak,turns=[[fire,as_copy(fire)]],salt=19)],4096,522021)[0]
        self.assertGreater(capped[0],100)
        self.assertLessEqual(capped[1],30)
        self.assertGreater(capped[1],29.8)

    def test_actual_npc_and_scroll_resource(self):
        mage=_caster_donor(19,"ranged_aoe")
        self.assertEqual(mage.turns[0][0]["dice"][0][:2],[9,6])
        self.assertEqual(mage.turns[0][0]["dc"],14)
        self.assertGreater(mage.unit_override,0)
        spec=sub("Thief")
        cold=simulacrum_routes("Rogue",13,"ranged_burst",spec,"ordinary",native("Rogue",13,"ranged_burst"))
        books=[r for r in cold if r.name.startswith("临战快手")]
        self.assertTrue(books)
        for r in books:
            self.assertEqual(r.access.gear,2)
            self.assertFalse(r.turns[0][0].get("edge"))
            self.assertFalse(r.turns[0][0].get("simulacrumActor"))
            self.assertTrue(any(e.get("simulacrumActor") for e in r.turns[0]))

    def test_monk_initiative_exception_and_witness(self):
        spec=sub("Warrior of the Mystic Arts")
        p=free_plans("Monk",19,"close_sustained",spec,"ordinary+simulacrum")
        fl=next(x for x in p if "完美专注" in x.name)
        self.assertTrue(all(row[0]["count"]==5 for row in fl.turns))
        vet=_donor_plan(19,"ranged_sustained")
        self.assertEqual(vet.turns[0][0]["count"],2)
        self.assertIsNone(_donor_plan(19,"ranged_aoe"))
        self.assertEqual(methods("ValorTurret",20,None,"ordinary"),())
        v=turret_replacement_witness(20)
        self.assertEqual(len(v.turns[0]),2)
        self.assertTrue(v.turns[0][1]["simulacrumActor"])
        self.assertEqual(v.turns[0][1]["count"],7)


if __name__=="__main__":
    unittest.main()
