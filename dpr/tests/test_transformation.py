import unittest

from dpr.resource_matrix.model import Route
from dpr.resource_matrix.subclasses.catalog import catalog
from dpr.resource_matrix.subclasses.transformation import (
    form_deployment_weight, keep, transform_base, transformation_routes,
)
from dpr.resource_matrix.subclasses.transformation_forms import moves,monsters


class TransformationRules(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.specs={s.name:s for s in catalog()}

    def test_cold_action_and_same_turn_emanation(self):
        rows=transformation_routes("Wizard",17,"close_burst")
        cold=[r for r in rows if "形体变化" in r.name and "（冷启）" in r.name]
        self.assertTrue(cold)
        self.assertTrue(all(e["kind"]=="auto" and e["selfForm"] for r in cold for e in r.turns[0]))
        self.assertFalse(any("巨猿" in r.name and "（冷启）" in r.name for r in rows))

    def test_duration_cr_material_and_excluded_types(self):
        golem=next(m for m in moves("ranged_burst") if m.monster=="Iron Golem")
        self.assertFalse(keep(golem,"Shapechange",17))
        self.assertTrue(keep(golem,"True Polymorph",17))
        hippo=next(m for m in moves("close_sustained") if m.monster=="Hippopotamus")
        ape=next(m for m in moves("ranged_aoe") if m.monster=="Giant Ape")
        self.assertTrue(keep(hippo,"Animal Shapes",15))
        self.assertFalse(keep(ape,"Animal Shapes",20))
        self.assertFalse(keep(ape,"Polymorph",6))
        self.assertEqual(form_deployment_weight("Wizard",16),0)
        self.assertGreater(form_deployment_weight("Warlock",17),0)
        self.assertEqual(form_deployment_weight("Druid",20),0)
        self.assertGreater(form_deployment_weight("Cleric",17,self.specs["Arcana Domain"]),0)
        self.assertEqual(form_deployment_weight("ValorTurret",20),0)
        self.assertFalse(any(r.deploy=="form" for r in transformation_routes("Wizard",16,"ranged_aoe")))

    def test_versioned_mass_forms_and_giant_ape_rock(self):
        rows=transformation_routes("Wizard",17,"ranged_aoe")
        self.assertFalse(any("群体变形术" in r.name and r.access.special<2 for r in rows))
        rock=next(r for r in rows if r.name=="变形术·巨猿／掷岩（预警）" and len(r.turns)==3)
        self.assertEqual(rock.reach,90)
        self.assertEqual([(r[0]["dc"],r[0]["dice"],r[0]["targets"]) for r in rock.turns],
                         [(17,[[7,6,1]],3)]*3)
        self.assertEqual(rock.turns[1][0]["triggerChance"],1/6)
        self.assertEqual(rock.turns[2][0]["triggerChance"],1/6)

    def test_owner_and_controlled_object_have_different_turns(self):
        for lane in ("close_burst","ranged_burst"):
            rows=transformation_routes("Wizard",17,lane)
            self.assertFalse(any("物化" in r.name for r in rows))
            self.assertTrue(all(e.get("ownerTurnTrigger") for r in rows for t in r.turns
                                for e in t if e.get("deployedActor")))
        rows=transformation_routes("Wizard",17,"ranged_sustained")
        creations=[r for r in rows if "物化" in r.name]
        self.assertTrue(creations)
        for r in creations:
            self.assertEqual(r.deploy,"")
            self.assertTrue(r.conc)
            pets=[e for t in r.turns for e in t if e.get("deployedActor")]
            self.assertTrue(pets)
            self.assertFalse(any(e.get("selfForm") for e in pets))

    def test_later_turn_summons_and_actual_on_owner_turn_trigger(self):
        rows=transformation_routes("Wizard",11,"ranged_burst")
        self.assertFalse(any("暗影衍体召唤术" in r.name for r in rows))
        burst=next(r for r in rows if "散咒触发" in r.name)
        self.assertTrue(burst.turns[0][0]["deployedActor"])
        self.assertTrue(burst.turns[0][0]["ownerTurnTrigger"])
        self.assertEqual(burst.turns[0][0]["dice"],[[2,10,1]])
        self.assertEqual(burst.turns[0][0]["flat"],6)
        normal=Route("保留测试",[[]])
        old=Route("变形术·巨猿",[[]])
        self.assertEqual(transform_base("Wizard",11,"close_sustained",None,[normal,old]),[normal])
