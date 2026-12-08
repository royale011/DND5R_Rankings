"""Verify the installed public reviews against the numerical edition before releasing their boards."""
from __future__ import annotations
from collections import Counter
from contextlib import closing
from pathlib import Path
from urllib.parse import unquote,urlsplit
import json
import re

from .. import build_careers
from ..editorial import scored_position
from ..formal_assessments import notes
from ..formal_measures import minimum_folder
from ..percentiles import REFERENCE_ID
from ..scope import public_keys
from ..scoring import Scores
from ..storage import PUBLIC,ROOT,atomic_bytes,checksum,read_only,write_json
from tools.audit_design_scores import ACTIVE_DESIGN_RUBRIC_VERSION,parse_design_review_text
from tools.ranking_scale import BAND_MARKER,BAND_VERSION,SCORE_VERSION,parse_overall_review_text
from tools.rebuild_official_review_checklist import REVIEW_SUCCESSIONS


def check_retirements(root, identities, registered):
    """A removed printing may not survive as a score, a registered manuscript, or a loose review."""
    for old,(successor,rel) in REVIEW_SUCCESSIONS.items():
        if old in identities:raise ValueError(('predecessor in the current population',old,successor))
        if rel and (rel in registered or (root/rel).exists()):
            raise ValueError(('retired review still registered or on disk',rel,successor))


def links(path,text):
    missing=[]
    for target in re.findall(r'\]\((<[^>]+>|(?:[^()\r\n]|\([^()\r\n]*\))+)\)',text):
        value=unquote(target.strip('<>')).split('#')[0]
        if not value or urlsplit(value).scheme:continue
        item=(path.parent/value).resolve()
        if not item.is_relative_to(ROOT) or not item.exists():missing.append(target)
    return missing


def verify(*,write=False):
    from . import day_checks
    from .source_links import PublicationLinks
    from .prose_checks import verify_prose
    from ..boards import Boards
    from ..report import grades
    from tools.update_readme_toc import add_or_update_toc
    from .design_guide import sync as check_design_guide
    check_design_guide(check=True)
    folder=minimum_folder();edition=json.loads((folder/'release.json').read_bytes())['version'];authors=notes()
    main=Scores(folder);main_scores=main.evaluate();build,build_scores=build_careers.load(folder)
    boards=Boards(folder,main,main_scores,grades('current'),build_data=(build,build_scores),assessments=authors)
    if not boards.pairs or set(boards.stages)-boards.pairs.keys():
        raise ValueError("Incomplete default paired observations for the published reviews")
    registry=json.loads((PUBLIC/'formal-review-files.json').read_bytes())
    expected=set(boards.all_results);passed=[];errors={};broken={};phasetotal=0;alternates=0
    cards=day_checks.card_names()
    day_values={bank:day_checks.read_levels(bank,results,expected) for bank,results in ((main,main_scores),(build,build_scores))}
    from ..independent import inputs, votes_by_stage, profile_section, TITLE
    from ..batch_review import section as review_section, TITLE as REVIEW_TITLE, VERSION as REVIEW_VERSION, counts
    witness_data={m:votes_by_stage(m) for m in day_values}
    checked_days=Counter();source_check=PublicationLinks.from_release(folder);checked_sources=Counter();prose_followups={}
    from ..formal_measures import percent_position
    from ..report import table
    other={}
    for m,all_stages in ((main,main_scores),(build,build_scores)):
        for s in m.subjects.values():
            if s.shelf!='same' and s.identity_key in expected:
                other.setdefault(s.identity_key,[]).append((s,all_stages))
    check_retirements(ROOT, expected, {'Rankings/'+rel for rel in registry})
    for k in sorted(expected):
        rel=boards.named[k];path=ROOT/rel
        try:
            body=path.read_text('utf8');subject=boards.all_results[k];record=authors[k]
            if registry.get(Path(*rel.parts[1:]).as_posix())!=checksum(path):raise ValueError('formal file fingerprint')
            if f'<!-- strength_edition: {edition} -->' not in body:raise ValueError('strength edition')
            checked_sources.update(source_check.verify(rel,body,k,record['sources']))
            if ambiguous:=verify_prose(body,identity=k):
                prose_followups[k]=[{'section':f.section,'text':f.text} for f in ambiguous]
            review=parse_overall_review_text(body,path);design=parse_design_review_text(body,path)
            if body.count(BAND_MARKER)!=1 or review.version!=SCORE_VERSION or review.percentile_reference!=REFERENCE_ID or any(r.rank is None for r in review.rows):
                raise ValueError("Current reviews require band, score and official percentile")
            if design.version!=ACTIVE_DESIGN_RUBRIC_VERSION or len(design.axis_rows)!=5:raise ValueError('five design axes')
            stages=[boards.stages[k,t] for t in range(1,5) if (k,t) in boards.stages]
            from ..reader_guides import capability_section, CAPABILITY_TITLE
            if body.count('## '+CAPABILITY_TITLE+'\n')!=1 or capability_section(record,stages) not in body:
                raise ValueError('Missing or altered source-backed capability guide')
            if len(review.rows)!=len(stages) or len(stages)!=len(record['tiers']):raise ValueError('printed tiers')
            for r,scored in zip(stages,review.rows,strict=True):
                triplet=scored_position(r.tier,r.primary.displayed_score,r.primary.continuous)
                reason=record['tiers'][str(r.tier)].strip().replace('|','／').replace('\n',' ')
                if scored.band_label!=boards.grade(r) or (f'{scored.score:.3f}',f'P{scored.percentile:.1f}',scored.boundary)!=triplet or reason not in scored.reason:
                    raise ValueError(('score, percentile or individual tier interpretation',r.tier))
            for peer,measured in other.get(k,[]):
                for r in stages:
                    cells=[f'T{r.tier}',boards.cell(r),boards.cell(measured[peer.key,r.tier])]
                    if table(('tier','main','alternate'),[cells])[-1] not in body:raise ValueError(('missing alternate book or named progression',peer.key,r.tier))
                    alternates+=1
            m=boards.source[k][0]
            evidence=profile_section(inputs(r,m.curves[r.tier],witness_data[m],
                      day_values[m][k,r.tier,r.primary.environment].average) for r in stages)
            if body.count(TITLE)!=1 or evidence not in body:
                raise ValueError("Mismatch in independent witnesses or day sensitivity against level records")
            review_block=review_section({r.tier:boards.pairs[k,r.tier]for r in stages})
            if body.count(REVIEW_TITLE)!=1 or review_block not in body:
                raise ValueError("Missing or incorrect fixed and same-batch comparison")
            daily=day_checks.check_tables(body,stages,other.get(k,()),day_values[boards.source[k][0]],cards)
            if record['overview'] not in body or '## 分项理由' not in body or '开放改进问题' not in body:
                raise ValueError('missing individual judgement or measured contributions')
            if add_or_update_toc(body)!=body:raise ValueError('table of contents is stale')
            if missing:=links(path,body):broken[k]=missing
            passed.append(k);phasetotal+=len(stages);checked_days.update(daily)
        except (OSError,KeyError,ValueError) as e:errors[k]=str(e)
    report={'complete':not errors and not broken and len(passed)==len(expected),'edition':edition,'reference':REFERENCE_ID,
            'roster':len(expected),'individually_verified':len(passed),'stage_scores':phasetotal,'alternate_shelf_stages':alternates,'errors':errors,'missing_links':broken,
            'roles':dict(Counter(boards.all_results[k].kind for k in passed)),'adventure_days':dict(checked_days),
            'verified_files':{k:boards.named[k].as_posix() for k in passed}}
    report['publication_links']=dict(checked_sources)
    report['score_format']=SCORE_VERSION
    report['band_policy']=BAND_VERSION
    report['batch_review']=dict(version=REVIEW_VERSION,counts=counts(boards.pairs[k]for k in boards.stages))
    report['independent_and_sensitivity_stages']=phasetotal
    report['capability_guides']={'reviews':len(passed),'stages':phasetotal}
    report['prose_for_review']=prose_followups
    if write:
        where=PUBLIC/'formal-publication.json' if report['complete'] else ROOT/'tmp/strength-vectors/formal-review-current/publication-pending.json'
        write_json(where,report)
    return report,boards


