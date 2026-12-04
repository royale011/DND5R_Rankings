import csv
import gzip
import tempfile
import unittest
from pathlib import Path

from dpr.review_evidence import CASES, PARENT, SCORE, generate
from dpr.resource_matrix.model import CLASSES, tier


class ReviewEvidenceTest(unittest.TestCase):
    def test_damage_cost_and_equal_chassis_have_traceable_review_text(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            output = root/"official"
            output.mkdir()
            fields = ("身份","子职／底盘","Tier","等级","分项",SCORE,PARENT,"DPR评级",
                      "本体加权有效HP","部署加权有效HP","复核结果")
            stages, levels, profiles = [], [], []

            def add(key, name, lv, lane, score, parent):
                r = [key,name,tier(lv),lv,lane,score,parent,"A",17,3,"已测差量" if score!=parent else "等同本职"]
                stages.append(r)
                levels.append(r)
                profiles.append([key,lv,lane,"基准配置","普通攻击",17,3,"额外攻击"])

            for key,(lv,lane,_,_) in CASES.items():
                add(key,CLASSES[key],lv,lane,20,20)
            add("EldritchKnight","奥法骑士",20,"远程范围",23,10)
            add("ValorTurret","勇气诗人 CME 炮台",20,"近距爆发",30,30)
            add("Fighter/Test/TST","测试子职",20,"远程范围",18,20)
            add("Fighter/Equal/TST","同值子职",20,"远程范围",20,20)
            for filename, header, data in (
                ("tiers.csv",fields,stages),("levels.csv",fields,levels),
                ("profiles.csv.gz",("身份","等级","分项","配置","N路线","N本体有效HP","N部署有效HP","own路线"),profiles),
                ("sources.csv",("身份","来源类型","职业","子职","正式来源","结构化源文件","逐项判定依据"),
                 [[f"Fighter/{key}/TST","官方子职","战士",name,"TST","data/class.json","核对过的规则。"]
                  for key,name in (("Test","测试子职"),("Equal","同值子职"))])):
                opener = gzip.open if filename.endswith(".gz") else open
                with opener(output/filename,"wt",encoding="utf-8",newline="") as file:
                    writer = csv.writer(file)
                    writer.writerow(header)
                    writer.writerows(data)

            generate(root)
            evidence = output/"review-evidence"
            self.assertEqual(len(list(evidence.glob("*.md"))),len(CLASSES)+1)
            fighter = (evidence/"Fighter.md").read_text("utf-8")
            self.assertIn("相差 -2 个百分点",fighter)
            self.assertIn("已有逐项继承依据",fighter)
            self.assertIn("../../../../../data/class.json",fighter)
            self.assertIn("勇气诗人 CME 炮台",(evidence/"README.md").read_text("utf-8"))
