"""Book eligibility, explicit targeting and the two-combat resource budget."""
import unittest
from dpr.resource_matrix.drops import martial, target_after_owner
from dpr.resource_matrix.engine import node
from dpr.resource_matrix.model import attack, dice, spell_data, targets
from dpr.resource_matrix.spells import spell_routes
from dpr.resource_matrix.subclasses.catalog import catalog
from dpr.resource_matrix.subclasses.new_spells import extra_blasts
from dpr.resource_matrix.subclasses import magen

class PublishedDrops(unittest.TestCase):
    def test_eligibility_and_successors(self):
        source=spell_data()
        self.assertEqual(source["Holy Nova"][1],{"Cleric"})
        self.assertEqual(source["Sticks to Snakes"][1],{"Ranger","Cleric","Druid"})
        self.assertFalse(source["Tether Essence"][1])
        keys={s.key for s in catalog()}
        self.assertIn("Fighter/Sorrow Knight/DnDBeyondDrops",keys)
        self.assertIn("Warlock/Celestial Patron/XPHB",keys)
        self.assertFalse({"Warlock/The Celestial/XGE","Wizard/Bladesinging/TCE",
                          "Fighter/Purple Dragon Knight (Banneret)/SCAG"}&keys)

    def test_low_level_weighted_chain_needs_a_sneak_trigger(self):
        row=martial("Rogue",2,"close_burst")[0]
        event=row.turns[0][0];self.assertTrue(event["sneakAdv"])
        self.assertFalse(event["edge"])
        self.assertEqual(event["graze"],3)
        high=next(r for r in martial("Rogue",4,"close_burst") if "十尺" in r.name and "巨武器大师" in r.name).turns[0][0]
        self.assertEqual(high["bonus"],5)  # Str half-ASI for GWM, Dex still 17
        self.assertTrue(high["sneakAdv"])

    def test_collision_retries_respect_loading_and_tactical_master(self):
        def collision(level):
            return next(r for r in martial("Fighter",level,"ranged_aoe") if "相撞" in r.name).turns[0][0]
        self.assertEqual(collision(8)["count"],1)
        self.assertEqual(collision(9)["count"],2)
        self.assertEqual(collision(20)["count"],4)
        self.assertEqual(collision(20)["link"]["targets"],2)
        self.assertTrue(collision(20)["triggerOnly"])

    def test_pack_style_replaces_the_competing_style_on_the_actual_weapon(self):
        from dpr.resource_matrix.drops import pack_styles
        from dpr.resource_matrix.model import Route
        main=attack(dice(1,10,3),5,8,weapon="main")
        heavy=Route("长柄",[[main,main]],reach=10,loadout="长柄/重武器")
        single=pack_styles("Fighter",8,"close_burst",[heavy])[0]
        self.assertEqual(len(single.turns[0]),2)
        self.assertEqual(single.turns[0][0]["dice"],dice(1,10))
        self.assertEqual(single.turns[0][0]["flat"],6)
        self.assertEqual(single.access.allies,1)
        peer=pack_styles("Fighter",8,"close_burst",[heavy],bonus=2)[0]
        self.assertEqual((peer.turns[0][0]["flat"],peer.deploy,peer.access.allies),(7,"pack_peer",1))
        off=dict(main,weapon="off",weaponAbilityMod=5,usesAbilityDamage=True)
        d=pack_styles("Paladin",8,"close_burst",[Route("双持",[[main,off]],loadout="双持")])[0]
        self.assertEqual(d.turns[0][1]["flat"],1)

    def test_one_misfired_dart_cancels_the_cast(self):
        n=5
        e=attack(dice(2,4),0,100,jimDarts=True,count=n)
        target=dict(hp=1000,ac=10,saves={},count=1)
        for adv in (False,True):
            miss=.05**(2 if adv else 1)
            crit=1-.95**(2 if adv else 1)
            expected=n*((1-miss-crit)*5+crit*12.5)*(1-miss)**(n-1)
            raw=node([dict(turns=[[dict(e,edge=adv)]],target=target,salt=3)],65536,12231)[0][0]
            self.assertAlmostEqual(raw,expected,delta=.17)

    def test_void_duration_does_not_become_one_turn_burst(self):
        def obtain(sus):
            return next(action for name,dist,action in extra_blasts(7,False,1,8,16,False,
                lambda n:n=="Void Star",13,"Wizard",sus) if name=="Void Star")
        self.assertEqual(len(obtain(False)),1)
        self.assertTrue(obtain(True)[1]["targetEnd"])
        self.assertGreater(target_after_owner(13,"ranged_sustained"),0)
        self.assertLess(target_after_owner(13,"ranged_sustained"),1)

    def test_independent_deployments_and_components(self):
        from dpr.resource_matrix.subclasses.adoption import probabilities
        self.assertFalse(magen.source("Wizard",12,None))
        self.assertEqual(magen.source("Wizard",13,None),"native")
        self.assertEqual(magen.source("Sorcerer",17,None),"wish")
        self.assertEqual(magen.source("Cleric",20,None),"intervention")
        self.assertEqual(magen.source("Ranger",19,None,"ordinary+magen"),"boon")
        self.assertEqual(magen.source("Ranger",19,None,"ordinary+simulacrum"),"")
        self.assertEqual(magen.source("Fighter",19,None,"ordinary+magen"),"")
        self.assertFalse(any("magen" in k and "simulacrum" in k for k in probabilities("Cleric",19)))
        self.assertAlmostEqual(sum(probabilities("Cleric",19).values()),1)
        self.assertEqual(magen.routes("Wizard",20,"ranged_burst",None,[]),[])
        single=magen.routes("Wizard",13,"ranged_sustained",None,[])[0]
        self.assertTrue(all(t[0]["npcId"]=="Galvan Magen" for t in single.turns))
        self.assertEqual(single.turns[0][0]["dc"],14)
        self.assertTrue(single.turns[1][0]["recharge"])
        self.assertEqual(single.turns[1][1]["count"],2)

    def test_blinding_requires_paid_hit(self):
        tar=dict(hp=10000,ac=19,count=1,saves={"cha":0})
        def plan(charges,sight):
            hit=attack(dice(1,8),4,6,count=6,sorrowSight=sight,onceBonus={
                 "key":"gloom","dice":dice(1,10),"eachHit":True,"charges":charges,"blindingDC":100})
            return dict(turns=[[hit]],target=tar,salt=332)
        dark,permitted,spent,none=node([plan(2,0),plan(2,1),plan(0,1),plan(0,0)],16384,512)
        self.assertGreater(permitted[0],dark[0]+3)
        self.assertEqual(spent,none)

    def test_tactical_shift_in_single_target_and_recipient_of_dread(self):
        from dpr.resource_matrix.model import Route
        from dpr.resource_matrix.subclasses.martial_fighter import routes
        s=next(x for x in catalog() if x.short=="Sorrow Knight")
        main=attack(dice(1,8),4,7,weapon="main")
        bonus=dict(main,weapon="off",actionEconomy="bonus")
        simple=Route("校验",[[main,bonus]],reach=5,loadout="双持")
        gained=[r for r in routes(s,10,"close_burst",[simple]) if "惧意后可怖面相" in r.name]
        self.assertEqual(len(gained),1)
        turn=gained[0].turns[0]
        self.assertEqual([e["kind"] for e in turn],["attack","save"])
        self.assertTrue(turn[0]["markSpellTurn"] and turn[1]["spell"])
        self.assertEqual(gained[0].access.spend,1)
        self.assertFalse(any("可怖面相" in r.name for r in routes(s,6,"close_burst",[simple])))

    def test_odd_pool_is_allocated_across_two_fights(self):
        e=attack([],0,100,count=8,onceBonus={"key":"test","flat":10,"eachHit":True,"pairCharges":3})
        v=node([dict(turns=[[e],[e],[e]],target=dict(hp=10000,ac=10,count=1,saves={}),salt=18)],32768,329)[0]
        self.assertAlmostEqual(v[0],5,delta=.04)

    def test_two_targets_must_be_linked_and_damage_is_mirrored_once(self):
        from dpr.resource_matrix.model import save
        tar=dict(hp=10000,ac=10,count=3,saves={"con":0,"dex":0})
        def tether(dc):
            start=save([],dc,"con",targets=2,half=False,saveDisadv=True,dunamancy="tetherStart")
            area=save([],100,"dex",targets=3,flat=10,dunamancy="tetherArea")
            return dict(target=tar,turns=[[start],[area]],salt=11)
        link,unlinked=node([tether(100),tether(1)],256,80)
        self.assertEqual(link[0],25)
        self.assertEqual(unlinked[0],15)

    def test_reality_break_checks_before_rolling_the_table(self):
        from dpr.resource_matrix.model import auto,save
        tar=dict(hp=10000,ac=10,count=1,saves={"wis":0,"dex":0})
        def schedule(dc):
            start=save([],dc,"wis",half=False,dunamancy="realityStart")
            tick=auto([],dunamancy="realityTick",dc=100,stat="wis")
            return dict(target=tar,turns=[[start,tick]],salt=3)
        active,ended=node([schedule(100),schedule(1)],65536,39)
        self.assertAlmostEqual(active[0],.2*39+.3*52+.5*65,delta=.25)
        self.assertEqual(ended[0],0)

    def test_repeated_stream_requests_match_the_cli(self):
        import json,subprocess
        from pathlib import Path
        from dpr.resource_matrix.model import save
        target=dict(hp=85,ac=17,count=1,saves={"dex":3,"cha":1})
        rows=[dict(target=target,turns=[[attack(dice(2,6),5,8,count=3)]],salt=29),
              dict(target=target,turns=[[save(dice(6,6),15,"dex")]],salt=9),
              dict(target=target,turns=[[attack(dice(2,4),0,8,count=4,jimDarts=True)]],salt=4)]
        payload=dict(trials=1024,seed=7422,jobs=rows)
        path=Path(__file__).resolve().parents[1]/"resource_matrix/simulate.mjs"
        q=json.dumps(payload)
        expected=node(rows,1024,7422)
        data=subprocess.run(["node",str(path),"--stream"],input=q+"\n"+q+"\n",encoding="utf-8",
                            capture_output=True,check=True)
        self.assertEqual([json.loads(line)["values"] for line in data.stdout.splitlines()],[expected,expected])

if __name__=="__main__":unittest.main()

