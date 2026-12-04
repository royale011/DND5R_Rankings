import unittest

from dpr.lightning_ring import (SPELL, beam_targets, cast_resources, crossings, lightning_ring_routes,
                                replace_lightning_ring, source_for, trace)
from dpr.resource_matrix.engine import node, route_job
from dpr.resource_matrix.model import Route, targets
from dpr.resource_matrix.subclasses.catalog import catalog


def route(cls,level,lane,action,geometry="ordinary",enemy="none",support=False,spend=1,**kw):
    options=lightning_ring_routes(cls,level,lane,geometry=geometry,enemy=enemy,support=support,**kw)
    return next(r for r in options if r.access.spend==spend and "／"+action in r.name)


class LightningRingTest(unittest.TestCase):
    def test_qualified_level_and_independent_eighth_level_choice(self):
        arc=next(s for s in catalog() if s.name=="Arcana Domain")
        for cls in ("Druid","Sorcerer","Wizard","Warlock","Bard"):
            self.assertIsNone(source_for(cls,14))
            self.assertIsNotNone(source_for(cls,15))
        self.assertIsNone(source_for("Cleric",16,arc))
        self.assertEqual(source_for("Cleric",17,arc),"arcana")
        self.assertIsNone(source_for("Cleric",17,arc,selected_eighth="Maze"))
        self.assertIsNone(source_for("Warlock",19,selected_eighth="Demiplane"))
        self.assertIsNone(source_for("ValorTurret",20))
        self.assertIsNone(source_for("Fighter",20))
        self.assertEqual(source_for("Fighter",19,source="siberys"),"siberys")
        self.assertIsNone(source_for("Fighter",19,option="ordinary+simulacrum",source="siberys"))

    def test_literal_five_foot_steps_limited_by_the_actual_action(self):
        self.assertEqual(trace(1,"open",30).groups,((0,),)*3)
        self.assertEqual(trace(1,"open",60).groups,((0,),)*6)
        self.assertEqual(trace(1,"open",180).groups,((0,),)*18)
        self.assertEqual(trace(1,"open",30,first=False).feet,30)
        self.assertEqual(trace(2,"ordinary",30).groups,((1,),(0,)))
        self.assertEqual(trace(2,"open",30).groups,((0,1),)*3)
        self.assertEqual(trace(2,"open",30).beam,(0,1))
        self.assertEqual(beam_targets((2,0),(-1,0),((0,0),(0,1))),(0,))
        self.assertEqual(beam_targets((2,0),(-4,1),((0,0),(0,1))),(0,1))
        for steps in ([(-1,0)],[(2,0),(1,0),(0,0)]):
            with self.assertRaises(ValueError):crossings((3,0),steps,((0,0),),30)
        with self.assertRaises(ValueError):crossings((3,0),[(2,0),(3,0)],((0,0),),5)

    def test_independent_fight_branch_and_arcanum_cannot_fund_two_fights(self):
        self.assertEqual(cast_resources("Wizard",15,"slots"),(8,))
        self.assertEqual(cast_resources("Wizard",17,"slots"),(8,9))
        self.assertEqual(cast_resources("Warlock",20,"arcanum"),("八环秘奥",))
        for cls,lv,miss in (("Warlock",20,True),("Wizard",15,True),("Wizard",17,False)):
            r=route(cls,lv,"close_sustained","动作发射直线")
            for tr in r.turns:
                ring=[e for e in tr if e.get("castSpell")==SPELL]
                other=[e for e in tr if e.get("castSpell")!=SPELL]
                if miss:
                    self.assertTrue(ring and all(e["tableFace"]==1 for e in ring))
                    self.assertTrue(other and all(e["tableFace"]==2 for e in other))
                else:self.assertTrue(ring and not any("tableFace" in e for e in ring))

    def test_single_edge_pair_and_controlled_mount_use_the_correct_actor_actions(self):
        trace0=trace(2,"one_edge",30)
        self.assertEqual([sum(t in hit for hit in trace0.groups) for t in (0,1)],[3,1])
        self.assertEqual(trace0.beam,(0,1))
        m=route("Wizard",20,"close_aoe","动作发射直线",geometry="one_edge",mount=100)
        self.assertEqual(set(m.deploy.split("+")),{"ring_edge","ring_steed"})
        pulse=[e for e in m.turns[0] if e.get("ringTrigger")=="光环移入"]
        self.assertEqual(sum(e["target"]==0 for e in pulse),20)
        self.assertEqual(sum(e["target"]==1 for e in pulse),1)
        self.assertEqual(m.turns[0][-1]["targets"],2)
        for speed,count in ((100,20),(110,22)):
            q=route("Bard",20,"close_burst","动作发射直线",geometry="open",mount=speed)
            self.assertIn("ring_steed",q.deploy)
            self.assertEqual("ring_steed_longstrider" in q.deploy,speed==110)
            self.assertEqual(sum(e.get("ringTrigger")=="光环移入" for e in q.turns[0]),count)
            self.assertFalse(any(e.get("deployedActor") for tr in q.turns for e in tr))
            self.assertFalse(any("动作疾走" in r.name for r in lightning_ring_routes("Wizard",20,"close_burst",geometry="open",mount=speed)))
        self.assertEqual(lightning_ring_routes("Warlock",20,"close_burst",geometry="open",mount=100),[])

    def test_terrain_and_enemy_gates_are_required_and_never_owner_burst(self):
        r=route("Warlock",20,"close_sustained","动作疾走",geometry="open",enemy="pursuit",support=True)
        self.assertEqual(set(r.deploy.split("+")),{"ring_arcanum","ring_edge","ring_hold","ring_chase"})
        self.assertTrue(r.access.allies==1 and r.conc)
        for tr in r.turns:
            self.assertEqual(sum(e.get("ringTrigger","").startswith("敌方") for e in tr),2)
            self.assertFalse(any(e.get("deployedActor") for e in tr))
        self.assertEqual(lightning_ring_routes("Druid",17,"close_burst",enemy="end"),[])
        a=route("Wizard",17,"close_aoe","动作疾走",geometry="open")
        self.assertEqual(a.deploy,"ring_pair")
        self.assertTrue(all(e["targets"]==2 for e in a.turns[0]))
        normal=route("Wizard",17,"close_aoe","保留主要动作")
        self.assertEqual(normal.occupied,0)
        original=[Route("闪电环·光环与射线",[[]]),Route("其他法术",[[]])]
        self.assertEqual([r.name for r in replace_lightning_ring("Wizard",10,"close_aoe",None,original)],["其他法术"])

    def test_free_arcanum_allows_a_second_spell_but_keeps_one_ninth_choice(self):
        q=route("Warlock",20,"close_burst","心灵尖啸",geometry="open")
        self.assertEqual([e["castSpell"] for e in q.turns[0]],[SPELL]*3+["Psychic Scream"])
        self.assertFalse(any("心灵尖啸" in r.name for r in lightning_ring_routes("Warlock",20,"close_burst",selected_ninth="Wish")))
        self.assertFalse(any("心灵尖啸" in r.name for r in lightning_ring_routes("Wizard",20,"close_burst")))
        q=route("Wizard",20,"close_sustained","心灵尖啸",source="siberys",casting_mod=5)
        self.assertEqual(sum(e.get("castSpell")=="Psychic Scream" for tr in q.turns for e in tr),1)
        self.assertEqual(q.deploy,"ring_siberys")
        self.assertFalse(q.boon)

    def test_valor_and_bladesong_pay_to_reach_five_feet_and_do_not_duplicate_the_bonus(self):
        valor=next(s for s in catalog() if s.name=="College of Valor")
        wizard=next(s for s in catalog() if s.name=="Bladesinger")
        def actual(cls,s,title):
            q=route(cls,20,"close_sustained",title,geometry="open",spec=s,mount=0)
            return ([sum(e.get("kind")=="attack" for e in tr) for tr in q.turns],
                    [sum(e.get("ringTrigger")=="光环移入" for e in tr) for tr in q.turns])
        self.assertEqual(actual("Bard",valor,"勇气额外攻击·克敌先机"),([2,3,3],[3,2,2]))
        self.assertEqual(actual("Wizard",wizard,"剑歌额外攻击·克敌先机"),([2,2,3],[3,3,3]))
        restricted=route("Bard",20,"close_sustained","勇气额外攻击·克敌先机",spec=valor,mount=0)
        self.assertEqual([sum(e.get("ringTrigger")=="光环移入" for e in t) for t in restricted.turns],[1,0,0])

    def test_area_counterfactual_preserves_actual_free_steps_mount_and_end_position(self):
        for action,support,mount,free,total in (("保留主要动作",False,0,3,3),
                ("动作发射直线",False,0,3,4),("动作疾走",False,0,3,6),
                ("动作疾走",True,0,12,18),("动作发射直线",False,100,20,21)):
            r=route("Wizard",20,"close_aoe",action,geometry="open",support=support,mount=mount)
            self.assertEqual(sum(bool(e.get("ringFree")) for e in r.turns[0]),free)
            self.assertEqual(len(r.turns[0]),total)
        r=route("Warlock",15,"close_aoe","动作疾走",geometry="open",spend=0,enemy="end",mount=0)
        self.assertTrue(any(e.get("ringFree") and e.get("ringTrigger")=="敌方结束" for e in r.turns[0]))
        self.assertFalse(any(e.get("ringFree") for e in r.turns[0] if e["tableFace"]==2))
        solo=route("Wizard",20,"close_burst","动作疾走",geometry="open")
        self.assertEqual(sum(bool(e.get("ringFree")) for tr in solo.turns for e in tr),3)

    def test_numerical_first_turn_and_paid_action_regressions(self):
        lane="close_burst";lv=20;target=targets()[lv,lane]
        choices=[route("Wizard",lv,lane,"动作发射直线",geometry="open"),
                 route("Wizard",lv,lane,"动作疾走",geometry="open"),
                 route("Wizard",lv,lane,"动作疾走",geometry="open",support=True)]
        vals=node([route_job("Wizard",lv,lane,r,target) for r in choices],32768,9498)
        for sample,expected in zip(vals,(59.275,87.30,261.90)):
            self.assertAlmostEqual(sample[0],expected,delta=.35)
            self.assertAlmostEqual(sample[1],sample[0],delta=.01)
