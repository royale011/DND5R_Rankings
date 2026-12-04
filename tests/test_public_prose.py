import unittest
from unittest.mock import patch

from strength.editorial import Section
from strength.reviews.prose_checks import inspect_prose, line_key, retained, revised_sections, verify_prose


def body(sentence, title='详细评价'):
    return '# 职业\n\n## '+title+'\n\n'+sentence+'\n'


class PublicProseTests(unittest.TestCase):
    def test_whole_character_assertions_include_chinese_adjacent_and_unicode_grades(self):
        for sentence in (
            '四个Tier均为A+。','综合因此从S-起步。','它不到S。','终局仍维持 Ｓ−。',
            '整个阶段的综合强度为 S‑。','这是功能完整的 A，而不是 A+。','完整角色给 `S＋`。',
        ):
            with self.subTest(sentence=sentence),self.assertRaises(ValueError):
                verify_prose(body(sentence),'test')

    def test_author_can_explain_the_mechanism_or_quote_the_new_numeric_score(self):
        self.assertEqual(verify_prose(body('第七级把一道戏法换进攻击动作。综合分 50.942，官方同阶 P51.2。'),'test'),[])

    def test_independent_measurements_history_and_design_are_not_overall_assertions(self):
        for sentence,title in (
            ('主题 A+，设计质量 S。','设计相关评分'),('四阶的 DPR 均为 A。','详细评价'),
            ('完整角色的远程爆发 DPR 为 S。','详细评价'),('历史总评为 S。','详细评价'),
            ('| T2 | EX | 对具名目标的成功率 |','DPR计算差异'),
            ('V/S/M 组件、B/P/S 抗性和 AC 分别核对。','特性与规则接口审计'),
        ):
            with self.subTest(sentence=sentence):
                self.assertFalse([f for f in inspect_prose(body(sentence,title)) if f.kind=='overall'])

    def test_unknown_ambiguous_uses_remain_findable_without_blocking_the_release(self):
        out=verify_prose(body('这是一条S级应急窗口。'),'new subject')
        self.assertEqual([(f.kind,f.section) for f in out],[('check','详细评价')])
        self.assertTrue(retained())

    def test_edits_require_the_audited_identity_section_and_matching_source(self):
        r=Section('详细评价','完整角色为S线。每次仍须花反应。')
        desired=[{'section':r.title,'line':line_key(r.body),'edits':[['完整角色为S线。','']]}]
        with patch('strength.reviews.prose_checks.edits',return_value={'test':desired}):
            self.assertEqual(revised_sections('other',[r]),[r])
            design=Section('设计相关评分',r.body)
            self.assertEqual(revised_sections('test',[r,design]),[Section(r.title,'每次仍须花反应。'),design])
            with self.assertRaises(ValueError):revised_sections('test',[Section(r.title,'原文已经改变。')])
            with self.assertRaises(ValueError):revised_sections('test',[r,r])

    def test_source_link_reformatting_does_not_change_the_editorial_anchor(self):
        old='实测见[甲](../书目/foo.md)，每次消耗反应。'
        new='实测见[甲](https://example.com/book/edition)，每次消耗反应。'
        self.assertEqual(line_key(old),line_key(new))
        self.assertNotEqual(line_key(old),line_key(new.replace('反应','附赠动作')))
