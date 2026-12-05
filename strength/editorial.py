"""Project versioned numeric sections into an authored review while retaining independent design judgments."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import re
from pathlib import Path

from .report import table


NUMERIC_HEADINGS={'分项评分','分项理由','分阶段综合','四阶综合','综合评分','数值依据','实测分差','同队任务','两队与两种环境'}
TABLE_OF_CONTENTS={'目录','分阶段子职排行榜','UA/合作方/第三方子职分阶段排行榜'}
MARKER=re.compile(r'^<!--\s*(?:scale_version|published_tier_count|strength_edition|overall_bands|percentile_reference):[^\n]*-->\s*$',re.M)
OLD_RATING=re.compile(r'(?<![A-Za-z])(?:EX|S\+\+|[SABCDE][+−-]?|F)(?![A-Za-z])')
OLD_SCALE_WORDS=re.compile(r'综合强度|旧版评分|强度评级|新定档|定档|分项评分|强度档|维持.{0,6}档|(?:评级|综合评分).{0,8}(?:为|是)|(?:Tier|T)\s*[1-4]')


@dataclass(frozen=True)
class Section:
    title:str
    body:str


def split_document(text):
    text=MARKER.sub('',text.replace('\r\n','\n')).strip()
    lines=text.splitlines();title='';preamble=[];sections=[];heading=None;part=[];fence=None
    for line in lines:
        block=re.match(r'^\s*(`{3,}|~{3,})',line)
        if block:
            char=block[1][0]
            if fence is None:fence=(char,len(block[1]))
            elif fence[0]==char and len(block[1])>=fence[1]:fence=None
        if not title and fence is None and line.startswith('# '):title=line[2:].strip();continue
        if fence is None and line.startswith('## '):
            if heading is None:preamble=part
            else:sections.append(Section(heading,'\n'.join(part).strip()))
            heading=line[3:].strip();part=[]
        else:part.append(line)
    if heading is None:preamble=part
    else:sections.append(Section(heading,'\n'.join(part).strip()))
    return title,'\n'.join(preamble).strip(),sections


def managed(title):
    return (title in NUMERIC_HEADINGS or title in TABLE_OF_CONTENTS or title.startswith('DPR-next') or
            title.startswith('DPR 执行') or title.startswith('四阶实测'))


def current_editorial(section):
    """The complete original remains in the editorial archive. Keep rule analysis current on the page."""
    section=Section(section.title,MARKER.sub('',section.body).strip())
    if '设计' in section.title or section.title.startswith('原文'):
        return section
    if any(word in section.title for word in ('横向校准','强度校准','伤害、专长与机会成本核算','分项解读')):
        return None
    kept=[]
    for block in section.body.split('\n\n'):
        if block.startswith('评价日期') or ('<!--' in block and 'strength_edition' in block):continue
        if OLD_RATING.search(block) and (OLD_SCALE_WORDS.search(block) or re.search(r'[SABCDE][+−-]?\s*[／/]\s*[SABCDE]',block)):
            continue
        kept.append(block)
    body='\n\n'.join(kept).strip()
    if not body:return None
    return Section(section.title,body)


def overall(rows,epoch):
    from tools.ranking_scale import ACTIVE_OVERALL_VERSION,TIER_LABELS
    if [t for t,_,_ in rows]!=list(range(1,len(rows)+1)):raise ValueError('Missing intermediate overall tier')
    markers=[]
    if len(rows)<4:markers.append(f'<!-- published_tier_count: {len(rows)} -->')
    markers.extend([f'<!-- scale_version: {ACTIVE_OVERALL_VERSION} -->','## 综合评分',''])
    markers.extend(table(('阶段','综合强度','scale_version','具体理由'),
                         ((TIER_LABELS[t-1],rating,ACTIVE_OVERALL_VERSION,why) for t,rating,why in rows)))
    return '\n'.join(markers)


@lru_cache(maxsize=1)
def official_percentiles():
    from .percentiles import approved
    return approved()[1]


def scored_position(tier, displayed, continuous):
    p, public, gap=official_percentiles()[tier].position(continuous)
    boundary='—'
    if gap:
        distance=f'{abs(gap):.3f}' if abs(gap)>=.0005 else '不足 0.001'
        boundary=f'{"低于下沿" if gap<0 else "高于上沿"} {distance} 分，公开 P{public:.1f}'
    return f'{displayed:.3f}',f'P{p:.1f}',boundary


def scored_overall(rows,epoch,*,pairs=None):
    from .bands import label
    from .percentiles import REFERENCE_ID
    from tools.ranking_scale import SCORE_VERSION,MANIFEST,TIER_LABELS,BAND_MARKER
    rows=list(rows)
    if not rows or [t for t,_,_,_ in rows]!=list(range(1,len(rows)+1)) or len(rows)>4:
        raise ValueError('Expected the contiguous published tiers for this review')
    lines=[BAND_MARKER,f'<!-- percentile_reference: {REFERENCE_ID} -->']
    if len(rows)<4:lines.append(f'<!-- published_tier_count: {len(rows)} -->')
    lines.extend([f'<!-- scale_version: {SCORE_VERSION} -->','## 综合评分',''])
    lines.extend(table(MANIFEST['percentile_table']['header'],
                       ((TIER_LABELS[t-1],label(t,continuous,(pairs or {}).get(t),provisional=epoch.startswith("private-")),*scored_position(t,displayed,continuous),why)
                        for t,displayed,continuous,why in rows)))
    if pairs:
        from .batch_review import Review,section
        checks={t:v for t,v in pairs.items() if isinstance(v,Review)}
        if checks:lines=[section(checks),"",*lines]
    return '\n'.join(lines)


def assemble(title,preamble,sections,epoch,generated):
    if not re.fullmatch(r'[A-Za-z0-9._-]+',epoch):raise ValueError('Invalid numeric edition marker')
    parts=['# '+title,f'<!-- strength_edition: {epoch} -->']
    if preamble:
        intro=current_editorial(Section('',preamble))
        if intro:parts.append(intro.body)
    pending=list(generated)
    if pending:parts.append(pending.pop(0))
    inserted=False
    for section in sections:
        if managed(section.title):
            if section.title not in TABLE_OF_CONTENTS and not inserted:
                parts.extend(pending);inserted=True
            continue
        if not inserted and ('设计' in section.title or '开放' in section.title):
            parts.extend(pending);inserted=True
        current=current_editorial(section)
        if current:parts.append('## '+current.title+'\n\n'+current.body)
    if not inserted:parts.extend(pending)
    from tools.update_readme_toc import add_or_update_toc
    return add_or_update_toc('\n\n'.join(p.strip() for p in parts if p.strip())+'\n')
