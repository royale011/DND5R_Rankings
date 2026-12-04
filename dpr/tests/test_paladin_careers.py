import math
import unittest

from dpr.resource_matrix.engine import native
from dpr.resource_matrix.martial import paladin_style_sheet, style_commitments, style_family
from dpr.resource_matrix.model import LANES
from dpr.resource_matrix.subclasses.adoption import probabilities
from dpr.resource_matrix.subclasses.catalog import catalog
from dpr.resource_matrix.subclasses.measure import make_portfolios, options
from dpr.resource_matrix.subclasses.paladin_paths import (
    career_label,career_shares,chosen_rune,control_builds,decode_career_label,encode_build,
    fixed_arms,reference_build,sheet_path,split_build,
)


class PaladinCareerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.oaths={s.short:s for s in catalog() if s.cls=="Paladin"}

    def test_shares_are_fixed_before_the_fight_and_preserve_feat_selection(self):
        for oath in [None,*self.oaths.values()]:
            for lv in range(1,21):
                paths=career_shares(lv,oath)
                full=probabilities("Paladin",lv,oath)
                self.assertAlmostEqual(math.fsum(paths.values()),1)
                self.assertAlmostEqual(math.fsum(full.values()),1)
                for key in full:
                    base,path=split_build(key)
                    self.assertEqual(encode_build(base,path),key)
                    self.assertIn(reference_build(key),full)
                    self.assertEqual(decode_career_label(career_label(path,oath,lv)),path)
        genies=self.oaths["Noble Genies"]
        def dual(lv,sp):
            return sum(w for k,w in career_shares(lv,sp).items() if k=="early_dual" or k.startswith("late"))
        self.assertAlmostEqual(dual(5,self.oaths["Vengeance"]),.36)
        self.assertAlmostEqual(dual(8,genies),.22)
        self.assertAlmostEqual(dual(9,genies),.22+.78*.12)
        self.assertAlmostEqual(dual(13,genies),.22+.78*.12+.78*.88*.28)
        self.assertAlmostEqual(dual(13,self.oaths["Crown"]),.13+.87*.08)
        self.assertEqual(career_shares(2,genies),career_shares(2,None))

    def test_conversion_buys_features_only_on_actual_asi_levels(self):
        for level,career,style,feat in ((9,"late12_heavy","GWF","GWM"),(13,"late16_shield","Dueling",None)):
            sheet=paladin_style_sheet(level,career)
            self.assertIn(style,sheet["styles"])
            if feat:self.assertIn(feat,sheet["feats"])
            self.assertNotIn("TWF",sheet["styles"])
            self.assertNotIn("DW",sheet["feats"])
            self.assertEqual({style_family(r) for r in fixed_arms(level,"close_burst",career,False)},{"dual"})
        self.assertIn("DW",paladin_style_sheet(12,"late12_heavy")["feats"])
        self.assertNotIn("DW",paladin_style_sheet(12,"late12_heavy",4)["feats"])
        self.assertIn("TWF",paladin_style_sheet(16,"late12_heavy")["styles"])
        self.assertNotIn("TWF",paladin_style_sheet(16,"late16_heavy")["styles"])
        self.assertNotIn("GWM",paladin_style_sheet(16,"late16_shield")["feats"])
        self.assertTrue(all(r.loadout=="单手盾" for r in fixed_arms(13,"close_burst","shield",False)))

    def test_one_already_paid_spell_feat_has_the_same_current_weapon_sheet(self):
        # The on-feat cohort need not be split again by the earlier ASI at
        # which it took the feat: today's ability, styles and feats coincide.
        paths={"early_dual","heavy","shield","late12_heavy","late12_shield","late16_heavy","late16_shield"}
        for career in paths:
            for level in range(4,21):
                sheets=[paladin_style_sheet(level,career,tax_level=when) for when in (4,8,12,16) if when<=level]
                self.assertEqual(len({(s["ability_mod"],s["styles"],s["feats"]) for s in sheets}),1,(career,level))

    def test_no_unsworn_or_unfunded_chassis_leaks_into_a_witness(self):
        oath=self.oaths["Ebon Blade"]
        s=career_shares(16,oath)
        for rune in ("blood","frost","unholy"):
            self.assertAlmostEqual(sum(v for k,v in s.items() if chosen_rune(k,oath,16)==rune),1/3)
        lvl=13
        control=control_builds(lvl,probabilities("Paladin",lvl))
        self.assertTrue(control and all(k not in probabilities("Paladin",lvl) for k in control))
        self.assertTrue(set(control)<=set(options("Paladin",lvl,None)))
        initial={l:native("Paladin",lvl,l) for l in LANES}
        rows=make_portfolios("Paladin",lvl,self.oaths["Noble Genies"],"evocation@late16_shield",initial)
        for r in rows["close_burst"]:
            if style_family(r) and (sheet:=style_commitments(r)):
                self.assertNotIn("DW",sheet["feats"])
                self.assertNotIn("GWM",sheet["feats"])
                self.assertNotIn("TWF",sheet["styles"])

    def test_displacing_a_fixed_weapon_action_preserves_the_available_bonus_action(self):
        from dpr.resource_matrix.opportunity import weapon_alternatives
        base=fixed_arms(11,"close_burst","early_dual",False)
        original=next(r for r in base if any(e.get("actionEconomy")=="bonus" for e in r.turns[0]))
        tagged=original.variant(turns=[[dict(e,onceBonus={"key":"一次","dice":[[1,8,1]]}) for e in original.turns[0]]])
        alternatives=list(weapon_alternatives([tagged]))
        whole=next(r.turns[0] for r,one in alternatives if not one)
        self.assertEqual(sum(e.get("count",1) for e in whole),3)
        self.assertEqual(sum(e.get("lightAttack")=="nick" for e in whole),1)
        self.assertFalse(any(e.get("actionEconomy")=="bonus" for e in whole))
        self.assertTrue(any(one for _,one in alternatives))
        for r,one in alternatives:
            if one:self.assertNotIn("onceBonus",r.turns[0][0])
