"""Keep numeric overall conclusions out of the inherited qualitative descriptions."""
from collections import Counter
from dataclasses import dataclass
from functools import cache
import hashlib
import json
from pathlib import Path
import re
import unicodedata

from ..editorial import Section, split_document

_HERE = Path(__file__).parent
_LINK = re.compile(r'\]\((?:[^()\r\n]|\([^()\r\n]*\))+\)')
_DASHES = str.maketrans(dict.fromkeys('−‐‑‒–—﹣', '-'))
_RANK = r'(?<![A-Za-z0-9&_])(?:S\+\+|EX|[SABCDE][+\-]?|F)(?![A-Za-z0-9&_+\-])'
_LETTER = re.compile(_RANK)
_PART = re.compile(r'DPR|削血|持续炮击|近距持续|远程爆发|设计质量|主题与能力|主题.{0,3}(?:为|是|给)|结构成熟度|缺口补足|受控.{0,4}档|条件(?:式)?\s*EX')
_HISTORY = re.compile(r'(?:史料|历史(?:档|对照|综合|总评|量尺)|当时的(?:榜|量尺)|社区.{0,8}(?:投票|均分)|(?:旧稿|旧评|旧版).{0,4}(?:曾|当时)(?:给|评|把))')
_EXPLICIT = re.compile(
    rf'(?:综合(?:档(?:位)?|强度|评价|评级|评分|仍|因此|从|拿到|进入|维持|给)?|'
    rf'完整角色(?:强度)?|这是功能完整的|总体(?:强度)?|整段(?:仍)?|四个\s*Tier|四阶)'
    rf'[^,，。！？;；:：\n]{{0,15}}?{_RANK}|'
    rf'{_RANK}\s*(?:级)?(?:的)?(?:综合(?:档|评|强度)|整体档位)|'
    rf'(?:故|所以|终局|高阶|整阶|无法|未能|不能|尚未|仍)(?:仍|只|不|还|未|没有)?'
    rf'(?:维持|取|给|评|定|停在|不到|不进|进入|升到|升至|跨过)\s*{_RANK}|'
    rf'不(?:到|进|足以升(?:到)?)\s*{_RANK}\s*(?:的原因|$)'
)
_SKIP = {
    '关键能力速览','带子职的职业概览',
    '冒险日','战斗能力','非战斗能力',
    '目录','综合评分','设计相关评分','分项评分','分项理由','DPR计算摘要','DPR计算差异',
    '分阶段子职排行榜','UA/合作方/第三方子职分阶段排行榜','路线对照','变体的实测分项','具名实测与适用条件',
}


def line_key(line):
    # Source link presentation can change without changing the meaning of a sentence.
    return hashlib.sha256(_LINK.sub(']',line.strip()).encode('utf8')).hexdigest()


@cache
def edits():
    return json.loads((_HERE/'prose-edits.json').read_bytes())


def revised_sections(identity, sections):
    """Apply each reviewed decision to exactly one piece of its attested source."""
    entries = {(p['section'],p['line']):p for p in edits().get(identity,())}
    if not entries:
        return sections
    seen = Counter()
    revised = []
    for section in sections:
        lines = []
        touched=False
        for line in section.body.split('\n'):
            k = section.title,line_key(line)
            if k in entries:
                touched=True
                seen[k]+=1
                edit = entries[k]
                if 'text' in edit:
                    line = edit['text']
                else:
                    for old,new in edit['edits']:
                        if line.count(old)!=1:
                            raise ValueError(('specific narrative source changed',identity,section.title,old))
                        line=line.replace(old,new)
            lines.append(line)
        if not touched:
            revised.append(section)
            continue
        body='\n'.join(lines).strip()
        if body:
            revised.append(Section(section.title,body))
    if set(seen)!=set(entries) or any(n!=1 for n in seen.values()):
        raise ValueError(('outdated or ambiguous narrative correction',identity,sorted(entries.keys()-seen.keys())))
    return revised


@dataclass(frozen=True)
class Finding:
    section: str
    kind: str
    text: str


def inspect_prose(text):
    """Block direct overall-grade assertions. Leave ambiguous uses for a human reader."""
    found = []
    for section in split_document(text)[2]:
        if section.title in _SKIP or section.title.startswith(('设计','DPR计算')):
            continue
        inside_fence=False
        for line in section.body.splitlines():
            if line.lstrip().startswith(('```','~~~')):
                inside_fence=not inside_fence
                continue
            if inside_fence or line.lstrip().startswith(('<!--','<summary','<details','</','| ---')):
                continue
            normal=unicodedata.normalize('NFKC',_LINK.sub(']',line)).translate(_DASHES).replace('`','').replace('**','')
            normal=normal.replace('B/P/S','物理伤害').replace('V/S/M','施法成分').replace('V/S','施法成分')
            for sentence in re.split(r'(?<=[。！？!?；;])',normal):
                if not _LETTER.search(sentence):
                    continue
                for clause in re.split(r'[,，。！？!?；;:：]',sentence):
                    if not _LETTER.search(clause):
                        continue
                    # A named partial measurement or time-qualified observation may
                    # occur beside an overall conclusion. Judge the clause itself.
                    explicit = bool(_EXPLICIT.search(clause))
                    whole = re.search(r'综合(?:评分|强度|评级|档|判|定)|(?:总体|整体)强度|完整角色的?总(?:评|档)',clause)
                    if _HISTORY.search(clause) or (_PART.search(clause) and not whole):
                        continue
                    if explicit:
                        found.append(Finding(section.title,'overall',clause.strip()))
                    elif re.search(r'级|线|档|评价|推到|站到|达到|进入|升到|仍是|不进|不到|维持|终局|高阶|强度',clause):
                        found.append(Finding(section.title,'check',clause.strip()))
    return tuple(found)


@cache
def retained():
    source=json.loads((_HERE/'prose-reviewed.json').read_bytes())
    from ..readable_prose import wording
    return {(identity,section,wording(clause)):why for identity,rows in source.items() for section,clause,why in rows}


def verify_prose(text, identity=None):
    """Return unresolved soft matches. Historical/DPR/functional uses never set an overall score."""
    findings=inspect_prose(text)
    bad=[f for f in findings if f.kind=='overall']
    if bad:
        raise ValueError(('handwritten overall grade', [(f.section,f.text) for f in bad]))
    return [f for f in findings if f.kind=='check' and (identity,f.section,f.text) not in retained()]


def audit_published():
    """Read-only scan of the publication roster, never an instruction to replace prose."""
    from ..storage import PUBLIC,ROOT
    manifest=json.loads((PUBLIC/'formal-publication.json').read_bytes())
    exceptions=retained()
    confirmed=[]; followup=[]; scoped=Counter()
    for identity,rel in manifest['verified_files'].items():
        for f in inspect_prose((ROOT/rel).read_text('utf8')):
            if f.kind=='overall':
                confirmed.append((identity,f.section,f.text))
            elif (why:=exceptions.get((identity,f.section,f.text))):
                scoped[why]+=1
            else:
                followup.append((identity,f.section,f.text))
    return {'edition':manifest['edition'],'reviews':len(manifest['verified_files']),
            'overall_assertions':confirmed,'needs_reading':followup,'retained_by_reason':dict(scoped)}


if __name__ == '__main__':
    report=audit_published()
    print(json.dumps(report,ensure_ascii=False,indent=2))
    if report['overall_assertions']:raise SystemExit(1)
