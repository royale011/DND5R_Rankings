"""Conditional target support, timing and attack/save cancellation."""
import unittest

from dpr.resource_matrix.engine import node
from dpr.resource_matrix.model import Access, Route, attack, auto, dice, read, save
from dpr.resource_matrix.subclasses.team_advantage import coverage_outcomes, with_advantage, with_heightened_spell


TARGET=dict(hp=10000,ac=11,saves=dict.fromkeys(("str","dex","con","int","wis","cha"),0))
DAMAGE=attack([],10,0)


def run(turns,count=1,samples=65000):
    return node([dict(target=dict(TARGET,count=count),turns=turns,salt=97)],samples,941234)[0][0]


def plan(*events,reach=60):
    return Route("原路线",[list(events)],Access(1,1,1,0,0),reach,"原动作/来源","武器",occupied=.4)


class TeamAdvantageTests(unittest.TestCase):
    def test_single_target_mark_and_physical_ownership(self):
        base=plan(dict(DAMAGE,weapon="main",markOnly=True),dict(DAMAGE,target=1,pet=True),dict(DAMAGE,pet=True))
        improved=with_advantage(base,"ranged_aoe","shining",2)
        first,other,helper=improved.turns[0]
        self.assertTrue(first["teamAttackAdvantage"] and first["markOnly"])
        self.assertNotIn("teamAttackAdvantage",other)
        self.assertTrue(helper["teamAttackAdvantage"])
        self.assertEqual(improved.access,base.access)
        self.assertEqual(improved.occupied,base.occupied)
        self.assertNotIn("teamAttackAdvantage",base.turns[0][0])

    def test_visibility_duplicate_advantage_and_forgone_advantage(self):
        base=plan(dict(DAMAGE,edge=True),dict(DAMAGE,noAdv=True),dict(DAMAGE,attackerCanSee=False))
        self.assertIsNone(with_advantage(base,"ranged_burst","Faerie Fire",1))
        lit=with_advantage(base,"ranged_burst","Shining Smite",1)
        self.assertEqual(lit.turns[0][:2],base.turns[0][:2])
        self.assertTrue(lit.turns[0][2]["teamAttackAdvantage"])

    def test_with_and_without_support_roll_counts(self):
        for opts,expected in (({},7.5),({"elf":True},8.75),({"disadv":True,"elf":True},5.0),
                              ({"longThrowDisadv":True,"elf":True},5.0)):
            base=plan(dict(DAMAGE,**opts))
            changed=with_advantage(base,"ranged_burst","shining",1)
            self.assertAlmostEqual(run(changed.turns),expected,delta=.09)
        self.assertAlmostEqual(run([[dict(DAMAGE,longThrowDisadv=True)]]),2.5,delta=.09)
        native=plan(dict(DAMAGE,edge=True,disadv=True))
        self.assertAlmostEqual(run(with_advantage(native,"ranged_burst","shining",1).turns),5,delta=.09)

    def test_restrained_is_target_limited_dex_save_not_attack(self):
        dex=plan(save([],11,"dex",flat=10,half=False,targets=3))
        for mechanism in ("shining","faerie"):
            self.assertIsNone(with_advantage(dex,"ranged_aoe",mechanism,3))
        for mechanism in ("web","entangle"):
            altered=with_advantage(dex,"ranged_aoe",mechanism,3,affected_targets=(1,))
            self.assertAlmostEqual(run(altered.turns,3,64),17.5)
        self.assertIsNone(with_advantage(plan(save([],11,"con",flat=10,targets=3)),"ranged_aoe","web",3))
        self.assertIsNone(with_advantage(dex,"ranged_aoe","web",3,affected_targets=()))

    def test_mask_weights_and_round_window(self):
        outcomes=dict(coverage_outcomes("faerie",(0,1),(.5,.25)))
        self.assertEqual(outcomes,{():.375,(0,):.375,(1,):.125,(0,1):.125})
        self.assertAlmostEqual(sum(outcomes.values()),1)
        with self.assertRaises(ValueError):list(coverage_outcomes("shining",(0,1),.8))
        p=plan(DAMAGE);p.turns*=3
        r=with_advantage(p,"ranged_sustained","web",1,active_rounds=(1,2))
        self.assertNotIn("teamAttackAdvantage",r.turns[0][0])
        self.assertTrue(r.turns[1][0]["teamAttackAdvantage"])

    def test_shining_smite_pays_after_hit_once_and_doubles_only_its_dice(self):
        first=dict(DAMAGE,shiningDice=[[2,1]],weapon="main")
        self.assertAlmostEqual(run([[first]]),6.1,delta=.09)  # 0.5 hit, 0.05 critical
        self.assertAlmostEqual(run([[first,first]]),12.9,delta=.13)
        self.assertAlmostEqual(run([[first,dict(DAMAGE,target=1)]],2),11.1,delta=.11)
        self.assertAlmostEqual(run([[first],[DAMAGE]]),6.175,delta=.09)
        # No locked mark on a miss; a pet cannot activate its owner's smite.
        self.assertAlmostEqual(run([[dict(first,pet=True),DAMAGE]]),10.0,delta=.11)

    def test_shining_conditions_precede_bonus_action_stamp(self):
        first=dict(DAMAGE,shiningDice=[[2,1]],weapon="main")
        stamp=dict(auto([]),ifShining=True,onAttempt="already")
        extra=dict(auto([],flat=20),ifChanceFlag="already")
        self.assertAlmostEqual(run([[stamp,first,extra]]),6.1,delta=.09)
        self.assertAlmostEqual(run([[first],[stamp,extra]]),8.05,delta=.11)

    def test_guiding_bolt_one_attack_even_on_a_miss(self):
        r=with_advantage(plan(dict(DAMAGE,count=3)),"ranged_burst","guiding",1)
        self.assertAlmostEqual(run(r.turns),17.5,delta=.14)
        first_adv=plan(dict(DAMAGE,edge=True),DAMAGE)
        self.assertIsNone(with_advantage(first_adv,"ranged_burst","guiding",1))
        conditional=plan(dict(DAMAGE,ifAnyHit=True),dict(DAMAGE,pet=True),DAMAGE)
        self.assertAlmostEqual(run(with_advantage(conditional,"ranged_burst","guiding",1).turns),12.5,delta=.12)
        # A wolf rewards all allies attacking its adjacent enemy, even from 60 feet.
        for source in ("wolf","blinding"):
            self.assertAlmostEqual(run(with_advantage(plan(DAMAGE,DAMAGE),"ranged_burst",source,1).turns),15,delta=.13)

    def test_stone_giants_named_fireball_witness(self):
        m=next(m for m in read("bestiary/bestiary-xmm.json")["monster"] if m["name"]=="Stone Giant")
        self.assertFalse(m.get("conditionImmune"))
        self.assertFalse(any("Legendary Resistance" in t["name"] for t in m.get("trait",[])))
        group=dict(hp=m["hp"]["average"],count=3,ac=m["ac"][0],saves={"dex":int(m["save"]["dex"]),"con":int(m["save"]["con"])})
        self.assertEqual((group["hp"],group["ac"],group["saves"]["dex"]),(126,17,5))
        fire=plan(save(dice(8,6),16,"dex",targets=3,castSpell="Fireball"))
        def hit(r):
            return node([dict(target=group,turns=r.turns,salt=53)],64,331)[0][1]
        self.assertAlmostEqual(hit(fire),62.625)
        for key in ("paralyzed","stunned","unconscious"):
            one=with_advantage(fire,"ranged_aoe",key,3,affected_targets=(1,))
            self.assertAlmostEqual(hit(one),69.75)
            all_targets=with_advantage(fire,"ranged_aoe",key,3)
            self.assertAlmostEqual(hit(all_targets),84)
        net=with_advantage(fire,"ranged_aoe","web",3,affected_targets=(1,))
        self.assertAlmostEqual(hit(net),66.1875)
        self.assertAlmostEqual(hit(with_heightened_spell(fire,"Fireball",1,[(0,0)],3)),66.1875)
        self.assertIsNone(with_heightened_spell(net,"Fireball",1,[(0,0)],3))
        other=plan(save(dice(3,8),16,"con",targets=3,castSpell="Shatter"))
        self.assertIsNone(with_advantage(other,"ranged_aoe","paralyzed",3))
        cursed=with_advantage(other,"ranged_aoe","grave",3,affected_targets=(1,))
        self.assertAlmostEqual(hit(other),26.85)
        self.assertAlmostEqual(hit(cursed),28.4425)
        self.assertIsNone(with_heightened_spell(cursed,"Shatter",1,[(0,0)],3))
        self.assertIsNone(with_advantage(plan(DAMAGE),"ranged_burst","grave",1))
        solo=plan(save(dice(3,8),16,"con",castSpell="Shatter"))
        temp=dict(group,count=1)
        vals=node([dict(target=temp,turns=r.turns,salt=22) for r in (solo,with_advantage(solo,"ranged_burst","grave",1))],64,332)
        self.assertAlmostEqual(vals[0][0],8.95)
        self.assertAlmostEqual(vals[1][0],10.5425)
        with self.assertRaises(ValueError):with_heightened_spell(other,"Fireball",0,[(0,0)],3)

    def test_critical_requires_actual_five_foot_hit(self):
        a=plan(attack(dice(1,8),3,0),reach=10)
        # AC 11, +0; p(hit)=1/2, p(crit)=1/20. Zero damage on a miss.
        for mech,close,expected in (("stunned",True,.75*7.5+.0975*4.5),
                                    ("paralyzed",True,.75*12),
                                    ("paralyzed",False,.75*7.5+.0975*4.5),
                                    ("unconscious",True,.75*12),("unconscious",False,.5*7.5+.05*4.5)):
            changed=with_advantage(a,"close_burst",mech,1,within_five=close)
            self.assertAlmostEqual(run(changed.turns),expected,delta=.1)
        other=plan(attack(dice(1,8),3,0,pet=True,withinFive=True),reach=60)
        self.assertAlmostEqual(run(with_advantage(other,"ranged_burst","paralyzed",1).turns),9,delta=.10)

    def test_orb_evaluates_each_bounce_on_its_victim(self):
        orb=dict(attack([[8,8]],0,0),orbDice=8,maxLeaps=1,targets=2)
        base=plan(orb)
        mid=with_advantage(base,"ranged_aoe","faerie",2,affected_targets=(1,))
        both=with_advantage(base,"ranged_aoe","faerie",2)
        raw=run(base.turns,2);one=run(mid.turns,2);all_v=run(both.turns,2)
        self.assertGreater(one,raw+1)
        self.assertGreater(all_v,one+4)


if __name__=="__main__":
    unittest.main()