def write_checklist(report=None,boards=None):
    from tools.rebuild_official_review_checklist import Row,BuildRow,render,load_source_dates,sort_rows
    if report is None or boards is None:report,boards=verify()
    if not report['complete']:raise ValueError('verify every current review before closing the checklist')
    path=ROOT/'official-review-checklist.md';dates=load_source_dates()
    entries=[];builds=[]
    for k,s in boards.all_results.items():
        target=boards.named[k];book=s.source;link=f'[{target.name}]({target.as_posix().replace(" ","%20")})'
        note=f'{link}。已核当版源文、分项、不可替代性、场景敏感性、综合档位、固定及同批复核、综合分与官方同阶 P。'
        if s.kind=='build':builds.append(BuildRow('- [x]',target.name,s.zh,note,SCORE_VERSION));continue
        en=s.en if s.kind=='base' else s.class_name+' - '+s.en
        if k.startswith('Wizard/Theurgy/'):
            en='Wizard - Theurgy - '+s.en.split('—')[-1].strip();book=s.source+' + '+k.rsplit('/',1)[1]
        if k.startswith('Blood Hunter/Order of the Profane Soul/') or '/Order of the Profane Soul/' in k:
            en+=' - '+k.rsplit('/',1)[1]
        entries.append(Row('- [x]',en,s.zh,book,note,SCORE_VERSION))
    if len({(r.name_en,r.source) for r in entries})!=len(entries):raise ValueError('ambiguous checklist publication rows')
    text=render(sort_rows(entries,dates),sorted(builds,key=lambda b:b.file_name),dates)
    atomic_bytes(path,text.encode('utf8'))
    return len(entries)+len(builds)


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--record',action='store_true');p.add_argument('--checklist',action='store_true');p.add_argument('--boards',action='store_true');a=p.parse_args()
    result,cohort=verify(write=a.record)
    if a.boards and result['complete']:
        from .board_checks import verify as verify_boards
        result['boards']=verify_boards(cohort)
        if a.record:write_json(PUBLIC/'formal-publication.json',result)
    if a.checklist:print('checklist',write_checklist(result,cohort))
    print(json.dumps({k:(list(v.items())[:12] if k in ('errors','missing_links') else v) for k,v in result.items() if k!='verified_files'},ensure_ascii=False))
    if not result['complete']:raise SystemExit(1)
