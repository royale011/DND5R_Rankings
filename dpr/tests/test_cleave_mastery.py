"""Reference and regression tests for a triggered second attack with its own roll."""
import unittest
from dpr.cleave import cleave_route,geometry,official_routes,weapon_shares
from dpr.resource_matrix.engine import node
from dpr.resource_matrix.model import attack,dice
from dpr.resource_matrix.subclasses.catalog import catalog

class CleaveTests(unittest.TestCase):
    def test_grant_and_both_distances_are_required(self):
        main=attack(dice(1,10),4,7)
        def route(**kw):return cleave_route("横扫",main,4,2,10,weapon="Halberd",**kw)
        self.assertIsNone(route(mastered=False))
        self.assertIsNone(route(adjacent=False))
        self.assertIsNone(route(both_in_reach=False))
        with self.assertRaises(ValueError):cleave_route("错误武器",main,4,2,5,weapon="Longsword")
        negative=cleave_route("负力量",attack(dice(1,12),-1,2),-1,1,5,weapon="Greataxe")
        self.assertEqual(negative.turns[0][1]["flat"],-1)

    def test_expected_increment_and_once_per_turn(self):
        first=attack(dice(1,10),8,8)
        target=dict(hp=10000,count=2,ac=17,saves={})
        r=cleave_route("横扫",first,4,4,10,weapon="Halberd")
        main,second=r.turns[0]
        self.assertEqual((main["flat"],second["flat"],second["bonus"]),(8,4,8))
        trial=lambda tr,**kw:dict(target=target,turns=[tr],salt=21,**kw)
        measured,duplicate,with_main,ineligible=node([trial([main,second]),trial([main,second,second]),
              trial([main,second],countWeapons=True),trial([dict(main,triggerChance=0),second])],65536,2397)
        h=.60;crit=.05
        expected=(1-(1-h)**4)*(h*(5.5+4)+crit*5.5)
        self.assertAlmostEqual(measured[0],expected,delta=.10)
        self.assertEqual(measured,duplicate)
        self.assertGreater(with_main[0],measured[0]+9)
        self.assertEqual(ineligible[0],0)

    def test_other_hits_do_not_unlock_a_cleave(self):
        r=cleave_route("横扫",attack(dice(1,10),3,8),3,1,10,weapon="Halberd")
        first,second=r.turns[0]
        ordinary=attack([],0,100,markOnly=True)
        tar=dict(hp=10000,count=2,ac=10,saves={})
        job=dict(target=tar,turns=[[ordinary,dict(first,triggerChance=0),second]],salt=19)
        self.assertEqual(node([job],4096,82)[0][0],0)

    def test_reach_weapon_career_and_exclusive_marks(self):
        self.assertEqual(tuple(round(x,3) for x in geometry()),(.325,.575,.65))
        self.assertEqual(weapon_shares("Paladin",17,None,"ordinary@shield"),(0.,0.))
        self.assertEqual(official_routes("Fighter",20,"ranged_aoe"),[])
        specs={s.name:s for s in catalog()}
        def lanes(name,lv):return official_routes(specs[name].cls,lv,"ranged_aoe",specs[name])
        self.assertEqual(lanes("Path of the World Tree",9),[])
        self.assertTrue(lanes("Path of the World Tree",10))
        self.assertTrue(lanes("Echo Knight",3))
        self.assertTrue(lanes("Path of the Giant",14))
        own=official_routes("Paladin",11,"close_aoe",None,"ordinary")
        self.assertTrue(any(any(d[1]==8 for d in r.turns[0][1]["dice"]) for r in own))
        self.assertFalse(any(r.conc for r in official_routes("Fighter",17,"close_aoe")))
        ranger=official_routes("Ranger",11,"close_aoe",specs["Hunter"])
        self.assertTrue(any(sum(e.get("target")==1 for e in r.turns[0])==2 for r in ranger))
if __name__=="__main__":unittest.main()

