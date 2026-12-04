"""Conditional breaks never promote a tier without its named, weighted dossier."""
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from dpr.resource_matrix.model import targets
from dpr.resource_matrix.scoring import VIEWS
from dpr.resource_matrix.subclasses.deployment_ex import (
    COLUMNS,certificate,expected_hp_ceiling,goristro_two_fights,interruption_bound,inherited_conditions,published_certificates,
    long_deployment_bound,meteor_clear,monster,screen_rows,stage_rows,turret_weapon_vs_carapace,verified_ex,verified_keys)


class DeploymentEXTests(unittest.TestCase):
    def test_double_swarm_uses_both_real_slots_and_per_enemy_saves(self):
        p,raw,cap=meteor_clear("Archmage",3)
        off,_,owner=meteor_clear("Archmage",3,1)
        self.assertAlmostEqual(p,.6591050992236)
        self.assertAlmostEqual(off,.000783698802747)
        self.assertAlmostEqual(owner,343.8446488859)
        self.assertAlmostEqual(cap-owner,154.1004402509)
        self.assertGreater(raw,cap)
        self.assertLess(cap,3*monster("Archmage")["hp"]["average"])
        self.assertNotAlmostEqual(p,meteor_clear("Archmage",1)[0]**3)
        self.assertLess(meteor_clear("Erinyes",3)[0],.000001)

    def test_vulnerability_magic_and_legendary_resistances(self):
        self.assertGreater(meteor_clear("Mummy Lord",3)[0],.96)
        self.assertLess(meteor_clear("Death Tyrant",3)[0],1e-10)
        self.assertLess(meteor_clear("Githyanki Dracomancer",3)[0],.02)
        with self.assertRaises(ValueError):meteor_clear("Iron Golem",3)

    def test_two_complete_encounters_must_both_succeed(self):
        one,two,_,_=goristro_two_fights("Ancient Green Dragon",True,"bludgeoning")
        self.assertAlmostEqual(one,.73466004704893)
        self.assertAlmostEqual(two,one**2)
        self.assertGreater(two-interruption_bound(),.53)
        self.assertLess(goristro_two_fights("Ancient Green Dragon",True)[1],.00002)
        self.assertLess(goristro_two_fights("Ancient Green Dragon",True,"bludgeoning",dodge=True)[1],.04)

    def test_fixed_cme_turret_against_a_real_superbudget_target(self):
        p,raw,eff,_=turret_weapon_vs_carapace(19,"Colossus")
        self.assertAlmostEqual(p,.8409852147591)
        self.assertAlmostEqual(raw,635.79)
        self.assertLess(eff,553)
        self.assertLess(turret_weapon_vs_carapace(19,"Colossus",foresight=False)[0],.13)
        p,_,_,maximum=turret_weapon_vs_carapace(20,"Tarrasque")
        self.assertEqual((p,maximum),(0.,308))
        bounds=[r for r in stage_rows() if r["身份"]=="ValorTurret"]
        self.assertEqual(len(bounds),1)
        self.assertLess(bounds[0]["阶段上界"],.001)

    def test_both_legacy_and_separate_spellcaster_labels_resolve(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"ex.csv"
            one={"身份":"Wizard / Sorcerer","等级":20,"Tier":4,"分项":"远程范围","任务":"清除整组",
                 "目标":"三个实名目标","单场或单回合成功率":.75,"判定":"条件EX"}
            key="Fighter/Eldritch Knight/XPHB"
            with p.open("w",encoding="utf8",newline="") as f:
                w=csv.DictWriter(f,fieldnames=COLUMNS);w.writeheader();w.writerows([one,{**one,"身份":key}])
            lv,t,actual=published_certificates(p)
            self.assertEqual(set(lv),{(i,20,"远程范围") for i in ("Wizard","Sorcerer",key)})
            self.assertEqual(set(t),{(i,4,"远程范围") for i in ("Wizard","Sorcerer",key)})
            self.assertFalse(actual)
            self.assertEqual(list(inherited_conditions([one])),[])

    def test_specific_checked_chassis_can_inherit_a_conditional_witness(self):
        base={"记录":"具名路线","判定":"条件EX","身份":"Wizard","等级":17,"Tier":4,"分项":"远程范围",
              "任务":"双九环流星爆同回合清场","目标":"3 × Archmage（XMM）"}
        ext=list(inherited_conditions([base]))
        self.assertEqual(len(ext),13)
        self.assertNotIn("Wizard/Bladesinging/TCE", {r["身份"] for r in ext})
        self.assertTrue(all(r["身份"].startswith("Wizard/") and "继承本职条件EX" in r["任务"] for r in ext))
        self.assertTrue(any("奥术偏转" in r["依据"] for r in ext if r["身份"]=="Wizard/War Magic/XGE"))
        bard=list(inherited_conditions([{**base,"身份":"Bard"}]))
        self.assertEqual(len(bard),10)
        self.assertNotIn("ValorTurret",{r["身份"] for r in bard})
        self.assertFalse(list(inherited_conditions([{**base,"判定":"阶段待实证"}])))

    def test_missing_state_mass_cannot_be_mistaken_for_a_certificate(self):
        levels=(17,18,19,20)
        self.assertEqual(certificate(levels,{17:[(1.,1.,1.)]}),(.25,1.))
        with self.assertRaises(ValueError):certificate(levels,{17:[(.9,.6,.9),(.2,.2,.75)]})
        self.assertEqual(verified_ex,frozenset())
        key=("Wizard",4,"ranged_aoe")
        complete={lv:[(.6,.9,1.)] for lv in levels}
        self.assertEqual(verified_keys([(*key,"同一场任务",complete)]),{key})
        self.assertFalse(verified_keys([(*key,"只验一个等级",{17:[(1.,1.,1.)]})]))
        self.assertAlmostEqual(expected_hp_ceiling(300,165,[(100,40),(100,65),(100,60)]),.4)
        rows=stage_rows()
        self.assertTrue(all(r["阶段上界"]<.5 for r in rows))
        self.assertAlmostEqual(next(r["阶段上界"] for r in rows if r["记录"]=="独立制作的宽放界"),.3696)

    def test_separate_numeric_screen_includes_equal_boundary(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"profiles.csv"
            fields=["身份","等级","分项","配置",*(v+k for v in VIEWS for k in ("原始DPR","路线"))]
            with path.open("w",encoding="utf-8-sig",newline="") as f:
                w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
                for lv in (1,2,3,4):
                    orig=targets()[lv,"ranged_aoe"]
                    rec=dict(身份="Wizard",等级=lv,分项="远程范围",配置="普通")
                    for v in VIEWS:
                        rec[v+"原始DPR"]=orig["hp"]*orig["count"] if lv==4 and v=="Xt" else 0
                        rec[v+"路线"]="边界检验"
                    w.writerow(rec)
            r=list(screen_rows(path))
            self.assertEqual(len(r),1)
            self.assertEqual(r[0]["等级"],"4")
            self.assertTrue(r[0]["同峰最简投影"].startswith("4级／Xt／"))
            self.assertEqual((r[0]["阶段下界"],r[0]["阶段上界"]),(0.,1.))
            self.assertEqual(long_deployment_bound("Wizard",1),(0.,.5))
            self.assertGreater(float(r[0]["其余无部署状态至少需要的成功率"]),0.)


if __name__=="__main__":
    unittest.main()
