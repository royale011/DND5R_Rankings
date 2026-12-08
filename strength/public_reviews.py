"""Render the authorised public corpus from measured facets, rule identities and editorial records."""
from __future__ import annotations

from collections import defaultdict
from contextlib import ExitStack,closing
from pathlib import Path
from statistics import fmean
import hashlib
import json
import math
import os
from urllib.parse import quote

from .contracts import ENVIRONMENTS,LEVELS
from .editorial import assemble,overall
from .policy import Policy
from .report import GROUP_LABELS,LANES,display_name,grades,shown,stage_reason,table,task_contributions,term_label
from .scope import public_keys
from .scoring import Scores
from .storage import ROOT,atomic_bytes,checksum,read_only,write_json


def relative_file(target):
    path=Path(target)
    if path.is_absolute() or '..' in path.parts:raise ValueError(('unsafe review destination',target))
    if path.parts and path.parts[0].casefold()=='rankings':path=Path(*path.parts[1:])
    if path.suffix.lower()!='.md':raise ValueError(('not a review file',target))
    return path


def _feature_records(rules,subject):
    kind='classFeature' if subject.kind=='base' else 'subclassFeature'
    return list(rules.conn.execute('''SELECT DISTINCT g.level,r.name,r.id FROM feature_gate g JOIN resource r ON g.resource_id=r.id
        WHERE g.identity=? AND r.kind=? ORDER BY g.level,r.name,r.id''',(subject.identity_key,kind)))


def source_details(rules,subject,review_path):
    row=rules.conn.execute('SELECT r.file,r.pointer,r.page FROM career c JOIN resource r ON r.id=c.object_id '
                           'WHERE c.identity=?',(subject.identity_key,)).fetchone()
    if not row:return ''
    target=quote(os.path.relpath(Path(row['file']),Path(review_path).parent).replace('\\','/'),safe='/-._()')
    page=f"第 {row['page']} 页，" if row['page'] is not None else ''
    return f"印本按 {subject.source} 识别，{page}规则条目为 `{row['pointer']}`。[原始资料]({target})"


def evidence_notes(db,subject,review_path):
    if db is None:return []
    lines=[]
    for row in db.execute('SELECT * FROM note WHERE subject_key=? ORDER BY min_level,topic',(subject.identity_key,)):
        links=[]
        for name in json.loads(row['evidence_json']):
            href=quote(os.path.relpath(Path(name),Path(review_path).parent).replace('\\','/'),safe='/-._()')
            links.append('['+Path(name).name+']('+href+')')
        lines+=['### '+row['topic'],'',row['text']+' '+' '.join(links),'']
    return ['## 具名实测与适用条件','',*lines] if lines else []


def _parent(bank,subject):
    if subject.kind!='subclass':return None
    return next((s for s in bank.subjects.values() if s.shelf=='same' and s.kind=='base' and s.class_name==subject.class_name),None)


def _related(bank,stages,results,pairs):
    from .formal_measures import percent_position
    key=stages[0].subject
    peers=[s for s in bank.subjects.values() if s.identity_key==key.identity_key and s.key!=key.key]
    if not peers:return []
    lines=[]
    for peer in peers:
        route='战士 2 级爆发变体' if peer.shelf=='Fighter2_turret' else '开放关联出版物' if peer.shelf=='related' else peer.shelf
        lines+=['### '+route,'',*table(('阶段','主线档位、分数与官方同阶 P','该路线档位、分数与官方同阶 P'),
                        ((f'T{r.tier}',percent_position(r.tier,r.primary,pair=pairs.get((r.subject.key,r.tier))),percent_position(r.tier,results[peer.key,r.tier].primary,pair=pairs.get((peer.key,r.tier)))) for r in stages)),'']
    return lines


