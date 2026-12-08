"""Source-qualified author notes for the current publication, independent of score projection."""
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote
import json
import os

from .editorial import Section, current_editorial
from .manuscript import source_list
from .report import table
from .reviews.index import AXES
from .storage import ROOT

FOLDER=Path(__file__).with_name('reviews')/'formal-notes'


def notes():
    result={}
    for path in sorted(FOLDER.rglob('*.json')):
        for row in json.loads(path.read_bytes()):
            key=row['identity']
            if key in result:raise ValueError(('two current assessments',key))
            if not row.get('sources') or not row.get('overview') or not row.get('tiers'):
                raise ValueError(('incomplete individual assessment',key,path))
            result[key]=row
    return result


@lru_cache(maxsize=12)
def source_json(path):
    return json.loads(path.read_bytes())


def evidence_links(sources, manuscript):
    grouped={}
    for source in dict.fromkeys(sources):
        filename,_,pointer=source.partition('#')
        target=(ROOT/filename).resolve()
        if not target.is_relative_to(ROOT) or 'homebrews' in target.relative_to(ROOT).parts or not target.is_file():
            raise ValueError(('unavailable public rule evidence',source))
        if target.suffix=='.json' and pointer.startswith('/'):
            node=source_json(target)
            for word in pointer[1:].split('/'):
                word=word.replace('~1','/').replace('~0','~')
                node=node[int(word)] if isinstance(node,list) else node[word]
        dest=quote(os.path.relpath(target,ROOT/Path(manuscript).parent).replace('\\','/'),safe='/-._()')
        grouped.setdefault((target.name,dest),[]).append(pointer)
    links=[]
    for (name,dest),pointers in grouped.items():
        cited=[p for p in pointers if p]
        label=name+(f'（{len(cited)} 处条目）' if len(cited)>1 else '')
        if len(cited)==1 and not cited[0].startswith('/'):dest+='#'+quote(cited[0],safe='/-._')
        links.append('['+label+']('+dest+')')
    return ' · '.join(links)


def prepare(doc,index,edits,note):
    from tools.audit_design_scores import ACTIVE_DESIGN_RUBRIC_VERSION,validate_design_rank
    k=doc['identity']; sections=[];removed=set(note.get('omit_sections',()))
    new_sections={s['title']:s['body'] for s in note.get('sections',())}
    design={}
    if not doc['shared_source']:
        for r in index.execute('SELECT * FROM design WHERE identity=? AND grade IS NOT NULL AND length(rationale)>0',(k,)):
            design[r['axis']]=r['grade'],r['rationale']
        for r in index.execute('SELECT title,body,section_kind FROM section WHERE identity=? ORDER BY ordinal',(k,)):
            if r['section_kind'] in ('navigation','historical_strength','historical_measurement','design') or r['title'] in removed:
                continue
            if r['title'] in new_sections:
                sections.append(Section(r['title'],new_sections.pop(r['title'])))
                continue
            s=current_editorial(Section(r['title'],r['body'].strip()))
            if s:sections.append(s)
    extra_sources=[]
    if edits:
        for r in edits.execute('SELECT * FROM design_addition WHERE identity=?',(k,)):
            design[r['axis']]=r['grade'],r['rationale']
            extra_sources.extend(json.loads(r['source_ids']))
        for r in edits.execute('SELECT * FROM commentary WHERE identity=? ORDER BY section_kind',(k,)):
            if r['section_kind'] in removed or r['section_kind'] in new_sections:continue
            links=source_list(json.loads(r['source_ids']),edits,Path(doc['path']))
            sections.append(Section(r['section_kind'],r['body']+' '+links))
    for title,body in new_sections.items():sections.append(Section(title,body))
    if note.get('question'):
        sections=[s for s in sections if s.title!='开放改进问题']
        sections.append(Section('开放改进问题',note['question']))
    for axis,item in note.get('design',{}).items():
        if axis not in AXES:raise ValueError(('unknown design axis',k,axis))
        design[axis]=item['grade'],item['reason']
    if set(design)!=set(AXES):raise ValueError(('missing independent design axis',k,sorted(set(AXES)-design.keys())))
    rows=[]
    for axis in AXES:
        grade,reason=design[axis];grade=grade.strip().replace('−','-').replace('－','-')
        validate_design_rank(ACTIVE_DESIGN_RUBRIC_VERSION,grade)
        if not reason.strip():raise ValueError(('empty design reasoning',k,axis))
        rows.append((axis,grade,reason))
    content=[f'<!-- design_rubric_version: {ACTIVE_DESIGN_RUBRIC_VERSION} -->','',*table(('项目','评分','具体理由'),rows)]
    if extra_sources:content+=['',source_list(dict.fromkeys(extra_sources),edits,Path(doc['path']))]
    from .reviews.prose_checks import revised_sections
    from .readable_prose import wording
    return [Section(s.title,wording(s.body)) for s in revised_sections(k,sections)], Section('设计相关评分',wording('\n'.join(content)))
