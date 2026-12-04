"""Regression checks for publication scope, feat mixtures and conditional records."""
import csv
import math
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from dpr.resource_matrix.model import Access, Route, dice, save
from dpr.resource_matrix.subclasses.adoption import probabilities, weight
from dpr.resource_matrix.subclasses.catalog import catalog
from dpr.resource_matrix.subclasses.report import evocation
from dpr.resource_matrix.subclasses.resources import empowered, hero_spells
from dpr.resource_matrix.subclasses.other_resources import overload
from dpr.resource_matrix.engine import node

class OfficialCorpusTests(unittest.TestCase):
    def test_regrade_migrates_both_tables_after_validation(self):
        from dpr.resource_matrix import __main__ as base
        from dpr.resource_matrix.model import CN, tier
        from dpr.resource_matrix.subclasses import report

        champion = next(s for s in catalog() if s.cls == "Fighter" and s.name == "Champion")
        cases = {"Fighter": "战士"}
        with (TemporaryDirectory() as directory, patch.object(base, "CASES", cases),
              patch.object(report, "CASES", cases), patch.object(report, "CLASSES", cases),
              patch.object(report, "catalog", return_value=(champion,))):
            out = Path(directory)
            official = out / "official"
            official.mkdir()
            for file, axis, count, grade_col, display in (
                ("levels.csv", "等级", 20, "等级rank", "加权%"),
                ("tiers.csv", "Tier", 4, "rank", "最终加权%"),
            ):
                columns = ["Tier", "等级"] if axis == "等级" else ["Tier"]
                core_rows, all_rows = [], []
                for pos in range(1, count + 1):
                    position = [tier(pos), pos] if axis == "等级" else [pos]
                    for lane in CN.values():
                        core_rows.append(["战士", *position, lane, "31.000000", "31.0",
                                          "A+", "dpr-v2.0", "待定（暂行）"])
                        for subject in ("Fighter", champion.key):
                            old = "EX" if subject == champion.key and lane == "近距范围" else "A+"
                            all_rows.append([subject, *position, lane, "31.0", old, "31.0"])
                base.write_csv(out / file, ["职业", *columns, "分项", display, report.KI,
                                            grade_col, "DPR量尺版本", "档线状态"], core_rows)
                with (official / file).open("w", encoding="utf-8-sig", newline="") as stream:
                    writer = csv.writer(stream, lineterminator="\n")
                    writer.writerow(["身份", *columns, "分项", report.KI, "暂行档", "底盘未舍入%"])
                    writer.writerows(all_rows)

            path = out / "tiers.csv"
            valid = path.read_bytes()
            path.write_bytes(valid.replace(b"31.000000,31.0", b"30.000000,30.0", 1))
            original = (official / "tiers.csv").read_bytes()
            with self.assertRaisesRegex(ValueError, "逐级均值"):
                report.regrade_published(out)
            self.assertEqual((official / "tiers.csv").read_bytes(), original)
            self.assertFalse((official / "ranks.md").exists())

            path.write_bytes(valid)
            report.regrade_published(out)
            for file in ("levels.csv", "tiers.csv"):
                with (official / file).open(encoding="utf-8-sig", newline="") as stream:
                    rows = list(csv.DictReader(stream))
                self.assertNotIn("暂行档", rows[0])
                for row in rows:
                    self.assertEqual(row["DPR量尺版本"], "dpr-v2.3")
                    if row["分项"] == "远程爆发":
                        self.assertEqual(row["DPR评级"], report.grade("ranged_burst",31.0,int(row["Tier"])))
                    if row["身份"] == champion.key and row["分项"] == "近距范围":
                        self.assertEqual(row["DPR评级"], "EX")
            self.assertIn("EX 31.00%", (official / "ranks.md").read_text("utf-8"))

    def test_published_identity_and_hero_mapping(self):
        rows=catalog()
        self.assertEqual(len(rows),len({s.key for s in rows}))
        self.assertEqual([s.key for s in rows if s.name in ("Bladesinger", "Bladesinging")],
                         ["Wizard/Bladesinger/FRHoF"])
        self.assertEqual({s.name for s in rows if s.source=="EGW"},
                         {"Chronurgy Magic","Graviturgy Magic","Echo Knight"})
        self.assertEqual({s.file_class for s in rows if s.name in ("Demon Hunter","Oath of the Ebon Blade")},
                         {"demonhunter","deathknight"})
        for s in rows:
            self.assertTrue(s.features)
            self.assertTrue(all(lv>=3 for lv,f in s.features))
        self.assertNotIn("Consecration",hero_spells("Death Knight"))
        self.assertIn("Throw Glaive",hero_spells("Demon Hunter"))

    def test_adoption_is_a_prefight_distribution(self):
        for s in catalog():
            for level in (1,4,8,17,19,20):
                p=probabilities(s.cls,level,s)
                self.assertAlmostEqual(sum(p.values()),1)
                self.assertGreaterEqual(min(p.values()),0)
        self.assertEqual(set(probabilities("Fighter",20)),{"ordinary","shadow_pact","fey_pact"})
        self.assertEqual(probabilities("Fighter",20)["shadow_pact"],.025)
        self.assertEqual(weight("Ranger",16),weight("Ranger",17))
        self.assertGreater(weight("Cleric",8),weight("Paladin",8))
        self.assertEqual(weight("Wizard",3),0)

    def test_hit_dice_and_alternative_boon(self):
        spell=save(dice(8,6),16,"dex",targets=3,castSpell="Fireball")
        route=Route("火球术",[[spell],[spell],[spell]],Access(1),150)
        choices=empowered("Wizard",8,"ranged_sustained",[route])
        charged=choices[-1]
        self.assertEqual(sum(bool(e.get("oneRollRider")) for t in charged.turns for e in t),1)
        self.assertEqual(charged.turns[0][0]["oneRollRider"],[[2,6,1]])
        self.assertTrue(all(not r.boon for r in overload(19,[route])))
        self.assertFalse(overload(19,[route.variant(name="双暴龙")]))
        weights={"ordinary":.5,"evocation":.3,"ordinary+overload":.1,"evocation+overload":.1}
        data={n:{"base":x} for n,x in zip(weights,(10,20,12,25))}
        p,off,on,delta,contribution=evocation(data,weights)
        self.assertAlmostEqual(p,.4)
        self.assertAlmostEqual(contribution,.3*(20-10)+.1*(25-12))

    def test_orb_does_not_bounce_back(self):
        from dpr.resource_matrix.model import attack
        orb=attack(dice(9,8),0,100,orbDice=9,maxLeaps=7,targets=3)
        target=dict(hp=1000,ac=10,saves={},count=3)
        raw,eff,*_=node([dict(turns=[[orb]],target=target,salt=10)],8192,42)[0]
        # Nine original dice guarantee a repeat. Each successive hit still
        # requires another attack; no creature is selected twice.
        expected=sum(.95**i for i in range(3))*(.95+.05)*9*4.5
        self.assertLess(abs(raw-expected),1.0)
        self.assertEqual(raw,eff)
