import unittest

from dpr.resource_matrix.engine import native
from dpr.resource_matrix.model import LANES, read
from dpr.resource_matrix.subclasses.catalog import catalog
from dpr.resource_matrix.subclasses import simulacrum
from dpr.resource_matrix.subclasses.hybrid_classes import routes as hybrid_routes


class UndeadSelfTemplateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.eben=next(s for s in catalog() if s.name=="Oath of the Ebon Blade")

    def test_permanent_warcraft_type_replaces_humanoid(self):
        f=next(f for f in read("class/class-deathknight.json")["classFeature"] if f["level"]==1 and f["name"]=="Death Coil")
        self.assertIn("Your creature type becomes Undead.",f["entries"])
        self.assertFalse(simulacrum.self_template_eligible("Paladin",self.eben))
        for obj in catalog():
            if obj.key!=self.eben.key:self.assertTrue(simulacrum.self_template_eligible(obj.cls,obj),obj.key)

    def test_only_external_documented_templates_can_be_deployed(self):
        for lv in (19,20):
            for lane in LANES:
                base=hybrid_routes(self.eben,lv,lane,native("Paladin",lv,lane))
                self.assertEqual(simulacrum.simulacrum_routes("Paladin",lv,lane,self.eben,"ordinary",base),[])
                after=simulacrum.simulacrum_routes("Paladin",lv,lane,self.eben,"ordinary+simulacrum",base)
                self.assertTrue(after,(lv,lane))
                for r in after:
                    self.assertTrue(r.access.allies>=1)
                    self.assertIn("1,500 GP",r.ledger)
                    self.assertIn("12小时",r.ledger)
                    self.assertIn("合格外来类人",r.ledger)
                    if lane.endswith("aoe"):
                        self.assertTrue("实名法师" in r.name or "实名德鲁伊" in r.name)
                        self.assertEqual(r.access.gear,2)
                        self.assertGreaterEqual(r.access.special,1)
                        self.assertGreater(r.unit_opportunity,0)
                    else:self.assertIn("历战武者",r.name)

    def test_humanoid_paladin_can_still_use_its_own_template(self):
        ref=next(s for s in catalog() if s.name=="Oath of Vengeance")
        self.assertTrue(simulacrum.self_template_eligible("Paladin",ref))
        for lane in ("close_sustained","ranged_sustained","close_burst","ranged_burst"):
            base=native("Paladin",19,lane)
            routes=simulacrum.simulacrum_routes("Paladin",19,lane,ref,"ordinary+simulacrum",base)
            self.assertTrue(any(not r.access.allies for r in routes),lane)


if __name__=="__main__":
    unittest.main()
