"""A paid main action competes only for the incremental HP in the same world."""
import unittest
from unittest.mock import patch
from dpr.area_routing import optional_action_credit,with_free_area
from dpr.resource_matrix.attribution import actor_job,measured
from dpr.resource_matrix.engine import node,solve_class_level
from dpr.resource_matrix.model import Access,Route,auto,targets
from dpr.resource_matrix.opportunity import alternatives
from dpr.resource_matrix.subclasses.deployment import combine_scopes,VARIANTS
from dpr.resource_matrix.subclasses.party_model import PartyChoices
from dpr.resource_matrix.subclasses.team_opportunity import CostWindow,TeamOpportunity

EMPTY=frozenset()
CHOICE=frozenset(("ring_arcanum",))

def r(name,flat,tag="",reach=10):
    return Route(name,[[auto([],flat)]],Access(),reach,"","施法",deploy=tag,conditions=tag)

def target(count=2):
    return dict(hp=100,ac=16,count=count,saves={"dex":3})

class RingAreaCredit(unittest.TestCase):
    def test_paired_sample_keeps_hp_cap_and_splits_deployed_actor(self):
        free=auto([],10,targets=2,ringFree=True)
        unit=auto([],7,pet=True,ownTurn=True,ringFree=True)
        paid=auto([],1,targets=2)
        turns=[[free,unit,paid]]
        job=actor_job(dict(target=target(),turns=turns,salt=7))
        self.assertTrue(job["freeAreaReport"])
        out=with_free_area([job],64,8123,node)[0]
        v=measured(Route("环与单位",turns),out)
        self.assertEqual((v.hp,v.unit_hp,v.free_hp,v.free_unit_hp),(29,7,27,7))
        self.assertEqual(optional_action_credit(v.hp,v.unit_hp,v.free_hp,v.free_unit_hp,90),(27,7))
        self.assertEqual(optional_action_credit(v.hp,v.unit_hp,v.free_hp,v.free_unit_hp,90,12),(27,7))
        noarea=actor_job(dict(target=target(1),turns=turns,salt=7))
        self.assertNotIn("freeAreaReport",noarea)
        basic=Route("旧格",[[paid]])
        self.assertIsNone(measured(basic,[1,1,0,0]).free_hp)
        self.assertIsNone(measured(basic,[1,1,0,0,0,0]).free_hp)

    def test_paid_alternative_excludes_retained_movement(self):
        motion=r("付线及移动",3,"ring_arcanum")
        motion=motion.variant(turns=[[auto([],41,ringFree=True),auto([],3)]])
        choices=alternatives("Wizard",15,"close_aoe",[motion])
        alt=next(a for a,_ in choices if "付线及移动" in a.name)
        self.assertEqual([x["flat"] for x in alt.turns[0]],[3])
        self.assertEqual(alt.deploy,"ring_arcanum")

    def test_scope_prices_a_paid_line_but_never_loses_free_entry(self):
        area=Route("免费入环和付费线",[[auto([],10,targets=2,ringFree=True),auto([],3,targets=2)]],Access(),10,"","施法")
        portfolio={"close_aoe":[area],"close_burst":[r("低成本",4),r("八环选法下的替代",40,"ring_arcanum")]}
        scopes={v:{EMPTY:.5,CHOICE:.5} for v in VARIANTS}
        captured={}
        def record(shares,outcomes):
            captured.update(outcomes)
            return combine_scopes(shares,outcomes)
        with patch("dpr.resource_matrix.engine.extend",lambda c,l,k,rows,t:rows),patch(
            "dpr.resource_matrix.subclasses.deployment.combine_scopes",record):
            solve_class_level("Wizard",15,32,128,817,portfolios=portfolio,simulation=node,lanes=("close_aoe",),deployments=scopes)
        hp=2*targets()[15,"close_aoe"]["hp"]
        self.assertAlmostEqual(captured[EMPTY]["base"]*hp/100,26)
        self.assertAlmostEqual(captured[CHOICE]["base"]*hp/100,20)
        self.assertEqual(captured[EMPTY]["alternatives"]["(0, False)"][0],4)
        self.assertEqual(captured[CHOICE]["alternatives"]["(0, False)"][0],40)

    def test_team_control_and_team_planner_bind_the_cost_scope(self):
        ordinary=r("普通",5);special=r("特选",40,"ring_arcanum")
        opps=[(ordinary,False,0),(special,False,1)]
        cost=TeamOpportunity("Wizard",15,"close_aoe",target(),opps,[(0,5),(0,40)],{(0,False):(5,"普通")},node,32,21,[])
        window=CostWindow("guiding",False,True,True,1,1)
        cost.rows[0].delta[("guiding",False)]=2
        cost.rows[1].delta[("guiding",False)]=8
        self.assertEqual(cost.table(window,EMPTY)[0,False][0],7)
        self.assertEqual(cost.table(window,CHOICE)[0,False][0],48)
        self.assertEqual(cost.table(None,CHOICE)[0,False][0],40)
        pc=PartyChoices.__new__(PartyChoices);pc.tables={};pc.results={}
        val=measured(ordinary,[5,5,0,0])
        def credit(v,d,gate,p,comparison=None,scope=EMPTY):
            return (cost.table(comparison,scope)[0,False][0],0)
        credit.scope_key=lambda scope:scope&CHOICE
        pc.credit=credit;pc.policies={"guiding":[(Access(),val,[(1,val,window)])]}
        self.assertEqual(pc.best("guiding",Access(),0,True,False,(0,0),EMPTY),(7,0))
        self.assertEqual(pc.best("guiding",Access(),0,True,False,(0,0),CHOICE),(48,0))

if __name__=="__main__":unittest.main()
