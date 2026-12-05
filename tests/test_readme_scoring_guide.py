import csv
import json
import unittest
from pathlib import Path

from strength.percentiles import REFERENCE_ID, approved
from strength.review_facets import controlled_label,gap
from strength.reviews.design_guide import BEGIN,END,sync
from strength.scale import Calibration
from strength.storage import ROOT,PUBLIC
from tools.update_readme_toc import add_or_update_toc


def fighter_rows(path):
    with path.open(encoding='utf-8-sig',newline='') as f:
        return [r for r in csv.DictReader(f) if r['身份']=='Fighter' and r['Tier']=='2']


class ReaderGuideTests(unittest.TestCase):
    def test_reader_comparison_uses_true_contributions_and_coverage(self):
        text=(ROOT/'README.md').read_text('utf8')
        section=text.split('<summary>为什么 T2 的无子职游荡者会排在圣武士之前？</summary>',1)[1].split('</details>',1)[0]
        release=json.loads((PUBLIC/'current.json').read_bytes())['release']
        folder=PUBLIC/'score-tables'/release
        with (folder/'全部阶段与环境.csv').open(encoding='utf-8-sig',newline='') as f:
            rows=[r for r in csv.DictReader(f) if r['书目']=='same' and r['主副版本']=='采用']
        chars={r['身份'] for r in rows}
        self.assertIn(f'{len(chars)} 个公开本职和子职',text)
        self.assertGreaterEqual(min(float(r['未舍入综合分']) for r in rows),35)
        t4=[float(r['未舍入综合分']) for r in rows if r['Tier']=='4']
        self.assertIn(f'T4 的 {len(t4)} 个身份中有 {sum(55<=v<60 for v in t4)} 个处于 55 分至不足 60 分之间',text)
        from strength.formal_measures import minimum_folder
        from strength.scoring import Scores
        bank=Scores(minimum_folder())
        for name,key in [('游荡者','Rogue'),('圣武士','Paladin')]:
            r=next(r for r in rows if r['Tier']=='2' and r['身份']==key)
            pp=approved()[1][2].position(float(r['未舍入综合分']))[0]
            from strength.bands import band
            grade=band(2,float(r['未舍入综合分']))
            self.assertEqual(grade,r['综合档位'])
            self.assertIn(f"**{grade} · {r['综合分']} · P{pp:.1f}**",section)
            parts=[name,*[f"{float(r[col]):+.3f}" for col in ('冒险日贡献pp','伤害贡献pp','岗位贡献pp','受控题贡献pp')]]
            self.assertIn('| '+' | '.join(parts)+' |',section)
            vs=[next(t.raw_seat_pp for t in bank.level_terms(key,lv,'standard',team) if t.term_id=='day.5')
                for lv in range(5,11) for team in ('mixed','bard')]
            self.assertIn(f'{sum(vs)/len(vs):+.2f}',section)

    def test_current_readme_references_match_the_published_scale(self):
        import re

        self.assertEqual(json.loads((PUBLIC/'formal-publication.json').read_bytes())['reference'],REFERENCE_ID)
        for page in (ROOT/'README.md', ROOT/'Rankings/README.md', PUBLIC/'README.md'):
            links=re.findall(r'\]\(([^)]+/official-subclasses-equal-class-[^)]+\.json)\)',page.read_text('utf8'))
            self.assertTrue(links,page)
            for link in links:
                self.assertEqual((page.parent/link).resolve(),PUBLIC/'percentiles'/f'{REFERENCE_ID}.json',page)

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
        _,number=model.project(pp)
        self.assertIn('不可替代性证据',row)
        self.assertNotIn('资格上限起点',row)
        self.assertAlmostEqual(number,float(row['未舍入综合分']),places=10)
        self.assertIn(f"P{approved()[1][2].position(number)[0]:.1f}",text)
        self.assertNotIn('现行档位',row)
        self.assertEqual(row['官方同阶 P'],f"P{approved()[1][2].position(number)[0]:.1f}")
        damage=next(r for r in fighter_rows(p/'分项/六项DPR.csv') if r['分项']=='近距单体持续')
        self.assertIn(f"{float(damage['全资源加权有效削血%']):.3f}%",text)
        functional=next(r for r in fighter_rows(p/'分项/十一项受控能力.csv') if r['分项']=='侦察与情报')
        actor,base=[float(functional[k])/100 for k in ('本人完成率%','普通替补完成率%')]
        filled=gap(actor,base)
        self.assertIn(f'{filled:.2f}%',text)
        self.assertEqual(controlled_label(actor,filled),functional['现行缺口补足试读档'])
