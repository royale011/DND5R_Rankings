import unittest

from dpr.resource_matrix.model import Access, budget, slots
from dpr.resource_matrix.subclasses.catalog import catalog
from dpr.resource_matrix.subclasses.transmutation_adept import (
    drag_damage_dice, group_attacks, speed_bonus, spike_drag, transmutation_adept_routes,
    transmutation_weight,
)
from dpr.resource_matrix.subclasses.transformation import self_form


class TransmutationAdeptTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.specs={s.name:s for s in catalog()}

    def test_half_caster_one_use_before_two_encounters_become_repeatable(self):
        args=("Paladin",None)
        def poly(level,lane):
            return [r for r in transmutation_adept_routes(args[0],level,lane,args[1])
                    if "变形术·巨猿" in r.name]
        self.assertFalse(poly(12,"ranged_sustained"))
        self.assertEqual(slots("Paladin",13).count(4),1)
        self.assertFalse(any(r.access==Access() for r in poly(13,"ranged_sustained")))
        self.assertTrue(any(r.access.spend and r.access.special for r in poly(13,"ranged_burst")))
        self.assertTrue(any(r.access==Access() for r in poly(15,"ranged_sustained")))
        objs=lambda lv:[r for r in transmutation_adept_routes("Paladin",lv,"ranged_sustained") if "活化物件" in r.name]
        self.assertTrue(objs(17))
        self.assertTrue(all(r.access.special==2 for r in objs(17)))
        self.assertTrue(any(r.access==Access() for r in objs(19)))

    def test_permanent_preparation_is_not_a_free_cast_or_a_legacy_invocation(self):
        legacy=self_form("Warlock",7,"close_sustained",None,"Polymorph",4,"变形术")
        self.assertTrue(legacy and all(r.access.build and r.access.special for r in legacy))
        rows=transmutation_adept_routes("Warlock",7,"close_sustained")
        self.assertTrue(any(r.access==Access() for r in rows))
        self.assertEqual(budget("Warlock",7,True),(4,))
        self.assertFalse(transmutation_adept_routes("Warlock",6,"ranged_sustained"))
        self.assertFalse(any(r.deploy or "完全变形" in r.name for r in transmutation_adept_routes("Cleric",20,"close_aoe")))

    def test_slot_tables_and_native_redundancy(self):
        for cls,name in (("Fighter","Eldritch Knight"),("Rogue","Arcane Trickster"),("Monk","Warrior of the Mystic Arts")):
            spec=self.specs[name]
            self.assertEqual(transmutation_weight(cls,20,spec),0)
            self.assertFalse(transmutation_adept_routes(cls,20,"ranged_sustained",spec))
        for cls in ("Wizard","Sorcerer","Bard","ValorTurret","Barbarian"):
            self.assertEqual(transmutation_weight(cls,20),0)
        self.assertGreater(transmutation_weight("Paladin",4),0)
        self.assertLess(transmutation_weight("Paladin",20),transmutation_weight("Cleric",20))
        self.assertFalse(any("活化物件" in r.name for r in transmutation_adept_routes("Cleric",20,"close_sustained",self.specs["Forge Domain"])))

    def test_animated_group_and_actual_turn(self):
        e=group_attacks(6,5,1,1,5,4)
        self.assertEqual([(v["count"],v["dice"],v["flat"]) for v in e],
                         [(1,[[3,6,1]],8),(1,[[3,12,1]],8)])
        with self.assertRaises(ValueError):group_attacks(5,3,1,1,3,4)
        r=next(r for r in transmutation_adept_routes("Druid",15,"ranged_sustained") if "远端首轮赶路" in r.name)
        self.assertEqual(r.turns[0],[])
        self.assertTrue(r.conc)
        self.assertFalse(r.turns[1][0].get("deployedActor"))
        self.assertTrue(r.turns[1][1]["deployedActor"])
        self.assertFalse(any("活化物件" in r.name for r in transmutation_adept_routes("Cleric",19,"ranged_burst")))

    def test_magical_augmentation_only_changes_this_turns_speed(self):
        self.assertEqual(speed_bonus("Spike Growth",2),10)
        self.assertEqual(speed_bonus("Polymorph",4),20)
        self.assertEqual(speed_bonus("Polymorph",3),0)
        self.assertEqual(speed_bonus("Jump",0),0)
        self.assertEqual(speed_bonus("Fireball",3),0)
        self.assertEqual(speed_bonus("Polymorph",4,own_turn=False),0)
        self.assertEqual(drag_damage_dice(30,10,30),2)
        self.assertEqual(drag_damage_dice(30,10,10),0)
        first=lambda enabled:spike_drag("Druid",6,"close_sustained",augmented=enabled)[0].turns[0][0]["dice"][0][0]
        self.assertEqual(first(True)-first(False),2)
