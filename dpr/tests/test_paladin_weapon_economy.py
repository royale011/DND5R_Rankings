import unittest
from functools import lru_cache

from dpr.resource_matrix.engine import node
from dpr.resource_matrix.martial import weapon_routes
from dpr.resource_matrix.model import dice, targets
from dpr.resource_matrix.resources import assistance
from dpr.resource_matrix.subclasses.catalog import catalog
from dpr.resource_matrix.subclasses.hybrid_paladin import paladin
from dpr.resource_matrix.subclasses.paladin_weapons import core_weapon_buffs, weapon_object


@lru_cache(None)
def choices(level,lane,short=""):
    core=weapon_routes("Paladin",level,lane)
    if not short:return core
    spec=next(s for s in catalog() if s.cls=="Paladin" and s.short==short)
    return paladin(spec,level,lane,core)


def pick(level,lane,name,short="",spend=1):
    return next(r for r in choices(level,lane,short) if r.name==name and r.access.spend==spend)


def hits(turn,face=0):
    return [e for e in turn if e["kind"]=="attack" and (not e.get("tableFace") or e["tableFace"]==face)]


class PaladinWeaponEconomyTests(unittest.TestCase):
    def test_shroud_is_a_bonus_action_ten_feet_and_every_hit(self):
        for style,count in (("原武器·双持",3),("巨剑·巨武器战斗",2),("双手长柄·巨武器战斗",2)):
            r=pick(20,"close_sustained","魂灵环绕（冷启）／"+style)
            first=hits(r.turns[0]);self.assertEqual(len(first),count)
            self.assertTrue(all(e.get("actionEconomy")!="bonus" for e in first))
            self.assertTrue(all(e["dice"][-1]==[2,8,1] for tr in r.turns for e in hits(tr)))
            self.assertTrue(all([1,8,1] in e["dice"] for tr in r.turns for e in hits(tr)))
            if style=="原武器·双持":
                self.assertEqual(sum(e.get("lightAttack")=="nick" for e in first),1)
                self.assertEqual(sum(e.get("actionEconomy")=="bonus" for e in hits(r.turns[1])),1)
            else:
                self.assertTrue(all(e["dice"][0][2]==3 for e in first))
        level11=pick(11,"close_burst","魂灵环绕（冷启）／原武器·双持")
        self.assertTrue(all(e["dice"][-2:]==[[1,8,1],[1,8,1]] for e in hits(level11.turns[0])))
        self.assertFalse(any("魂灵环绕" in r.name for r in choices(20,"ranged_burst")))

    def test_holy_weapon_stays_on_the_identified_physical_weapon(self):
        r=pick(20,"close_sustained","神圣武器（主武器）（冷启）／原武器·双持")
        for tr in r.turns:
            for e in hits(tr):self.assertEqual(e.get("ownHolyWeapon",False),e["weapon"]=="main")
        allies=assistance("Paladin",20,"close_sustained",r)
        dual=next(q for q in allies if q.name.endswith("／队友神圣武器（迅击武器）"))
        for initial,final in zip(r.turns,dual.turns):
            for e,q in zip(initial,final):
                self.assertEqual(q["dice"],e["dice"]+(dice(2,8) if weapon_object(e)=="nick" else []))
        large=pick(20,"close_burst","神圣武器（主武器）（冷启）／巨剑·巨武器战斗")
        self.assertFalse(any("队友神圣武器" in e.name for e in assistance("Paladin",20,"close_burst",large)))
        r=next(r for r in choices(20,"ranged_sustained") if r.name.startswith("神圣武器（")
               and r.name.endswith("（冷启）／原武器·投斧［近投］") and r.access.spend==1)
        self.assertLessEqual(sum(e.get("ownHolyWeapon",False) for t in r.turns for e in hits(t)),1)

    def test_nick_scimitar_and_bonus_rapier_are_different_objects_in_the_same_hand(self):
        suffix="（预施）／双武器战斗＋双持客·近战"
        nick=pick(20,"close_burst","神圣武器（迅击武器）"+suffix)
        swaps=pick(20,"close_burst","神圣武器（另换刺剑）"+suffix)
        for r,obj in ((nick,"nick"),(swaps,"rapier")):
            events=hits(r.turns[0])
            self.assertEqual({weapon_object(e) for e in events if e.get("ownHolyWeapon")},{obj})
            self.assertEqual(sum(bool(e.get("ownHolyWeapon")) for e in events),1)
        partner=next(q for q in assistance("Paladin",20,"close_burst",nick) if q.name.endswith("／队友神圣武器（另换刺剑）"))
        for previous,benefited in zip(nick.turns[0],partner.turns[0]):
            self.assertEqual(benefited["dice"],previous["dice"]+(dice(2,8) if weapon_object(previous)=="rapier" else []))

    def test_two_fights_spend_only_one_existing_fifth_level_slot(self):
        r=pick(17,"close_sustained","神圣武器（主武器）（冷启）／原武器·双持")
        self.assertTrue(any(e.get("ownHolyWeapon") for e in hits(r.turns[0],1)))
        self.assertFalse(any(e.get("ownHolyWeapon") for e in hits(r.turns[0],2)))
        self.assertEqual([len(hits(r.turns[0],f)) for f in (1,2)],[3,4])
        speed=next(x for x in assistance("Paladin",17,"close_sustained",r) if x.name.endswith("／队友加速"))
        for f in (1,2):
            self.assertEqual(len(hits(speed.turns[0],f)),len(hits(r.turns[0],f))+1)
            self.assertEqual(hits(speed.turns[0],f)[-1].get("ownHolyWeapon",False),f==1)

    def test_bonus_hand_identity_and_shield_do_not_create_an_extra_enchantment(self):
        suffix="（预施）／双武器战斗＋双持客·近战"
        for ending,obj,total in (("·附赠仍用弯刀","nick",2),("·附赠回主手","main",3)):
            title="迅击武器" if obj=="nick" else "主武器"
            q=pick(20,"close_burst","神圣武器（"+title+"）"+suffix+ending)
            hits_now=hits(q.turns[0])
            self.assertEqual(sum(e.get("ownHolyWeapon",False) for e in hits_now),total)
            self.assertTrue(all(bool(e.get("ownHolyWeapon"))==(weapon_object(e)==obj) for e in hits_now))
        q=pick(20,"close_burst","神圣武器（主武器）（冷启）／单手长剑与盾")
        self.assertEqual(q.loadout,"单手盾")
        self.assertEqual({weapon_object(e) for e in hits(q.turns[0])},{"main"})
        self.assertFalse(any("队友神圣武器" in r.name for r in assistance("Paladin",20,"close_burst",q)))

    def test_rune_strike_replaces_the_chassis_free_smite_for_two_fights(self):
        q=next(r for r in weapon_routes("Paladin",2,"close_sustained") if r.name=="单手长剑与盾")
        slotted=[]
        for allowed in (True,False):
            r=next(x for x in core_weapon_buffs(2,"close_sustained",[q],free_divine_smite=allowed)
                   if x.name.startswith("至圣斩（冷启）"))
            slotted.append([sum(any(e.get("paladinSmiteRank") for e in hits(tr,f)) for tr in r.turns) for f in (1,2)])
        self.assertEqual(slotted,[[2,1],[1,1]])

    def test_vow_mark_reaction_and_native_cme_are_separate(self):
        v=pick(20,"close_sustained","仇敌誓言／猎人印记（冷启）／巨剑·巨武器战斗","Vengeance")
        for t in v.turns:
            for e in hits(t):
                self.assertTrue(e.get("edge"));self.assertIn([1,6,1],e["dice"])
                if e.get("actionEconomy")=="reaction":
                    self.assertEqual(e["dice"][0],[2,6,3])
                    self.assertEqual(e["flat"],5)
        self.assertFalse(any("猎人印记" in r.name and "神圣武器" in r.name for r in choices(20,"close_burst","Vengeance")))
        cold=pick(20,"close_burst","咒唤微元素群（冷启）／原武器·双持","Noble Genies")
        hot=pick(20,"close_burst","咒唤微元素群（预施）／原武器·双持","Noble Genies")
        self.assertEqual(hits(cold.turns[0]),[])
        self.assertEqual(len(hits(hot.turns[0])),4)
        self.assertTrue(all([3,8,1] in e["dice"] for e in hits(hot.turns[0])))
        self.assertFalse(any("咒唤微元素群" in r.name and "魂灵环绕" in r.name for r in choices(20,"close_burst","Noble Genies")))

    def test_elemental_smite_really_needs_a_divine_smite_and_a_channel(self):
        name="至圣斩（冷启）／原武器·双持"
        e=pick(20,"close_burst","土巨灵之碾压／"+name,"Noble Genies")
        f=pick(20,"close_burst","火巨灵之狂怒／"+name,"Noble Genies")
        for hit in hits(e.turns[0]):
            self.assertTrue(hit["paladinRestrains"] and hit["topple"] and hit["proneAdv"])
            self.assertFalse(hit.get("edge"))
            self.assertNotEqual(hit.get("actionEconomy"),"bonus")
        for hit in hits(f.turns[0]):
            rider=hit["onceBonus"][-1]
            self.assertEqual((rider["dice"],rider["crit"]),([[2,4,1]],False))
        groups=choices(5,"ranged_aoe","Noble Genies")
        self.assertTrue(any("火巨灵" in r.name for r in groups))
        self.assertFalse(any("［长投］［" in r.name or "［近投］［" in r.name for r in groups))
        for r in groups:
            if "火巨灵" not in r.name:continue
            for t in r.turns:
                for hit in t:
                    self.assertEqual(hit["link"]["kind"],"splash")  # only one secondary victim

    def test_cold_spirit_shroud_is_better_than_cold_cme_in_the_first_round(self):
        buff=pick(20,"close_burst","魂灵环绕（冷启）／原武器·双持")
        cme=pick(20,"close_burst","咒唤微元素群（冷启）／原武器·双持","Noble Genies")
        jobs=[dict(target=targets()[20,"close_burst"],turns=r.turns,boon=True,salt=20*23+1) for r in (buff,cme)]
        a,b=node(jobs,8192,7313621)
        self.assertGreater(a[1],55);self.assertEqual(b[1],0)