def _draft(bank,results,subject,doc,ed,additions,note,facets,rules,labels,epoch,comments,boards,days,source_links):
    from .formal_assessments import evidence_links,prepare
    from .editorial import scored_overall
    from .formal_measures import contributions,field_section,numerical_reason
    from tools.update_readme_toc import add_or_update_toc
    rel=relative_file(doc['path']);stage_rows=[results[subject.key,t] for t in range(1,5) if (subject.key,t) in results]
    stages=[r.tier for r in stage_rows]
    if set(note['tiers'])!={str(t) for t in stages}:raise ValueError(('author assessment tier scope',subject.key,stages))
    parent=_parent(bank,subject)
    if subject.kind=='subclass' and not parent:raise ValueError(('missing same-chassis comparison',subject.key))
    context=evidence_links(source_links.sources(note['sources']),doc['path'])
    sections,design=prepare(doc,ed,additions,note)
    blocks=['# '+(doc['title'] or display_name(subject)),f'<!-- strength_edition: {epoch} -->',
            '## 定位与规则依据',note['overview']]
    if parent is not None:
        link=boards.link(parent.key,Path(doc['path']))
        blocks.append('本职底盘见'+link+'。下文按同环境的完整角色比较。')
    intro=source_details(rules,subject,doc['path']) if subject.kind!='build' else ''
    if intro:blocks.append(intro)
    if context:blocks.append('本篇核对的资料见 '+context+'。')
    from .reader_guides import capability_section, CLASS_TITLE
    blocks.append(capability_section(note,stage_rows))
    if subject.kind=='base' and boards.classes[subject.class_name]:
        blocks.append(f'选定子职后的表现另见[职业概览](#{CLASS_TITLE})，本职成绩仍作为子职增量的对照。')
    authored=[];questions=[]
    for s in sections:
        dest=questions if '开放改进' in s.title or '改进问题' in s.title else authored
        dest.append('## '+s.title+'\n\n'+s.body)
    blocks.extend(authored)
    damage=facets.damage_block(subject,stages,parent).replace('### 具名 EX 见证','#### 具名 EX 见证').replace('## DPR计算','### DPR计算',1)
    blocks.extend(['## 冒险日',days.render(stage_rows,parent,doc['path']),
                   '<a id="分项评分"></a>\n\n## 战斗能力',damage,
                   facets.function_block(subject,stages,parent,combat=True,heading='### 生存、控制与团队配合'),
                   field_section(bank,stage_rows,parent,combat=True),'## 非战斗能力',
                   facets.function_block(subject,stages,parent,combat=False,heading='### 探索、交涉与冒险准备'),
                   field_section(bank,stage_rows,parent,combat=False),contributions(bank,stage_rows)])
    related=_related(bank,stage_rows,results,boards.pairs)
    if related:blocks.append('## 路线对照\n\n'+'\n'.join(related))
    if subject.kind=='build':
        for s in bank.subjects.values():
            if s.identity_key!=subject.identity_key or s.key==subject.key:continue
            blocks.append('## 变体的实测分项\n\n'+('以下只对应战士 2 级爆发变体，与正文的主路线分开读取。\n\n' if s.shelf=='Fighter2_turret' else '')+facets.damage_block(s,stages).replace('## DPR计算摘要','### 六项伤害',1)+'\n\n'+
                          facets.function_block(s,stages,combat=True,heading='### 生存、控制与团队配合')+'\n\n'+
                          facets.function_block(s,stages,combat=False,heading='### 非战斗能力'))
    extras=evidence_notes(comments,subject,doc['path'])
    if extras:blocks.append('\n'.join(extras))
    rows=[]
    for r in stage_rows:
        peer=results[parent.key,r.tier] if parent else None
        why=note['tiers'][str(r.tier)].strip()+' '+numerical_reason(bank,r,labels,peer)
        rows.append((r.tier,r.primary.displayed_score,r.primary.continuous,why))
    from .independent import profile
    blocks.append(profile(bank,stage_rows,days))
    blocks.extend([scored_overall(rows,epoch,pairs={r.tier:boards.pairs.get((subject.key,r.tier)) for r in stage_rows}),'## '+design.title+'\n\n'+design.body])
    if not questions:raise ValueError(('missing open improvement question or supported retention decision',subject.key))
    blocks.extend(questions)
    if subject.kind=='base':blocks.append(boards.class_block(subject))
    return rel,add_or_update_toc('\n\n'.join(b.strip() for b in blocks if b.strip())+'\n')


