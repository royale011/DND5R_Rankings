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
from .scale import DisplayBands
from .scope import public_keys
from .scoring import Scores
from .storage import atomic_bytes, checksum, write_json


def csv_bytes(header, rows):
    stream=io.StringIO(newline='')
    writer=csv.writer(stream,lineterminator='\r\n')
    writer.writerow(header)
    writer.writerows(rows)
    return stream.getvalue().encode('utf-8-sig')


def segments(bands):
    return [{'label':label,'from_inclusive':i*bands.width,'to':(i+1)*bands.width,
             'upper_inclusive':i==len(bands.ascending)-1}
            for i,label in enumerate(bands.ascending)]


def public(folder, output):
    """Emit the primary shelf once per printed career. Secondary settings and shelves remain inspectable."""
    matrix=Scores(folder)
    all_results=matrix.evaluate()
    scope=public_keys(folder)
    visible={s.key:s for s in matrix.subjects.values() if s.shelf=='same' and s.identity_key in scope}
    if {s.identity_key for s in visible.values()}!=scope:
        raise ValueError(('The numeric population does not match its publication roster', sorted(scope-set(visible))))
    intervals={k:[t for t,(a,_) in enumerate(LEVELS,1) if a<=s.level_limit] for k,s in visible.items()}
    bands=DisplayBands.existing()
    with (folder/'public-scope.csv').open(encoding='utf-8-sig',newline='') as stream:
        docs={r['identity']:r for r in csv.DictReader(stream)}
    papers={'收录范围.csv':(folder/'public-scope.csv').read_bytes()}
    base=sorted((s for s in visible.values() if s.kind=='base'),key=lambda s:(s.key not in CORE,s.en.casefold(),s.key))
    if {s.key for s in base if s.key in CORE} != set(CORE):
        raise ValueError('Incomplete core class roster')
    header=['本职类别','中文名','英文名','身份','出版来源','截止等级','采用环境']
    for t in range(1,5):
        header.extend([f'T{t}档位',f'T{t}综合分'])
    rows=[]
    for s in base:
        key=s.key
        line=['官方基础职业' if key in CORE else '扩展本职或协力者',s.zh,s.en,key,s.source,s.level_limit,
              ENV_LABELS[all_results[key,1].primary.environment]]
        for t in range(1,5):
            if t not in intervals[key]:
                line.extend(['',''])
                continue
            result=all_results[key,t].primary
            line.extend([bands.label(result.displayed_score),f'{result.displayed_score:.3f}'])
        rows.append(line)
    papers['本职.csv']=csv_bytes(header,rows)
    ordered_tiers={}
    for t in range(1,5):
        eligible=[all_results[key,t] for key,s in visible.items() if s.kind=='subclass' and t in intervals[key]]
        order=sorted(eligible,key=lambda r:(-r.primary.continuous,-r.primary.net_pp,r.subject.key))
        ordered_tiers[f'T{t}']=len(order)
        headers=['顺序','本职','中文名','英文名','身份','出版来源','收录类型','截止等级','采用环境',
                 '现行档位','综合分','未舍入综合分','混合队席位净增pp','诗人队席位净增pp','另一环境档位','另一环境综合分']
        data=[]
        for i,r in enumerate(order,1):
            s=r.subject;primary=r.primary;alt=r.alternate
            data.append([i,s.class_name,s.zh,s.en,s.key,s.source,s.category,s.level_limit,ENV_LABELS[primary.environment],
                         bands.label(primary.displayed_score),f'{primary.displayed_score:.3f}',repr(primary.continuous),
                         *map(repr,primary.party_pp),bands.label(alt.displayed_score),f'{alt.displayed_score:.3f}'])
        papers[f'T{t}-子职.csv']=csv_bytes(headers,data)
    counts=[]
    for t in range(1,5):
        at_tier=[all_results[k,t] for k in visible if t in intervals[k]]
        for spec in reversed(segments(bands)):
            group=[r for r in at_tier if bands.label(r.primary.displayed_score)==spec['label']]
            base_count=sum(r.subject.kind=='base' for r in group)
            scores=[r.primary.continuous for r in group]
            counts.append((t,spec['label'],spec['from_inclusive'],spec['to'],'含' if spec['upper_inclusive'] else '不含',
                           base_count,len(group)-base_count,len(group),repr(min(scores)) if scores else '',repr(max(scores)) if scores else ''))
    papers['现行分段分布.csv']=csv_bytes(('Tier','现行档位','下界（含）','上界','上界是否含','本职数','子职数','合计','最低实分','最高实分'),counts)
    detail=[]
    for (_,t),r in sorted(all_results.items()):
        s=r.subject
        if s.identity_key not in scope:continue
        if not all(isfinite(x) for end in (r.primary,r.alternate) for x in (end.continuous,end.net_pp,end.cap_start)):
            raise ValueError(('Nonfinite score',s.key,t))
        for order,end in (('采用',r.primary),('对照',r.alternate)):
            detail.append([s.identity_key,s.key,s.kind,s.source,docs[s.identity_key].get('authority',''),s.shelf,
                           t,r.levels,order,ENV_LABELS[end.environment],bands.label(end.displayed_score),f'{end.displayed_score:.3f}',
                           *map(repr,(end.continuous,end.straight,end.cap_start,end.net_pp,*end.party_pp)),
                           *(repr(end.contributions[k]) for k in ('days','damage','field','control'))])
    papers['全部阶段与环境.csv']=csv_bytes(
        ['身份','书目版本身份','类型','来源','准入依据','书目','Tier','阶段实测等级数','主副版本','环境','现行档位','综合分','未舍入综合分',
         '线性换算分','资格上限起点','两队净增pp','混合队pp','诗人队pp','冒险日贡献pp','伤害贡献pp','岗位贡献pp','受控题贡献pp'],detail)
    return _write(Path(output),papers,{'subjects':len(visible),'base_classes':len(base),'subclasses':len(visible)-len(base),
                                      'published_primary_stages':sum(map(len,intervals.values())),'tier_subclasses':ordered_tiers,
                                      'detailed_environment_rows':len(detail),'score_basis_sha256':checksum(matrix.path),
                                      'scope_sha256':checksum(folder/'public-scope.csv'),'overall_scale':'overall-v2.0',
                                      'display_bands':segments(bands),
                                      'edition':json.loads((folder/'release.json').read_text('utf8'))['version'] if (folder/'release.json').exists() else 'staging'})


