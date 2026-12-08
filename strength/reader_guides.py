"""Reader summaries of existing assessments and subclass scores, without new ratings."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from statistics import median
from math import isfinite

from .readable_prose import wording
from .report import table

CAPABILITY_TITLE = '关键能力速览'
CLASS_TITLE = '带子职的职业概览'
FAMILIES = {
    'wotc_official': '官方',
    'wotc_official_digital': '官方',
    'wotc_ua': 'UA',
    'wotc_ua_named_mapping': 'UA',
    'partnered_publication': '合作方与出版第三方',
}
FAMILY_ORDER = ('官方', '合作方与出版第三方', 'UA')
LEVEL_START = (1, 5, 11, 17)


def capability_texts(note, tiers):
    """Keep each attested paragraph complete, including its conditions and costs."""
    if not note.get('sources') or set(note['tiers']) != {str(t) for t in tiers}:
        raise ValueError(('Incomplete capability evidence or tier coverage', note.get('identity')))
    values = [wording(note['tiers'][str(t)].strip()) for t in tiers]
    if any(not text or '\n#' in text for text in values):
        raise ValueError(('Invalid capability paragraph', note.get('identity')))
    return values


def capability_section(note, stages):
    texts = capability_texts(note, [r.tier for r in stages])
    rows = []
    for r, text in zip(stages, texts, strict=True):
        start = LEVEL_START[r.tier - 1]
        end = start + r.levels - 1
        span = str(start) if start == end else f'{start}–{end}'
        rows.append((f'T{r.tier} · {span} 级', text))
    return '\n'.join([
        '## ' + CAPABILITY_TITLE, '',
        '先看各阶段用什么能力、怎样起作用，以及使用时要付出的代价。'
        '下表列主要转折，同阶段也会继续使用先前取得且仍有效的能力；阶段中途取得的特性，从实际取得等级才开始生效。'
        '互相竞争动作、专注或资源的用法须分别选择。', '',
        *table(('阶段', '关键能力、作用与使用条件'), rows),
    ])


@dataclass(frozen=True)
class Distribution:
    count: int
    middle: float
    low: float
    high: float
    low_keys: tuple[str, ...]
    high_keys: tuple[str, ...]


def distribution(values):
    """Use unrounded scores; include every exact tie and never impute missing tiers."""
    values = list(values)
    if not values:
        return None
    if len({key for key, _ in values}) != len(values):
        raise ValueError('Duplicate subclass in a class overview')
    if any(not isfinite(value) for _, value in values):
        raise ValueError('Non-finite subclass score')
    ordered = sorted(values, key=lambda row: (row[1], row[0]))
    scores = [v for _, v in ordered]
    low, high = scores[0], scores[-1]
    return Distribution(len(scores), median(scores), low, high,
                        tuple(k for k, v in ordered if v == low),
                        tuple(k for k, v in ordered if v == high))


def class_members(boards, *, family='官方', class_name=None):
    """Same-book, eligible public subclasses; alternate routes and base classes stay out."""
    if family not in FAMILY_ORDER:
        raise ValueError(('Unknown overview family', family))
    groups = defaultdict(list)
    for key, subject in boards.all_results.items():
        if subject.kind != 'subclass' or subject.shelf != 'same':
            continue
        if class_name is not None and subject.class_name != class_name:
            continue
        if FAMILIES[boards.docs[subject.identity_key]['authority']] == family:
            groups[subject.class_name].append(key)
    return {name: tuple(sorted(keys)) for name, keys in sorted(groups.items())}


def class_distributions(boards, *, family='官方', class_name=None):
    return {name: tuple(distribution((key, boards.stages[key, t].primary.continuous)
                                     for key in keys if (key, t) in boards.stages)
                        for t in range(1, 5))
            for name, keys in class_members(boards, family=family, class_name=class_name).items()}


CLASS_EXPLANATION = (
    '这里看选定子职后的完整人物，使用每个子职已有的综合分。'
    '中位数表示所列选项的中间位置，偶数项取中间两分的平均；范围列最低与最高。'
    '它们只概括这批子职，不是新的人物成绩，不另授档位或百分位。'
    '每个独立评测身份计一次，关联配法和构筑不重复加入，未出版阶段不补零。'
    '各来源分开统计，设计评分仍须阅读对应评测。'
)


def overview_root(boards, current):
    groups = class_distributions(boards)
    parents = {s.class_name: k for k, s in boards.all_results.items() if s.kind == 'base'}
    rows = []
    for name, stages in groups.items():
        def cell(value):
            return (f'{value.middle:.3f}<br>{value.low:.3f}–{value.high:.3f}（{value.count} 项）'
                    if value else '—')
        rows.append((boards.link(parents[name], current), *(cell(v) for v in stages)))
    return '\n'.join(['## ' + CLASS_TITLE, '', CLASS_EXPLANATION, '',
                      '本表仅含现行公开评测的官方子职，按本职名称排列。'
                      '每格先列中位数，再列分数范围与本阶子职数。'
                      '打开职业页可查最低、最高对应的子职，以及 UA 和第三方的独立概览。', '',
                      *table(('职业', 'T1', 'T2', 'T3', 'T4'), rows)])


def overview_class(boards, subject, current):
    rows = []
    for family in FAMILY_ORDER:
        stages = class_distributions(boards, family=family, class_name=subject.class_name).get(subject.class_name)
        if stages is None:
            continue
        for t, value in enumerate(stages, 1):
            if value is None:
                continue
            def edge(score, keys):
                return f'{score:.3f}<br>' + '、'.join(boards.link(key, current) for key in keys)
            rows.append((family, f'T{t}', value.count, f'{value.middle:.3f}',
                         edge(value.low, value.low_keys), edge(value.high, value.high_keys)))
    if not rows:
        return ''
    return '\n'.join(['## ' + CLASS_TITLE, '', CLASS_EXPLANATION, '',
                      '同分的最低／最高项全部列出。来源范围、物资和实际配法见各篇说明，'
                      '最低与最高只是这组条件下的读数，不代表其他团风下仍保持相同先后。', '',
                      *table(('来源范围', '阶段', '子职数', '中位数', '最低分及对应子职', '最高分及对应子职'), rows)])
