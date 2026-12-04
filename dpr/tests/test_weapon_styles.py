"""Formal loadouts: weapon dice, distinct actions and subclass trigger ownership."""
import unittest
from unittest.mock import patch

from dpr.resource_matrix.engine import node,solve_class_level
from dpr.resource_matrix.holdouts import knight
from dpr.resource_matrix.martial import paladin_fixed_weapons,paladin_style_sheet,style_commitments,style_family,weapon_routes
from dpr.resource_matrix.model import Access,Route,attack,auto,budget
from dpr.resource_matrix.subclasses.catalog import catalog
from dpr.resource_matrix.subclasses.martial_barbarian import routes as barbarian
from dpr.resource_matrix.subclasses.martial_common import without_ba


def find(rows, label):
    return next(r for r in rows if r.name==label)


def spell(r):
    return [e for e in r.turns[0] if e.get("cantrip")]


class WeaponStyleTests(unittest.TestCase):
    def test_greatsword_reach_weapon_dice_and_paid_style(self):
        rows=weapon_routes("Barbarian",5,"close_burst")
        bare=find(rows,"巨剑·普通骰")
        self.assertEqual((bare.reach,bare.turns[0][0]["dice"],bare.turns[0][0]["gwmBonus"]),(5,[[2,6,1]],3))
        self.assertFalse(any("巨武器战斗" in r.name for r in rows))
        g=find(weapon_routes("Ranger",5,"close_burst"),"巨剑·巨武器战斗·猎人印记")
        self.assertEqual(g.turns[0][0]["dice"],[[2,6,3],[1,6,1]])
        self.assertTrue(g.conc)
        self.assertFalse(any(e.get("actionEconomy")=="bonus" for e in g.turns[0]))
        pal=next(r for r in paladin_fixed_weapons(11,"close_burst","heavy") if r.name.endswith("巨剑·巨武器战斗"))
        self.assertEqual(pal.turns[0][0]["dice"],[[2,6,3],[1,8,1]])
        for r in (bare,g,pal):self.assertEqual(style_family(r),"greatsword")

    def test_surge_does_not_buy_another_nick_or_bonus_action(self):
        for lv,n in ((3,1),(5,2),(11,3),(20,4)):
            rr=weapon_routes("Fighter",lv,"close_burst")
            candidates=[r for r in rr if style_family(r)=="dual" and "如潮" in r.name]
            self.assertTrue(candidates)
            for r in candidates:
                tr=r.turns[0]
                self.assertEqual(sum(e.get("lightAttack")=="nick" for e in tr),1)
                self.assertEqual(sum(e.get("weapon")=="main" and e.get("actionEconomy")!="bonus" for e in tr),2*n)
                self.assertLessEqual(sum(e.get("actionEconomy")=="bonus" for e in tr),1)
                if lv>=13:self.assertTrue(all(e["studied"] for e in tr))
        s=find(weapon_routes("Fighter",6,"close_burst"),"巨剑·巨武器战斗·动作如潮")
        self.assertEqual(s.turns[0][0]["bonus"],8)  # STR20 at Fighter's extra level-6 ASI

    def test_barbarian_can_dual_wield_without_a_fighting_style(self):
        rr=weapon_routes("Barbarian",4,"close_sustained")
        targets=[r for r in rr if r.name.startswith("4级双持客／8级ASI")]
        self.assertTrue(targets)
        r=targets[0]
        self.assertEqual([len(t) for t in r.turns],[2,3,3])
        self.assertEqual(r.turns[0][0]["bonus"],6)  # starting 17 STR -> 18
        self.assertEqual(r.turns[0][1]["flat"],2)    # Rage, no STR bonus on Nick
        paid=next(r for r in rr if "4级战斗入门" in r.name)
        self.assertEqual(paid.turns[0][0]["bonus"],5)  # no ASI from Fighting Initiate
        self.assertEqual(paid.turns[0][1]["flat"],5)   # STR3 + Rage2
        self.assertFalse(any(e.get("actionEconomy")=="bonus" for e in paid.turns[0]))

    def test_bonus_can_return_to_enchanted_main_weapon_without_spending_nick(self):
        rr=weapon_routes("Ranger",12,"close_sustained")
        r=next(r for r in rr if "附赠回主手" in r.name and "猎人印记" in r.name)
        self.assertEqual(len(r.turns[0]),3)
        ba=r.turns[1][-1]
        self.assertEqual((ba["lightAttack"],ba["weapon"],ba["actionEconomy"]),("dual","main","bonus"))
        rem=without_ba(r.turns[1],1,r,12,"Ranger")
        self.assertTrue(any(e.get("lightAttack")=="nick" for e in rem))
        self.assertFalse(any(e.get("actionEconomy")=="bonus" for e in rem))

    def test_beast_claws_and_nick_are_distinct_once_per_turn_features(self):
        spec=next(s for s in catalog() if s.short=="Beast")
        for lv in (4,5,10,20):
            rr=barbarian(spec,lv,"close_sustained",weapon_routes("Barbarian",lv,"close_sustained"))
            mix=[r for r in rr if "兽爪与迅击" in r.name]
            self.assertEqual(bool(mix),lv>=5)
            for r in mix:
                self.assertEqual(sum(e.get("weapon")=="claw" for e in r.turns[0]),2)
                self.assertEqual(sum(e.get("lightAttack")=="nick" for e in r.turns[0]),1)
                self.assertEqual(len(r.turns[0]),4)
                self.assertFalse(any(e.get("actionEconomy")=="bonus" for e in r.turns[0]))
                if "狂怒之染" in r.name:
                    self.assertTrue(all(e.get("onceBonus") for e in r.turns[0] if e["weapon"]=="claw"))
                    self.assertFalse(any(e.get("onceBonus") for e in r.turns[0] if e["weapon"]!="claw"))

    def test_spirit_roll_is_real_weapon_and_once(self):
        tgt=dict(hp=100,ac=20,count=1,saves={})
        base=attack([],0,0)
        main=dict(base,spiritTrack="main")
        off=dict(base,spiritTrack="off")
        a=dict(auto([],flat=10),spiritGate="main")
        b=dict(auto([],flat=1),spiritGate="off")
        scenes=([main,off,a,b,a], [off,a,b,b], [dict(base,actionEconomy="bonus"),a,b])
        vals=node([dict(target=tgt,turns=[turn],salt=17) for turn in scenes],36000,1711)
        self.assertAlmostEqual(vals[0][0],.15*10+.85*.15,delta=.06)
        self.assertAlmostEqual(vals[1][0],.15,delta=.012)
        self.assertEqual(vals[2][0],0)
        spec=next(s for s in catalog() if s.short=="Spiritual Guardian")
        close=barbarian(spec,14,"close_burst",weapon_routes("Barbarian",14,"close_burst"))
        rr=next(r for r in close if r.name.startswith("精魂打击") and "无风格" in r.name and style_family(r)=="dual")
        extra=next(e for e in rr.turns[0] if e.get("spiritGate")=="off")
        self.assertEqual(extra["flat"],extra["bonus"]-5+3)
        self.assertFalse(any(e.get("spiritTrack") for e in rr.turns[0] if e.get("actionEconomy")=="bonus"))
        far=barbarian(spec,14,"ranged_burst",weapon_routes("Barbarian",14,"ranged_burst"))
        self.assertFalse(any(e.get("spiritGate") for r in far for tr in r.turns for e in tr))

    def test_knight_swaps_one_normal_hit_per_action_and_shroud_costs_bonus(self):
        rr=knight(13,"close_burst")
        self.assertTrue(any(rank>=3 for rank in budget("EldritchKnight",13,True)))
        s=next(r for r in rr if "轰雷剑" in r.name and "双持客" in r.name and "如潮" in r.name and "魂灵环绕（冷启）" in r.name)
        self.assertEqual(len(spell(s)),2)
        self.assertEqual(sum(e.get("lightAttack")=="nick" for e in s.turns[0]),1)
        self.assertEqual(sum(e.get("actionEconomy")=="bonus" for e in s.turns[0]),0)
        self.assertTrue(all(e["dice"][-1]==[1,8,1] for e in s.turns[0]))
        self.assertTrue(any("魂灵环绕（预警）" in r.name and r.access.special for r in rr))
        self.assertFalse(any("魂灵环绕" in r.name for r in knight(12,"close_burst")))

    def test_far_throws_preserve_weapon_and_cancel_advantage(self):
        rr=weapon_routes("Ranger",20,"ranged_burst")
        n=next(r for r in rr if "精灵敏捷双持" in r.name and "猎人印记" in r.name and "［近投］" in r.name)
        f=find(rr,n.name.replace("［近投］","［长投］"))
        self.assertEqual(f.reach,60);self.assertTrue(all(e["longThrowDisadv"] for e in f.turns[0]))
        self.assertTrue(all(e["dice"][0][1]==4 and not e.get("mastery") for e in n.turns[0]))
        axes=next(r for r in rr if r.name=="猎人印记·投斧［近投］")
        self.assertFalse(any(e.get("elf") for e in axes.turns[0]))

    def test_paladin_progressions_spend_actual_feats(self):
        for base in ("heavy","shield"):
            pre=paladin_fixed_weapons(11,"close_burst","late12_"+base)
            d=next(r for r in pre if style_family(r)=="dual")
            self.assertFalse(any(e.get("actionEconomy")=="bonus" for e in d.turns[0]))
            self.assertEqual(d.turns[0][-1]["lightAttack"],"nick")
            self.assertFalse(d.turns[0][-1]["usesAbilityDamage"])
            late=paladin_style_sheet(16,"late12_"+base)
            later=paladin_style_sheet(16,"late16_"+base)
            self.assertTrue({"DW"}<=late["feats"])
            self.assertIn("TWF",late["styles"])
            self.assertNotIn("TWF",later["styles"])
            self.assertEqual("GWM" in later["feats"],base=="heavy")
            self.assertEqual("PAM" in later["feats"],base=="heavy")
            self.assertEqual("Dueling" in later["styles"],base=="shield")
            taxed=paladin_style_sheet(16,"late12_"+base,tax_level=8)
            self.assertNotIn("TWF",taxed["styles"])
            self.assertIn((16,"DW"),taxed["paid"])
            self.assertFalse(any(r.conc or r.access.spend for r in pre))
        shield=next(r for r in paladin_fixed_weapons(11,"close_burst","shield") if r.loadout=="单手盾")
        self.assertEqual(shield.turns[0][0]["dice"],[[1,8,1],[1,8,1]])
        self.assertEqual(shield.turns[0][0]["flat"],7)
        self.assertEqual(style_commitments(shield)["progressions"],{"shield"})

    def test_different_rapier_and_same_scimitar_or_shortsword(self):
        rows=paladin_fixed_weapons(11,"close_sustained","early_dual")
        ba={r.turns[0][-1]["weaponObject"]:r.turns[0][-1] for r in rows if style_family(r)=="dual"}
        self.assertEqual(set(ba),{"rapier","main","nick"})
        self.assertEqual([ba[k]["weaponType"] for k in ("rapier","main","nick")],["rapier","shortsword","scimitar"])
        self.assertEqual([ba[k]["dice"][0][1] for k in ("rapier","main","nick")],[8,6,6])
        self.assertFalse(ba["rapier"].get("mastery"))
        self.assertEqual(ba["main"]["mastery"],"vex")
        self.assertTrue(all(e["attackAbility"]=="str" and e["weaponAbilityMod"]==5 for r in rows for tr in r.turns for e in tr))
        thrown=next(r for r in paladin_fixed_weapons(11,"ranged_sustained","early_dual")
                    if r.loadout=="双持" and "［近投］" in r.name)
        objs=[e["weaponObject"] for tr in thrown.turns for e in tr]
        self.assertEqual(len(objs),len(set(objs)))

    def test_paired_far_alias_survives_screening(self):
        # Two near rotations have numerically identical far dice. The valuable
        # second near candidate must still see its own actual far fallback.
        key="ranged_burst"
        def r(name,flat,reach):return Route(name,[[auto([],flat=flat)]],Access(),reach=reach,loadout="双持")
        routes=[r("A［近投］",2,20),r("A［长投］",1,60),
                r("B［近投］",20,20),r("B［长投］",1,60),r("随身短弓",5,80)]
        with patch("dpr.resource_matrix.engine.extend",lambda c,l,k,b,t:b):
            _,_,tab=solve_class_level("Fighter",5,16,64,13,portfolios={key:routes},lanes=(key,))
        normal=tab[key]["N"]
        self.assertEqual(normal["route"],"B［近投］")
        self.assertEqual(normal["fallback"],"B［长投］")
        self.assertAlmostEqual(normal["damage"],.65*20+.35*1)


if __name__=="__main__":
    unittest.main()