def private(folder,output):
    from .changes import Scenario
    from .formal_private import private_path
    from .private_scenarios import numeric
    from .private_edition import selected
    folder=private_path(folder)
    active,_,edition=selected(folder)
    values=numeric(folder,Scenario.from_dict({}))
    bins=defaultdict(list)
    bands=DisplayBands.existing()
    for v in values:bins[v['scope']].append(v)
    papers={}
    headers=['作品','本职','稿本身份','Tier','现行档位','综合分','未舍入综合分','两队净增pp','混合队pp','诗人队pp']
    naming=folder/'export-names.json'
    filenames=json.loads(naming.read_bytes()) if naming.is_file() else {'现行':'现行作品.csv','历史':'历史稿.csv'}
    if set(filenames)!={'现行','历史'} or len(set(filenames.values()))!=2:
        raise ValueError('The private report needs one distinct file name for each manuscript cohort')
    for scope,filename in filenames.items():
        if '/' in filename or '\\' in filename or Path(filename).name!=filename or not filename.endswith('.csv'):
            raise ValueError('Invalid private report filename')
        ordered=sorted(bins[scope],key=lambda r:(r['tier'],-r['continuous'],r['key']))
        papers[filename]=csv_bytes(headers,((r['label'],r['class_name'],r['key'],r['tier'],bands.label(r['score']),f"{r['score']:.3f}",
                                             repr(r['continuous']),repr(r['net_pp']),*map(repr,r['teams'])) for r in ordered))
    pointer=folder/'private-current.json'
    updates=json.loads(pointer.read_bytes()).get('source_revisions',{}) if pointer.is_file() else {}
    return _write(private_path(output),papers,{'edition':edition,'published_primary_stages':len(values),'source_revisions':updates,
                                               'comparison_source':('同一私有试验的准备卡、替补、同职对照与资格' if edition=='private-vectors-v1'
                                                                    else '当前本职锚点、同一私有队伍的配对增量和当版资格'),
                                               'display_bands':segments(bands),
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
