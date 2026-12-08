import unittest

from strength.readable_prose import wording


class ReadableProseTests(unittest.TestCase):
    def test_protected_source_code_links_and_author_notes_are_unchanged(self):
        source='''---
title: 底盘
---
# 标题里的底盘

职业底盘在 3 级才取得该能力，不得提前计入。可能有效。
`底盘` [说明](底盘.md#席位净增) https://example.org/底盘
```python
value = "底盘"
```
> 引用中的底盘。
## 原文
底盘，每回合一次。
### 附注
作者的底盘。
## 评价
同一本职底盘比较席位净增。
## 私人附注
这一段底盘不能改。
'''
        changed=wording(source)
        self.assertIn('本职能力在 3 级才取得该能力，不得提前计入。可能有效。',changed)
        self.assertIn('同一本职能力比较换人带来的提升。',changed)
        self.assertEqual(source.split('## 原文\n')[1].split('## 评价')[0],changed.split('## 原文\n')[1].split('## 评价')[0])
        self.assertEqual(source.split('## 私人附注')[1],changed.split('## 私人附注')[1])
        for text in ['title: 底盘','# 标题里的底盘','`底盘`','(底盘.md#席位净增)','https://example.org/底盘','value = "底盘"','> 引用中的底盘。']:
            self.assertIn(text,changed)

    def test_wording_is_idempotent_and_retains_qualifiers_and_numbers(self):
        source='同源底盘仅在17级、每回合首次命中时可能取得优势；尚未核实。席位净增为 −2.50 个百分点。'
        changed=wording(source)
        self.assertEqual(wording(changed),changed)
        for item in ['仅在17级','每回合首次命中','可能','尚未核实','−2.50 个百分点']:
            self.assertIn(item,changed)

    def test_ambiguous_game_terms_are_not_globally_replaced(self):
        source='协力者以合格生物为底盘。强行接近仍须支付过线和脱离的成本。这个用法有实值。'
        self.assertEqual(wording(source),source)

    def test_nested_source_and_fenced_headings_do_not_end_protection(self):
        source='## 原文\n职业底盘。\n### 附注\n职业底盘。\n### 特性\n职业底盘。\n```md\n## 评价\n```\n职业底盘。\n'
        self.assertEqual(wording(source),source)
        text='```md\n## 原文\n```\n职业底盘。\n'
        self.assertEqual(wording(text),text.replace('职业底盘','本职能力'))


if __name__=='__main__':
    unittest.main()
