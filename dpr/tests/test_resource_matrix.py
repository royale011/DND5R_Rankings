"""Regression checks for resource pricing, control of a roll and shared actions."""
import csv
from fractions import Fraction
from math import inf, nan, nextafter
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

from dpr.resource_matrix.engine import node, solve_class_level
from dpr.resource_matrix.holdouts import knight
from dpr.resource_matrix.model import CASES, CLASSES, LANES, Route, attack, auto, dice, slots, targets, turret_levels
from dpr.resource_matrix.opportunity import deployment, exchange
from dpr.resource_matrix.scoring import BAND_STATUS, BANDS, DPR_SCALE_VERSION, EX_MIN_SUCCESS_PROBABILITY, RAW_EX_SCREEN_PERCENT, RANKS, bands_for, calibrate_tiers, grade, states


class ResourceModelChecks(unittest.TestCase):
    def test_source_and_growth_breakpoints(self):
        self.assertEqual((len(CLASSES),len(CASES),len(targets())),(13,15,120))
        self.assertEqual(turret_levels(13),(1,2,10))
        self.assertEqual(turret_levels(14),(2,2,10))
        self.assertEqual(turret_levels(20),(2,2,16))
        self.assertEqual(max(slots("ValorTurret",20)),8)
        self.assertEqual(max(slots("EldritchKnight",18)),3)
        self.assertEqual(max(slots("EldritchKnight",19)),4)
        self.assertEqual(targets()[20,"ranged_aoe"]["hp"]*3,756)

    def test_opportunity_and_band_edges(self):
        for lane in LANES:
            self.assertEqual(grade(lane,0),"F")
            self.assertEqual(grade(lane,.000001),"E-")
            self.assertEqual(grade(lane,1),"E")
            for lv in (1,5,9,17,20):
                self.assertAlmostEqual(sum(w for _,w in states(lv,lane)),1)
        self.assertEqual(grade("close_sustained",100/9),"C+")
        self.assertEqual([deployment(d,10) for d in (5,10,15)],[0,.5,1])
        self.assertEqual(deployment(.2,0),1)
        self.assertEqual(exchange(Route("精通战争魔法·两换粉碎音波",[])),"两击")
        self.assertTrue(all("两换" not in r.name for r in knight(17,"ranged_aoe")))
        self.assertTrue(any("两换" in r.name for r in knight(18,"ranged_aoe")))

    def test_active_bands_match_the_review_standard(self):
        from tools.ranking_scale import MANIFEST, MANIFEST_PATH

        self.assertEqual(MANIFEST["active_dpr_scale_version"], DPR_SCALE_VERSION)
        self.assertEqual(MANIFEST["orders"][DPR_SCALE_VERSION], ["EX", *RANKS])
        text = MANIFEST_PATH.with_name(MANIFEST["dpr_scale_reference"]).read_text("utf-8")
        table = text.split("| 档位 |", 1)[1].split("\n\n", 1)[0].splitlines()
        cells = [[v.strip() for v in row.strip("|").split("|")] for row in table[2:]]
        self.assertEqual([row[0] for row in cells], RANKS)
        tier_columns = []
        for header in table[0].strip().strip("|").split("|"):
            category,stages=header.strip().split()
            first,*last=stages.replace("T","").split("–")
            tiers=range(int(first),int(last[0] if last else first)+1)
            lanes={"单体持续":("close_sustained","ranged_sustained"),
                   "单体爆发":("close_burst","ranged_burst"),"AoE":("close_aoe","ranged_aoe"),
                   "近距AoE":("close_aoe",),"远程AoE":("ranged_aoe",)}[category]
            tier_columns.append((lanes,tiers))
        self.assertCountEqual([(l,t) for lanes,group in tier_columns for l in lanes for t in group],
                              [(l,t) for l in LANES for t in range(1,5)])
        for column,(lanes,tiers) in enumerate(tier_columns,1):
            self.assertEqual(BAND_STATUS[lanes[0].split("_")[1]], "定稿")
            cuts=[float(Fraction(row[column].split("≈")[0].strip())) for row in cells[:-4]]
            for stage in tiers:
                for lane in lanes:
                    self.assertEqual(cuts,list(bands_for(lane,stage)[:-4]))
                    for i,boundary in enumerate(cuts):
                        self.assertEqual(grade(lane,boundary,stage),RANKS[i])
                        self.assertEqual(grade(lane,nextafter(boundary,0),stage),RANKS[i+1])
                    for value,rank in ((0,"F"),(nextafter(0,1),"E-"),(nextafter(.97,0),"E-"),
                                       (.97,"E"),(1,"E"),(100/36,"E"),(3,"E"),(nextafter(3,inf),"D"),(120,"S+")):
                        self.assertEqual(grade(lane,value,stage),rank)
                    for invalid in (-1,nan,inf):
                        with self.assertRaises(ValueError):
                            grade(lane,invalid,stage)
        self.assertEqual(RAW_EX_SCREEN_PERCENT, {"sustained":45, "burst":100, "aoe":100})
        self.assertEqual(EX_MIN_SUCCESS_PROBABILITY, .5)

    def test_t4_ranged_area_specialization(self):
        shared=bands_for("close_aoe",4)
        self.assertEqual(bands_for("ranged_aoe",4),(49,46.7,38.19,*shared[3:]))
        self.assertEqual(shared[:4],(45,40,34.96,29.17))
        self.assertEqual(grade("ranged_aoe",40.409256,4),"S-")
        self.assertEqual(grade("ranged_aoe",35.9639,4),"A+")
        for stage in (1,2,3):
            self.assertEqual(bands_for("ranged_aoe",stage),bands_for("close_aoe",stage))
        self.assertEqual(grade("ranged_aoe",nextafter(46.7,0),4),"S-")
        self.assertEqual(grade("ranged_aoe",46.7,4),"S")
        self.assertEqual(grade("ranged_aoe",46.983057597705496,4),"S")
        self.assertEqual(grade("ranged_aoe",49,4),"S+")

    def test_planning_labels_share_dice_only_after_damage_is_fixed(self):
        from dpr.resource_matrix.subclasses.measure import JobCache
        from dpr.resource_matrix.engine import native
        strike=attack(dice(1,6),4,8)
        base={"target":targets()[8,"close_burst"],"turns":[[dict(strike,link=strike)]],"salt":8}
        tags=dict(actionEconomy="bonus",lightAttack="nick",ownHolyWeapon=True,gwmBonus=3)
        tagged={**base,"turns":[[dict(strike,**tags,link=dict(strike,**tags))]]}
        changed={**base,"turns":[[dict(tagged["turns"][0][0],dice=dice(1,6)+dice(2,8))]]}
        with TemporaryDirectory() as directory:
            cache=JobCache(Path(directory)/"rolls.sqlite3")
            try:
                self.assertEqual(cache([base],128,19),cache([tagged],128,19))
                self.assertEqual(len(cache.values),1)
                self.assertEqual(node([base],128,19),node([tagged],128,19))
                cache([changed],128,19)
                self.assertEqual(len(cache.values),2)
                self.assertIn("ownHolyWeapon",tagged["turns"][0][0])
            finally:cache.db.close()
        for level,lane,expected in ((10,"close_burst",dice(1,6)),(11,"close_burst",dice(1,6)+dice(1,8)),
                                    (11,"ranged_burst",dice(1,6))):
            route=next(r for r in native("Paladin",level,lane) if r.loadout=="基本武器")
            self.assertEqual(route.turns[0][0]["dice"],expected)

    def test_reachable_s_plus_preserves_the_whole_curve(self):
        from dpr.resource_matrix.rank_bands import verified_opening_cutoff
        self.assertEqual(verified_opening_cutoff("aoe",(21,31,39,50.01),(21,31,39,49.99)),45)
        self.assertEqual(verified_opening_cutoff("sustained",(29.9,25,28,29),(29.8,25,28,29)),28)
        # Original common calibration: a weak T2 with a later reach exactly
        # at the cutoff keeps the complete curve, including the middle grades.
        from dpr.rank_density import OLD,SUSTAINED,BURST
        opening=(28,25,22,*OLD[SUSTAINED][3:],3,1,0,0)
        self.assertEqual(calibrate_tiers(opening,(30,24,26,28)),(opening,)*4)
        refreshed=(30,26,23,*opening[3:])
        self.assertEqual([b[0] for b in calibrate_tiers(refreshed,(30.08,26,29,29.12))],[30,29,29,29])
        self.assertEqual([b[0] for b in calibrate_tiers(refreshed,(30.08,26,30,29.12))],[30,30,30,29])
        for t in range(1,5):
            self.assertEqual(bands_for("ranged_sustained",t),bands_for("close_sustained",t))
            self.assertEqual(bands_for("close_aoe",t),BANDS["aoe"])
        self.assertEqual(grade("ranged_burst",31.218227993755416,3),"S-")
        self.assertEqual(grade("ranged_burst",31.218227993755416,4),"S+")
        self.assertEqual(bands_for("close_burst",4)[:6],(30.23,28.37,26.21,24.22,22.27,19.57))
        # After a genuine reset the next decision uses the new line. A lower
        # subsequent peak can still reach it. A second genuine loss resets it.
        historic_burst=(*OLD[BURST],3,1,0,0)
        self.assertEqual([b[0] for b in calibrate_tiers(historic_burst,(41,36,35,33))],[40,35,35,32])
        self.assertEqual([b[0] for b in calibrate_tiers(historic_burst,(41,30,36,35))],[40,35,35,35])
        for invalid in (0,5):
            with self.assertRaises(ValueError):
                grade("close_burst",31,invalid)

    def test_saved_scores_can_be_regraded_without_simulation(self):
        from dpr.resource_matrix import __main__ as report

        with (
            TemporaryDirectory() as folder,
            patch.object(report, "CASES", {"test": "样例"}),
            patch.object(report, "TIER_LEVELS", ((1, 1),)),
            patch.object(report, "solve_class_level", side_effect=AssertionError("unexpected simulation")),
        ):
            out = Path(folder)
            value = nextafter(3, inf)
            for filename, label, rank in (("levels.csv","加权%","等级rank"), ("tiers.csv","最终加权%","rank")):
                rows = [["样例", 1, 1, report.CN[lane], "3.000000", repr(value), "旧档", "旧版", "旧状态"]
                        for lane in LANES]
                report.write_csv(out / filename, ["职业","Tier","等级","分项",label,"查档用未舍入%",
                                                  rank,"DPR量尺版本","档线状态"], rows)
            report.regrade(out)
            self.assertEqual((out/"ranks.md").read_text("utf-8").count("D · 3.00%"), 6)
            with (out/"levels.csv").open(encoding="utf-8-sig", newline="") as fp:
                for row in csv.DictReader(fp):
                    self.assertEqual((row["等级rank"], row["DPR量尺版本"], row["档线状态"]),
                                     ("D", DPR_SCALE_VERSION, "定稿"))
            saved = {f.name:f.read_bytes() for f in out.iterdir()}
            report.regrade(out)
            self.assertEqual(saved, {f.name:f.read_bytes() for f in out.iterdir()})
            # A corrupt stage mean fails before it can overwrite either valid report.
            tiers = out/"tiers.csv"
            data = saved["tiers.csv"].replace(repr(value).encode(), b"3.0", 1)
            tiers.write_bytes(data)
            with self.assertRaisesRegex(ValueError, "逐级均值"):
                report.regrade(out)
            self.assertEqual(tiers.read_bytes(), data)
            self.assertEqual((out/"levels.csv").read_bytes(), saved["levels.csv"])

    @unittest.skipUnless(shutil.which("node"),"optional six-aspect simulator uses Node")
    def test_actual_target_stops_accruing_hp_damage(self):
        target={"hp":20,"ac":15,"count":1,"saves":{}}
        guaranteed=auto([],27)
        job=dict(target=target,turns=[[guaranteed]]*3,boon=False,salt=2,report=True,trajectory=True)
        r=node([job],20,399)[0]
        self.assertEqual(r[4:7],[27,27,27])
        self.assertEqual(r[7:10],[20,20,20])
        self.assertEqual(r[10:13],[1,1,1])

    @unittest.skipUnless(shutil.which("node"),"optional six-aspect simulator uses Node")
    def test_item_and_origin_do_not_pay_fighter_for_remote_area(self):
        out=solve_class_level("Fighter",20,32,256)[2]["ranged_aoe"]
        self.assertEqual(out["N"]["pct"],0)
        self.assertEqual(out["no_build"],0)
        self.assertGreater(out["base"],0)  # a native Push mastery plus the Drops feat can collide two distinct foes
        self.assertGreater(out["personal"],0)
        self.assertGreater(out["Xt"]["pct"],10)

    @unittest.skipUnless(shutil.which("node"),"optional six-aspect simulator uses Node")
    def test_retained_attacks_are_excluded_from_area_credit(self):
        target=dict(hp=500,ac=10,count=2,saves={"dex":0})
        hit=attack(dice(1,6),5,12,mark=True,markOnly=True)
        spell=dict(kind="save",dice=dice(2,6),dc=16,stat="dex",half=True,targets=2,spell=True)
        job=dict(target=target,turns=[[hit,spell]],boon=False,salt=7)
        separated,whole=node([job,dict(job,countWeapons=True)],4096,843)
        self.assertGreater(whole[1]-separated[1],7)
        self.assertLess(whole[1]-separated[1],10)


if __name__=="__main__":unittest.main()
