"""Publish reviewable CSV scores, independent of both the Markdown manuscripts and band fitting."""
from __future__ import annotations

from collections import defaultdict
import csv
import hashlib
import io
import json
from math import isfinite
from pathlib import Path

from .contracts import LEVELS
from .report import CORE, ENV_LABELS
from .percentiles import REFERENCE_ID, displayed_position
from .scope import public_keys
from .batch_review import EXTRA_FIELDS, VERSION as REVIEW_VERSION, POLICY as REVIEW_POLICY, columns, counts as review_counts
from .bands import ORDER, band, display, label, order_key
from tools.ranking_scale import BAND_VERSION,SCORE_VERSION
from .scoring import Scores
from .storage import atomic_bytes, checksum, write_json


def csv_bytes(header, rows):
    stream=io.StringIO(newline='')
    writer=csv.writer(stream,lineterminator='\r\n')
    writer.writerow(header)
    writer.writerows(rows)
    return stream.getvalue().encode('utf-8-sig')


def public(folder, output):
    """Emit the primary shelf once per printed career. Secondary settings and shelves remain inspectable."""
    from .repeatability import reviews as pairs
    paired=pairs(folder)
    matrix=Scores(folder)
    all_results=matrix.evaluate()
    scope=public_keys(folder)
    visible={s.key:s for s in matrix.subjects.values() if s.shelf=='same' and s.identity_key in scope}
    if {s.identity_key for s in visible.values()}!=scope:
        raise ValueError(('The numeric population does not match its publication roster', sorted(scope-set(visible))))
    intervals={k:[t for t,(a,_) in enumerate(LEVELS,1) if a<=s.level_limit] for k,s in visible.items()}
    with (folder/'public-scope.csv').open(encoding='utf-8-sig',newline='') as stream:
        docs={r['identity']:r for r in csv.DictReader(stream)}
    papers={'收录范围.csv':(folder/'public-scope.csv').read_bytes()}
    base=sorted((s for s in visible.values() if s.kind=='base'),key=lambda s:(s.key not in CORE,s.en.casefold(),s.key))
    if {s.key for s in base if s.key in CORE} != set(CORE):
        raise ValueError('Incomplete core class roster')
    header=['本职类别','中文名','英文名','身份','出版来源','截止等级','采用环境']
    for t in range(1,5):
        header.extend([f'T{t}综合档位',f'T{t}综合分',f'T{t}官方同阶 P'])
    rows=[]
    for s in base:
        key=s.key
        line=['官方基础职业' if key in CORE else '扩展本职或协力者',s.zh,s.en,key,s.source,s.level_limit,
              ENV_LABELS[all_results[key,1].primary.environment]]
        for t in range(1,5):
            if t not in intervals[key]:
                line.extend(['','',''])
                continue
            result=all_results[key,t].primary
            line.extend([display(all_results[key,t],paired),f'{result.displayed_score:.3f}',displayed_position(t,result.continuous)])
        rows.append(line)
    papers['本职.csv']=csv_bytes(header,rows)
    ordered_tiers={}
    for t in range(1,5):
        eligible=[all_results[key,t] for key,s in visible.items() if s.kind=='subclass' and t in intervals[key]]
        order=sorted(eligible,key=order_key)
        ordered_tiers[f'T{t}']=len(order)
        headers=['综合档位','本职','中文名','英文名','身份','出版来源','收录类型','截止等级','采用环境',
                 '综合分','官方同阶 P','未舍入综合分','混合队席位净增pp','诗人队席位净增pp','另一环境综合档位','另一环境综合分','另一环境官方同阶 P',*EXTRA_FIELDS]
        data=[]
        for r in order:
            s=r.subject;primary=r.primary;alt=r.alternate
            data.append([display(r,paired),s.class_name,s.zh,s.en,s.key,s.source,s.category,s.level_limit,ENV_LABELS[primary.environment],
                         f'{primary.displayed_score:.3f}',displayed_position(t,primary.continuous),repr(primary.continuous),
                         *map(repr,primary.party_pp),band(t,alt.continuous),f'{alt.displayed_score:.3f}',displayed_position(t,alt.continuous),*columns(paired.get((s.key,t)))])
        papers[f'T{t}-子职.csv']=csv_bytes(headers,data)
    counts=[]
    for t in range(1,5):
        at_tier=[all_results[k,t] for k in visible if t in intervals[k]]
        for lo in range(65,-1,-5):
            group=[r for r in at_tier if lo<=r.primary.continuous and (lo==65 or r.primary.continuous<lo+5)]
            base_count=sum(r.subject.kind=='base' for r in group)
            scores=[r.primary.continuous for r in group]
            counts.append((t,lo,lo+5,'含' if lo==65 else '不含',
                           base_count,len(group)-base_count,len(group),repr(min(scores)) if scores else '',repr(max(scores)) if scores else ''))
    papers['现行分段分布.csv']=csv_bytes(('Tier','下界（含）','上界','上界是否含','本职数','子职数','合计','最低实分','最高实分'),counts)
    distribution=[]
    for t in range(1,5):
        for mark in reversed(ORDER):
            group=[all_results[k,t] for k in visible if t in intervals[k] and band(t,all_results[k,t].primary.continuous)==mark]
            bases=sum(r.subject.kind=='base' for r in group)
            matched=[paired[r.subject.key,t] for r in group if (r.subject.key,t) in paired]
            distribution.append((t,mark,bases,len(group)-bases,len(group),*review_counts(matched).values(),len(group)-len(matched)))
    papers['综合档位分布.csv']=csv_bytes(('Tier','综合档位','本职数','子职数','合计',*REVIEW_POLICY['categories'],'未复核'),distribution)
    detail=[]
    from .independent import votes_by_stage, witness
    evidence=votes_by_stage(matrix)
    for (_,t),r in sorted(all_results.items()):
        s=r.subject
        if s.identity_key not in scope:continue
        if not all(isfinite(x) for end in (r.primary,r.alternate) for x in (end.continuous,end.net_pp,end.cap_start)):
            raise ValueError(('Nonfinite score',s.key,t))
        for order,end in (('采用',r.primary),('对照',r.alternate)):
            detail.append([s.identity_key,s.key,s.kind,s.source,docs[s.identity_key].get('authority',''),s.shelf,
                           t,r.levels,order,ENV_LABELS[end.environment],display(r,paired) if order=="采用" else band(t,end.continuous),f'{end.displayed_score:.3f}',displayed_position(t,end.continuous),
                           repr(end.continuous),repr(end.straight),witness(evidence[s.id,t,end.environment],r.levels),repr(end.net_pp),*map(repr,end.party_pp),
                           *(repr(end.contributions[k]) for k in ('days','damage','field','control')),*columns(paired.get((s.key,t)) if order=='采用' else None)])
    papers['全部阶段与环境.csv']=csv_bytes(
        ['身份','书目版本身份','类型','来源','准入依据','书目','Tier','阶段实测等级数','主副版本','环境','综合档位','综合分','官方同阶 P','未舍入综合分',
         '线性换算分','不可替代性证据','两队净增pp','混合队pp','诗人队pp','冒险日贡献pp','伤害贡献pp','岗位贡献pp','受控题贡献pp',*EXTRA_FIELDS],detail)
    from .influence import SOURCE,outputs as influence_outputs
    papers.update(influence_outputs(papers[SOURCE],folder.name))
    return _write(Path(output),papers,{'subjects':len(visible),'base_classes':len(base),'subclasses':len(visible)-len(base),
                                      'published_primary_stages':sum(map(len,intervals.values())),'tier_subclasses':ordered_tiers,
                                      'detailed_environment_rows':len(detail),'score_basis_sha256':checksum(matrix.path),
                                      'scope_sha256':checksum(folder/'public-scope.csv'),'overall_scale':SCORE_VERSION,'band_policy':BAND_VERSION,'batch_review':REVIEW_VERSION,
                                      'percentile_reference':REFERENCE_ID,
                                      'edition':json.loads((folder/'release.json').read_text('utf8'))['version'] if (folder/'release.json').exists() else 'staging'})


