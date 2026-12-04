"""Independent long preparations must preserve paid terrain and spell selections."""
import unittest
from unittest.mock import patch
from dpr.resource_matrix.model import Access,Route,auto,save,dice,targets
from dpr.resource_matrix.subclasses import planar,simulacrum as sim
from dpr.resource_matrix.subclasses.catalog import catalog
from dpr.resource_matrix.subclasses.simulacrum_copy import CopyPlan,as_copy
from dpr.resource_matrix.subclasses.simulacrum_features import subclass_spell_plans


def owner(name,flat,need="",cast=None,access=None):
    e=auto([],flat)
    if cast:e["castSpell"]=cast
    return Route(name,[[e]],access or Access(),10,"","施法",conditions=need)


def copy(name,need="",stage="fresh",cast=None):
    e=auto([],3)
    if cast:e["castSpell"]=cast
    return CopyPlan(name,[[as_copy(e)]],10,stage,conditions=need)


def subs(name):return next(s for s in catalog() if s.name==name)


class ConditionedDeployments(unittest.TestCase):
    def test_conditional_owner_keeps_fallback_and_price_in_both_combiners(self):
        base=[owner("普通",9),owner("开阔",80,"ring_edge"),owner("准备驹",150,"ring_edge+ring_steed",access=Access(special=1))]
        for rows in (sim._owners(base,targets()[20,"close_sustained"],"close_sustained"),
                     planar._owners(base,20,"close_sustained")):
            self.assertEqual({r.name for r in rows},{"普通","开阔","准备驹"})
        contracts=planar.planar_routes("Wizard",20,"close_sustained",None,base)
        self.assertTrue(contracts)
        self.assertTrue(any(r.conditions=="ring_edge+ring_steed" and r.access.special for r in contracts))
        self.assertTrue(any(not r.conditions for r in contracts))
        self.assertTrue(all(r.deploy for r in contracts))

    def test_distinct_copy_conditions_keep_separate_representatives(self):
        a=copy("常规");b=copy("已选其他秘奥","ring_other_arcanum")
        self.assertEqual({p.name for p in sim._best([a,b],targets()[20,"close_burst"],True)},
                         {"常规","已选其他秘奥"})

    def test_sharing_and_external_donor(self):
        r=owner("环",5,"ring_arcanum+ring_edge","Lightning Ring")
        self.assertIsNone(sim._merge(r,copy("不相容法职","ring_other_arcanum"),"wish",20,"close_burst",None,0))
        self.assertIsNone(sim._merge(r,copy("又一个环",cast="Lightning Ring"),"wish",20,"close_burst",None,0))
        ext=copy("外部法师","ring_other_arcanum+ring_pair",stage="donor_caster")
        m=sim._merge(r,ext,"wish",20,"close_burst",None,0)
        self.assertEqual(m.conditions,"ring_arcanum+ring_edge+ring_pair")
        self.assertEqual(m.deploy,"simulacrum")

    def test_eighth_slot_chosen_before_any_best_and_feature_source_does_not_spend_it(self):
        from dpr.simulacrum_funding import SpellUse
        for spec,cls,tag,other,always,way in [
                (subs("The Genie"),"Warlock","ring_arcanum","Maddening Darkness","Eldritch Blast","wish"),
                (subs("Arcana Domain"),"Cleric","ring_mastery","Abi-Dalzim's Horrid Wilting","Sunburst","spell")]:
            s=owner("持有这道八环",0,tag);seen=[]
            def limited(*a,accept_spells=None,**kw):
                seen.append(1)
                self.assertFalse(accept_spells((other,)))
                self.assertTrue(accept_spells((always,)))
                self.assertTrue(accept_spells((SpellUse(other,"feature"),)))
                return []
            with patch.object(sim,"limited_plans",limited),patch.object(sim,"subclass_spell_plans",return_value=[]):
                sim._source_representatives(cls,20,"ranged_burst",spec,"ordinary",way,[],[],[],s,
                                            targets()[20,"ranged_burst"],False,True,True,True)
            self.assertEqual(len(seen),2)

    def test_no_generic_clone_of_the_owners_personal_mount_or_ring(self):
        spec=subs("Arcana Domain");s=owner("闪电之环（8环）",100,"ring_steed","Lightning Ring")
        t=owner("闪电之环（8环）",110,"","Lightning Ring")
        self.assertEqual(subclass_spell_plans("Cleric",20,"close_burst",spec,"ordinary","spell","fresh",[s,t],[],
                                            targets()[20,"close_burst"]),[])


if __name__=="__main__":unittest.main()
