import csv
import json
import unittest
from pathlib import Path

from strength.percentiles import approved
from strength.review_facets import controlled_label,gap
from strength.reviews.design_guide import BEGIN,END,sync
from strength.scale import Calibration,DisplayBands
from strength.storage import ROOT,PUBLIC
from tools.update_readme_toc import add_or_update_toc


def fighter_rows(path):
    with path.open(encoding='utf-8-sig',newline='') as f:
        return [r for r in csv.DictReader(f) if r['身份']=='Fighter' and r['Tier']=='2']


class ReaderGuideTests(unittest.TestCase):
    def test_homepage_carries_the_approved_five_design_tables_and_valid_toc(self):
        sync(check=True)
        text=(ROOT/'README.md').read_text('utf8');amount=text.split(BEGIN,1)[1].split(END,1)[0]
        self.assertEqual(amount.count('<details>'),5)
        self.assertEqual(add_or_update_toc(text),text)

    def test_worked_example_can_be_recomputed_from_the_public_numbers(self):
        text=(ROOT/'README.md').read_text('utf8');release=json.loads((PUBLIC/'current.json').read_bytes())['release']
        p=PUBLIC/'score-tables'/release
        row=next(r for r in fighter_rows(p/'全部阶段与环境.csv') if r['书目']=='same' and r['主副版本']=='采用')
        for key in ('混合队pp','诗人队pp','冒险日贡献pp','伤害贡献pp','岗位贡献pp','受控题贡献pp','两队净增pp','综合分'):
            self.assertIn(f"{float(row[key]):.3f}",text)
        pp=float(row['两队净增pp'])
        with (ROOT/'docs/work-notes/tier-adventure-days/field-trial/conversion.csv').open(encoding='utf-8-sig') as f:
            c=next(v for v in csv.DictReader(f) if v['Tier']=='2')
        model=Calibration(*(float(c[n]) for n in ('净增中心pp','档序中心','每pp斜率')))
        _,number=model.project(pp,float(row['资格上限起点']))
        self.assertAlmostEqual(number,float(row['未舍入综合分']),places=10)
        self.assertIn(f"P{approved()[1][2].position(number)[0]:.1f}",text)
        self.assertEqual(row['现行档位'],DisplayBands.existing().label(number))
        damage=next(r for r in fighter_rows(p/'分项/六项DPR.csv') if r['分项']=='近距单体持续')
        self.assertIn(f"{float(damage['全资源加权有效削血%']):.3f}%",text)
        functional=next(r for r in fighter_rows(p/'分项/十一项受控能力.csv') if r['分项']=='侦察与情报')
        actor,base=[float(functional[k])/100 for k in ('本人完成率%','普通替补完成率%')]
        filled=gap(actor,base)
        self.assertIn(f'{filled:.2f}%',text)
        self.assertEqual(controlled_label(actor,filled),functional['现行缺口补足试读档'])
