import unittest
from functools import lru_cache

from dpr.resource_matrix.engine import native, node
from dpr.resource_matrix.model import Route, attack, dice, targets
from dpr.resource_matrix.subclasses.catalog import catalog
from dpr.resource_matrix.subclasses.hybrid_classes import FAMILIES, audit, routes
from dpr.resource_matrix.subclasses.hybrid_spellfire import spellfire_routes


@lru_cache(None)
def sample(name, level, lane):
    s=next(s for s in catalog() if s.name==name)
    return routes(s,level,lane,native(s.cls,level,lane))


class HybridSubclassChecks(unittest.TestCase):
    def test_non_damage_oath_inherits_and_hero_starts_at_one(self):
        s=next(s for s in catalog() if s.name=="Oath of the Holy")
        for lane in ("close_sustained","ranged_burst","ranged_aoe"):
            base=native("Paladin",20,lane)
            self.assertEqual(routes(s,20,lane,base),base)
        self.assertTrue(any(r.name.startswith("死亡缠绕") for r in sample("Oath of the Ebon Blade",1,"ranged_burst")))

    def test_warden_versus_independent_summon_on_first_turn(self):
        attack_routes=sample("Battle Smith",9,"ranged_burst")
        self.assertTrue(any(e.get("ownTurn") and e.get("classCompanion") for r in attack_routes for t in r.turns for e in t))
        shadow=[r for r in sample("Shadow Sorcery",9,"ranged_burst") if r.name.startswith("凶兆之兽")]
        self.assertTrue(any(e.get("saveDisadv") for r in shadow for t in r.turns for e in t))
        self.assertFalse(any(e.get("pet") for r in shadow for t in r.turns for e in t))

    def test_spell_storing_item_locks_and_artillerist_has_cold_setup(self):
        rows=sample("Artillerist",15,"ranged_aoe")
        self.assertFalse(any(r.name=="储法物品·粉碎音波" for r in rows))
        self.assertTrue(any(r.name.startswith("仆从储法火球术") for r in rows))
        both=[r for r in rows if r.name.startswith("双炮台／火球术")]
        self.assertTrue(any(r.access.special==1 and len(r.turns[0])==3 for r in both))
        self.assertTrue(any(r.access.special==0 and len(r.turns[0])==2 for r in both))

    def test_spellfire_affects_one_radiant_roll_per_turn(self):
        arrow=attack(dice(1,6),0,100,castSpell="True Strike")
        force=attack(dice(1,4),0,100,castSpell="Magic Missile")
        r=Route("示例",[[arrow,arrow,force]])
        rows=spellfire_routes("Paladin",12,"ranged_burst",[r])
        self.assertEqual(len(rows),2)
        new=rows[-1].turns[0]
        self.assertEqual(new[0]["oneRollRider"],dice(2,10))
        self.assertNotIn("oneRollRider",new[2])
        job={"target":dict(targets()[12,"ranged_burst"],ac=1,hp=1000),
             "turns":rows[0].turns,"salt":7}
        a,b=node([job,dict(job,turns=[new])],10000,1002)
        self.assertAlmostEqual(b[0]-a[0],11,delta=.35)
        self.assertEqual(len(spellfire_routes("Wizard",20,"ranged_burst",[Route("飞弹",[[force]])])),1)

    def test_all_hybrid_audits_and_all_official_levels_generate(self):
        base=lru_cache(None)(native)
        specs=[s for s in catalog() if s.cls in FAMILIES]
        self.assertEqual(len(specs),37)
        self.assertNotIn("Warlock/The Celestial/XGE",{s.key for s in specs})
        self.assertIn("Warlock/Celestial Patron/XPHB",{s.key for s in specs})
        for spec in specs:
            self.assertTrue(audit(spec))
            for lv in range(1,21):
                for lane in ("close_sustained","ranged_sustained","close_burst","ranged_burst","close_aoe","ranged_aoe"):
                    with self.subTest(subclass=spec.name,level=lv,lane=lane):
                        for r in routes(spec,lv,lane,base(spec.cls,lv,lane)):
                            self.assertEqual(r.reach<=15,lane.startswith("close"))
                            if not lane.endswith("aoe"):
                                self.assertEqual(len(r.turns),3 if lane.endswith("sustained") else 1)
