import json
from pathlib import Path
import subprocess
import unittest

from dpr.tarrasque_melee import Case,attack,build,cases,ex_witnesses,initiative_probability,solve


class TarrasqueMelee(unittest.TestCase):
    def test_counts_and_slots_are_not_shared_by_two_actors(self):
        for cls,number in (("fighter",10),("ek",10),("samurai",11),("echo",12),("valor",7),("blade",5)):
            r=Case(cls,"固定",8,"contact","extreme")
            self.assertEqual(len(build(r)["attacks"]),number)
        r=Case("ek","本体插件",8,"contact","extreme","fresh4",True)
        own,copy=build(r),build(r,unit=True)
        self.assertFalse(own["boon"] or copy["boon"] or copy["adv"] or copy["ink"])
        self.assertEqual(len(copy["attacks"]),9)
        self.assertEqual(next(d for k,d,f in copy["attacks"][0]["parts"] if k=="cold"),[(2,8,1)])
        self.assertEqual(next(d for k,d,f in own["attacks"][0]["parts"] if k=="cold"),[(6,8,1)])
        self.assertFalse(any(k=="radiant" for a in copy["attacks"] for k,_,_ in a["parts"]))
        depleted=Case("ek","震后",0,"gone","extreme","lost",True)
        self.assertFalse(any(k=="cold" for a in build(depleted,unit=True)["attacks"] for k,_,_ in a["parts"]))
        reopened=Case("ek","剩余插件",8,"reopen","extreme")
        self.assertEqual(len(build(reopened)["attacks"]),6)
        self.assertEqual(len(build(reopened,cme=False,same_actions=False)["attacks"]),10)

    def test_integer_damage_and_shared_enemy_hp(self):
        def simple(kind,flat):
            return dict(attacks=[attack([(kind,[],flat),("fire",[(2,20,1)],0)],100)],adv=False,boon=False,studied=False,ink=False)
        own=simple("slashing",11);unit=simple("cold",5)
        job=dict(hp=6,ac=25,resist=["slashing"],immune=["fire"],
                 cases=[dict(own=own,unit=unit)])
        node=Path(__file__).resolve().parents[1]/"tarrasque_melee_exact.mjs"
        data=json.loads(subprocess.run(["node",str(node)],input=json.dumps(job),
                                      text=True,capture_output=True,check=True).stdout)[0]
        self.assertAlmostEqual(data["raw"],9.5)
        self.assertAlmostEqual(data["kill"],.95**2)
        expected=.95**2*6+2*.95*.05*5
        self.assertAlmostEqual(data["cap"],expected)
        self.assertAlmostEqual(data["unitCap"],expected-4.75)

    def test_cme_raw_gain_checks_expected_hits_and_crits(self):
        rows=[Case(cls,"插件",8,"contact","extreme") for cls in ("fighter","ek","samurai","echo")]
        data=solve(rows)
        deltas=[]
        for _,actual,off,_ in data:
            delta=actual["raw"]-off["raw"]
            self.assertAlmostEqual(delta,27*(actual["ownHits"]+actual["ownCrit"]),places=8)
            self.assertLessEqual(actual["cap"],697)
            deltas.append(delta)
        self.assertAlmostEqual(deltas[0],deltas[1],places=8)
        self.assertLess(deltas[1],deltas[2]);self.assertLess(deltas[2],deltas[3])

    def test_certificates_and_timing(self):
        rows=ex_witnesses()
        self.assertEqual(len({r["evidence_id"] for r in rows}),9)
        self.assertEqual(sum(r["prob"]>=.5 for r in rows),6)
        self.assertAlmostEqual(initiative_probability(2),.02)
        self.assertAlmostEqual(initiative_probability(2,advantage=True),.03725)
