"""Reviewed wording changes for project prose; identifiers and evidence stay intact."""
from __future__ import annotations

import re

# These substitutions clarify the project's own analysis vocabulary. They do
# not rewrite rule quotations, numbers, named resources, or historical inputs.
REPLACEMENTS = (
    ("职业底盘", "本职能力"), ("本职底盘", "本职能力"),
    ("同源底盘", "同来源的本职"),
    ("席位净增", "换人带来的提升"), ("席位增量", "换人带来的提升"),
    ("两队席位", "两支对照队伍"),
    ("交付能力", "完成任务的能力"), ("交付率", "目标完成率"),
    ("已签的测量", "已经核对的测量"), ("已签测量", "已经核对的测量"),
    ("已签实测", "已经核对的实测"), ("已签观测", "已经核对的观测"),
    ("已签版本", "已经核对的数据版本"), ("已签数值", "已经核对的数值"),
    ("已签分片", "已经核对的数据文件"), ("已签结果", "已经核对的结果"),
    ("付款动作", "支付代价所需的动作"), ("付款来源", "代价由谁支付"),
    ("对应付款", "对应的资源消耗"),
    ("相同书架", "相同可用资料范围"), ("同一书架", "同一可用资料范围"),
    ("关联书架", "关联资料范围"), ("联合书架", "联合使用的资料"),
    ("书架变化", "可用资料范围的变化"), ("书架准入", "资料使用条件"),
    ("战术机动与投送", "机动与投送"), ("战役级解题", "战略能力"),
    ("过线等级数", "达标等级数"), ("过线证据", "达标证据"),
    ("未舍入实值", "未经舍入的数值"),
)
_PROTECTED = re.compile(r"(`+)(?:[^`]|(?!\1)`)*?\1|\]\((?:[^()\n]|\([^()\n]*\))*\)|https?://[^\s<>]+|<[^>\n]*>")
_FENCE = re.compile(r"^\s*(`{3,}|~{3,})")


def wording(text: str) -> str:
    def segment(value):
        for old, new in REPLACEMENTS:
            value = value.replace(old, new)
        return value

    rows, fence, protected_heading = [], None, None
    front = text.startswith('---\n')
    for n, line in enumerate(text.splitlines(keepends=True)):
        if front:
            rows.append(line)
            if n and line.strip() == '---':
                front = False
            continue
        mark = _FENCE.match(line)
        if mark:
            if fence is None:
                fence = mark[1]
            elif mark[1][0] == fence[0] and len(mark[1]) >= len(fence):
                fence = None
            rows.append(line)
            continue
        if fence:
            rows.append(line)
            continue
        heading = re.match(r'^(#{1,6})\s+(.+)', line)
        if heading:
            depth, title = len(heading[1]), heading[2].strip()
            if protected_heading and depth <= protected_heading:
                protected_heading = None
            if protected_heading is None and re.search(r'原文|原稿|附注|作者说明|个人备注|私人备注|^Note\b', title, re.I):
                protected_heading = depth
            # Generic editing does not rename anchors. Taxonomy headings are
            # changed explicitly by their owning renderer.
            rows.append(line)
            continue
        if fence or protected_heading or line.lstrip().startswith('>') or re.match(r'^\s*\[[^\]]+\]:', line):
            rows.append(line)
            continue
        pieces, start = [], 0
        for match in _PROTECTED.finditer(line):
            pieces.extend((segment(line[start:match.start()]), match[0]))
            start = match.end()
        pieces.append(segment(line[start:]))
        rows.append(''.join(pieces))
    return ''.join(rows)
