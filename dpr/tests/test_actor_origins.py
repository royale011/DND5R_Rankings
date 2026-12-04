import unittest

from dpr.resource_matrix.model import Route,attack,dice,save
from dpr.resource_matrix.attribution import deployed_event
from dpr.resource_matrix.subclasses.actor_origins import mark_origins


class ActorOriginTest(unittest.TestCase):
    def test_homunculus_item_versus_owner_spell(self):
        effect=save(dice(3,8),17,"con",targets=3)
        store=Route("储法物品·粉碎音波",[[effect,effect]],reach=60)
        aoe=mark_origins("Artificer",14,"ranged_aoe",[store])[0]
        self.assertEqual([deployed_event(e) for e in aoe.turns[0]],[False,True])
        burst=mark_origins("Artificer",14,"ranged_burst",[store])[0]
        self.assertEqual(burst.turns,[[effect]])

    def test_dragon_spirit_breath_follows_but_potion_is_the_owner(self):
        bite=attack(dice(1,6),9,10,pet=True)
        spell=attack(dice(2,10),0,10,cantrip=True)
        breath=save(dice(2,6),17,"dex")
        dragon=Route("龙类召唤术＋克敌",[[bite,breath],[bite,breath,spell],[bite,breath,spell]],reach=60)
        result=mark_origins("Wizard",12,"ranged_sustained",[dragon])[0]
        self.assertEqual([deployed_event(e) for e in result.turns[1]],[False,True,True])
        potion=Route("巨龙威仪药水·成年金龙吐息",[[breath]])
        self.assertTrue(mark_origins("Wizard",18,"ranged_burst",[potion])[0].turns[0][0]["selfForm"])

    def test_during_owner_action_is_distinct_from_its_source(self):
        cannon=attack(dice(3,8),0,11,pet=True,classCompanion=True,ownTurn=True)
        own=attack(dice(2,6),5,11,weapon="main")
        r=Route("主人施法／双炮台",[[own,cannon,cannon]])
        done=mark_origins("Artificer",15,"ranged_burst",[r])[0]
        self.assertEqual([deployed_event(e) for e in done.turns[0]],[False,True,True])
        self.assertNotIn("pet",done.turns[0][1])
        build=Route("CME炮台·龙怒",[[own]])
        self.assertIs(mark_origins("ValorTurret",20,"close_burst",[build])[0],build)

    def test_independent_familiar_and_trigger_on_the_owner_turn(self):
        pet=attack(dice(1,8),7,9,pet=True,count=2)
        flame=save(dice(2,10),17,"dex",deployedActor=True,ownerTurnTrigger=True)
        r=Route("Battle Familiar·当战召唤",[[dict(pet,triggerChance=.5)],[pet],[pet]])
        result=mark_origins("Druid",10,"ranged_sustained",[r])[0]
        self.assertEqual(result.turns[0][0]["npcInitiative"],3)
        self.assertTrue(result.turns[0][0]["npcCold"])
        self.assertNotIn("triggerChance",result.turns[0][0])
        burst=Route("邪魔召唤术·散咒触发恶魔亡爆",[[flame,pet]])
        self.assertEqual(mark_origins("Warlock",11,"ranged_burst",[burst])[0].turns,[[flame]])
