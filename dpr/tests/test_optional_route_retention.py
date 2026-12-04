import unittest
from unittest.mock import patch

from dpr.area_routing import alternative_group
from dpr.resource_matrix import engine
from dpr.resource_matrix.model import Route, auto, targets
from dpr.resource_matrix.subclasses import measure, planar, simulacrum
from dpr.resource_matrix.subclasses.catalog import catalog


class OptionalFieldRetentionTests(unittest.TestCase):
    def test_only_the_new_exclusive_encounters_change_the_estimate(self):
        target=targets()[15,"ranged_aoe"]
        e=auto([],8)
        other=auto([],4)
        paired=[dict(e,tableKey="闪电之环两场",tableFace=1,tableSides=2),
                dict(other,tableKey="闪电之环两场",tableFace=2,tableSides=2)]
        r=Route("测试", [paired], reach=60)
        self.assertEqual(engine.rough(r,target),6)
        self.assertEqual(simulacrum._rank(r,target),6)
        old=r.variant(turns=[[dict(x,tableKey="其他独立表") for x in paired]])
        self.assertEqual(engine.rough(old,target),12)
        self.assertEqual(simulacrum._rank(old,target),12)
        self.assertEqual(alternative_group(("x",),old),("x",))
        self.assertNotEqual(alternative_group(("x",),r),("x",))

    def test_owner_keeps_a_stronger_field_and_a_feasible_native_fallback(self):
        t=targets()[15,"ranged_aoe"]
        native=Route("保有法术",[[auto([],7)]],reach=60)
        same=native.variant(name="较弱的同类选择",turns=[[auto([],3)]])
        field=native.variant(name="新法术",turns=[[auto([],11,ringTrigger="光环移入")]])
        # Every option has the same action, formal cost, concentration and reach.
        for routes in ([same,native,field],[field,native,same]):
            self.assertEqual({r.name for r in planar._owners(routes,15,"ranged_aoe")},{"保有法术","新法术"})
            self.assertEqual({r.name for r in simulacrum._owners(routes,t,"ranged_aoe")},
                             {"保有法术","新法术","本体保留主动作"})

    def test_real_wizard_level15_retains_funded_earth_and_ring_in_both_deployments(self):
        l="ranged_aoe"
        with patch.object(measure,"LANES",(l,)):
            rr=measure.make_portfolios("Wizard",15,None,"ordinary",{l:engine.native("Wizard",15,l)})[l]
        names={(r.name,r.deploy) for r in rr}
        opts=("地脉喷发（7环）","闪电之环／职业八／九环位／普通接近／动作发射直线／另场六环阳炎射线")
        for spell in opts:
            self.assertIn(("异界誓缚·火蜥蜴／"+spell,"binding"),names)
            self.assertIn((spell+"＋拟像·Acid Splash（七环原生拟像术）","simulacrum"),names)
        target=targets()[15,l]
        for name,expected in zip(opts,(110.90625,57.99375)):
            choice=next(r for r in rr if r.name==name)
            self.assertAlmostEqual(engine.rough(choice,target),expected,places=10)
            self.assertAlmostEqual(simulacrum._rank(choice,target),expected,places=10)

    def test_actual_weapon_item_and_ally_extension_of_the_non_field_cast_survives(self):
        lane="close_burst"
        spec=next(s for s in catalog() if s.name=="Bladesinger")
        with patch.object(measure,"LANES",(lane,)):
            base=measure.make_portfolios("Wizard",19,spec,"ordinary",{lane:engine.native("Wizard",19,lane)})[lane]
        names={r.name for r in engine.extend("Wizard",19,lane,base,targets()[19,lane])}
        self.assertIn("Dragon's Breath（8环）／战斗魔法／升华龙怒武器",names)
        self.assertTrue(any(n.endswith("／队友加速") and "闪电之环" not in n for n in names))