def render(folder,*,output=None,subjects=None,bands='current',collect_errors=False):
    from .formal_assessments import notes as load_notes
    from .formal_measures import Facets
    from .reviews.source_links import PublicationLinks
    from .reviews.adventure_days import DayTables
    from .boards import Boards
    from . import build_careers
    from .resources import Catalog
    from .editorial import scored_position
    from tools.ranking_scale import parse_overall_review_text
    from tools.audit_design_scores import parse_design_review_text
    folder=Path(folder);output=Path(output or ROOT/'Rankings').resolve()
    live=output==(ROOT/'Rankings').resolve()
    manifest=json.loads((folder/'release.json').read_bytes());epoch=manifest['version']
    if manifest['verification'].get('kind')!='class-and-subclass-strength' or not manifest['verification']['complete']:
        raise ValueError('Formal reviews require a signed and complete class edition')
    matrix=Scores(folder);results=matrix.evaluate();scope=public_keys(folder);bank_build,builds=build_careers.load(folder)
    banks=[(matrix,results),(bank_build,builds)];editorial=load_notes()
    roster={s.identity_key:(s,b,rs) for b,rs in banks for s in b.subjects.values()
            if s.shelf=='same' and (s.kind=='build' or s.identity_key in scope)}
    wanted=set(roster) if subjects is None else set(subjects)
    if wanted-roster.keys():raise ValueError(('unpublished review identity',sorted(wanted-roster.keys())))
    if (not collect_errors and wanted-editorial.keys()) or editorial.keys()-roster.keys():
        raise ValueError(('formal notes do not cover the requested editions',sorted(wanted-editorial.keys()),sorted(editorial.keys()-roster.keys())))
    last=ROOT/'data/strength/formal-review-files.json' if live else output/'.formal-review-files.json'
    previous=json.loads(last.read_bytes()) if last.is_file() else {}
    source_links=PublicationLinks.from_release(folder)
    completed=[];changed=0;errors={}
    with ExitStack() as stack:
        ed=stack.enter_context(closing(read_only(folder/'review-index.sqlite3')))
        additions=stack.enter_context(closing(read_only(folder/'design-edits.sqlite3')))
        rules=stack.enter_context(Catalog(folder));facets=Facets(folder);stack.callback(facets.close)
        comments=stack.enter_context(closing(read_only(folder/'explanations.sqlite3')))
        boards=Boards(folder,matrix,results,grades(bands),build_data=(bank_build,builds),assessments=editorial)
        descriptions={}
        day_tables={}
        for b,rs in banks:
            with closing(read_only(b.path)) as db:descriptions[b]=dict(db.execute('SELECT term_id,label FROM term_description'))
            day_tables[b]=DayTables(b,rs,rules,descriptions[b])
        for key in sorted(wanted):
            try:
                subject,b,stage_results=roster[key];doc=boards.docs[key];note=editorial[key]
                rel,text=_draft(b,stage_results,subject,doc,ed,additions,note,facets,rules,descriptions[b],epoch,comments,boards,day_tables[b],source_links)
                text=source_links.render(doc['path'],text)
                # The public Git manuscripts use LF, including embedded paragraphs from earlier Windows drafts.
                text=text.replace('\r\n','\n')
                path=(output/rel).resolve()
                if not path.is_relative_to(output):raise ValueError(('review outside destination',path))
                actual=parse_overall_review_text(text,path);parse_design_review_text(text,path)
                for t,row in enumerate(actual.rows,1):
                    end=stage_results[subject.key,t].primary
                    expected=scored_position(t,end.displayed_score,end.continuous)
                    if row.band_label!=boards.grade(stage_results[subject.key,t]) or (f'{row.score:.3f}',f'P{row.percentile:.1f}',row.boundary)!=expected:raise ValueError(('mismatched tier',key,t))
                name=rel.as_posix();data=text.encode('utf8');sig=hashlib.sha256(data).hexdigest()
                prior=checksum(path) if path.is_file() else None
                if live and prior not in {None,sig,doc['original_sha256'],previous.get(name)}:
                    raise ValueError(('author changed this review after its source capture',name))
                if prior!=sig:atomic_bytes(path,data);changed+=1
                previous[name]=sig;completed.append(key)
            except (KeyError,ValueError,OSError) as e:
                if not collect_errors:
                    if completed:write_json(last,previous)
                    raise
                errors[key]=str(e)
    if completed:write_json(last,previous)
    return {'eligible_reviews':len(wanted),'completed':completed,'written':changed,'errors':errors,'edition':epoch,'out':str(output)}