def private(folder,output):
    from .changes import Scenario
    from .formal_private import private_path
    from .private_scenarios import numeric
    from .private_edition import selected
    from .private_repeatability import reviews as private_pairs
    folder=private_path(folder)
    active,_,edition=selected(folder)
    values=numeric(folder,Scenario.from_dict({}))
    paired=private_pairs(folder)
    bins=defaultdict(list)
    for v in values:bins[v['scope']].append(v)
    papers={}
    headers=['作品','本职','稿本身份','Tier','综合档位','综合分','官方同阶 P','未舍入综合分','两队净增pp','混合队pp','诗人队pp','A 批重算分','B 批重算分','A 批档位','B 批档位',*EXTRA_FIELDS]
    naming=folder/'export-names.json'
    filenames=json.loads(naming.read_bytes()) if naming.is_file() else {'现行':'现行作品.csv','历史':'历史稿.csv'}
    if set(filenames)!={'现行','历史'} or len(set(filenames.values()))!=2:
        raise ValueError('The private report needs one distinct file name for each manuscript cohort')
    def extra(r):
        review=paired.get((r['key'],r['tier']))
        if not review:return ('','','','',*columns(None))
        return (*review.scores,*review.fixed,*columns(review))
    for scope,filename in filenames.items():
        if '/' in filename or '\\' in filename or Path(filename).name!=filename or not filename.endswith('.csv'):
            raise ValueError('Invalid private report filename')
        ordered=sorted(bins[scope],key=lambda r:(r['tier'],-r['continuous'],r['key']))
        papers[filename]=csv_bytes(headers,((r['label'],r['class_name'],r['key'],r['tier'],label(r['tier'],r['continuous'],paired.get((r['key'],r['tier'])),provisional=True),f"{r['score']:.3f}",displayed_position(r['tier'],r['continuous']),
                                             repr(r['continuous']),repr(r['net_pp']),*map(repr,r['teams']),*extra(r)) for r in ordered))
    pointer=folder/'private-current.json'
    updates=json.loads(pointer.read_bytes()).get('source_revisions',{}) if pointer.is_file() else {}
    return _write(private_path(output),papers,{'edition':edition,'overall_scale':SCORE_VERSION,'band_policy':BAND_VERSION,'batch_review':REVIEW_VERSION,'published_primary_stages':len(values),'source_revisions':updates,
                                               'comparison_source':('同一私有试验的准备卡、替补与同职对照；判据证据单列' if edition=='private-vectors-v1'
                                                                    else '当前本职锚点与同条件配对增量；不可替代性证据单列'),
                                               'paired_confirmation_sha256':checksum(folder/'private-repeatability.json') if paired else None,
                                               'percentile_reference':REFERENCE_ID,
                                               'score_basis_sha256':checksum(active)})


def _write(out,papers,meta):
    out.mkdir(parents=True,exist_ok=True)
    receipts={}
    for name,data in papers.items():
        file=out/name
        if not file.is_file() or file.read_bytes()!=data:atomic_bytes(file,data)
        receipts[name]=hashlib.sha256(data).hexdigest()
    write_json(out/'scores-manifest.json',{**meta,'files':receipts})
    return {**meta,'output':str(out),'files':len(papers)}
