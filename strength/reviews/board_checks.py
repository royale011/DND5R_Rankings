"""Check actual on-disk leaderboard membership, numerical order and row reasons against individual reviews."""
from collections import defaultdict
from contextlib import closing
from pathlib import Path
from urllib.parse import unquote
import json
import re

from ..boards import BUILD_BOARD,EXPANDED,FIRST_PARTY,MAIN,PREVIEW_SIZE,TIER_SECTIONS,training_description
from ..formal_measures import percent_position
from ..storage import ROOT,read_only
from tools.ranking_scale import parse_overall_review_text


def _tables(path):
    title=None;result=defaultdict(list)
    for line in path.read_text('utf8').splitlines():
        if line.startswith('## '):title=line[3:].strip()
        if line.startswith('| T') and title:
            cells=[x.strip() for x in line.strip().strip('|').split('|')]
            if re.fullmatch(r'T[1-4]',cells[0]):result[title,int(cells[0][1])].append(cells)
    return result


def _destination(cell,source):
    link=re.fullmatch(r'\[.*\]\((.*)\)',cell)
    if not link:raise ValueError(('missing review link',source,cell))
    return (source.parent/unquote(link[1])).resolve()


def verify(boards,root=ROOT):
    root=Path(root);standalone={};total=0;sections=0
    for key,rel in boards.named.items():
        p=root/rel;article=parse_overall_review_text(p.read_text('utf8'),p)
        for t,r in enumerate(article.rows,1):
            standalone[key,t]=(p.resolve(),r.reason)
    first,other,builds=[],[],[]
    for key,s in boards.all_results.items():
        if s.kind=='build':builds.append(key);continue
        if s.kind!='subclass':continue
        authority=boards.docs[s.identity_key]['authority'];guest=s.category=='EGW对照'
        if authority in FIRST_PARTY or guest:first.append(key)
        if authority not in FIRST_PARTY or guest:other.append(key)
    ranking=root/'Rankings';portal=ranking/'README.md';build_hub=ranking/'构筑/README.md'
    main_text=portal.read_text('utf8');hub_text=build_hub.read_text('utf8')
    from .original import source_path
    from tools.update_readme_toc import add_or_update_toc,build_toc,slugify
    from tools.ranking_scale import TIER_LABELS
    heads={};portal_toc=build_toc(main_text)
    if add_or_update_toc(main_text)!=main_text or add_or_update_toc(hub_text)!=hub_text:
        raise ValueError('stale portal or build navigation')
    for _ in range(2):
        for label in TIER_LABELS:
            if f'](#{slugify(label,heads)})' not in portal_toc:
                raise ValueError(('missing prior tier navigation',label))
    if max(portal.stat().st_size,build_hub.stat().st_size)>500*1024:
        raise ValueError('A directory README now exceeds the GitHub display budget')
    if '](构筑/README.md)' not in main_text or '](../README.md#构筑综合强度表)' not in hub_text:
        raise ValueError('build summary navigation missing')
    summary=main_text.partition('\n## 构筑综合强度表\n')[2].split('\n## ',1)[0]
    build_rows=[l[2:-2].split(' | ') for l in summary.splitlines() if l.startswith('| [') and l.endswith(' |')]
    originals=[l[2:-2].split(' | ') for l in hub_text.splitlines() if re.match(r'^\| \[.*\| \[已核成长原稿\]',l)]
    if len(build_rows)!=len(builds) or len(originals)!=len(builds):
        raise ValueError('incomplete build sources or overview')
    from ..build_careers import ROSTER
    joined=defaultdict(dict)
    class_names={k:s.zh for k,s in boards.all_results.items() if s.kind=='base'}
    with closing(read_only(boards.folder/ROSTER)) as db:
        for row in db.execute('SELECT identity,variant,subject FROM build_variant'):
            levels=[(lv,json.loads(counts)) for lv,counts in db.execute('SELECT level,class_levels FROM progression WHERE subject=? ORDER BY level',(row['subject'],))]
            initial_class,=levels[0][1]
            newly_present=next(((lv,next(c for c in counts if c!=initial_class)) for lv,counts in levels if len(counts)>1),None)
            joined[row['identity']][row['variant']]=(initial_class,newly_present)
    for k,cells,links in zip(sorted(builds),build_rows,originals,strict=True):
        dest=(root/boards.named[k]).resolve()
        wanted=[boards.cell(boards.stages[k,t]) if (k,t) in boards.stages else '—' for t in range(1,5)]
        original=source_path(k,directory=root/'data/strength/inputs/build-manuscripts')
        if (len(links)!=3 or _destination(cells[0],portal)!=dest or cells[1:]!=wanted or _destination(links[0],build_hub)!=dest or
                links[1]!=training_description(joined[k],class_names) or _destination(links[2],build_hub)!=original.resolve()):
            raise ValueError(('build source/overview differs from the manuscript',k))

    def order(keys,t):
        return sorted((k for k in keys if (k,t) in boards.stages),
                      key=lambda k:(-boards.stages[k,t].primary.continuous,-boards.stages[k,t].primary.net_pp,k))
    preview_rows=_tables(portal);preview_count=0
    jobs=[(build_hub,[(BUILD_BOARD,builds)],range(1,5))]
    for t in range(1,5):
        page=ranking/f'Tier-{t}.md';parts=list(zip(TIER_SECTIONS,(first,other),strict=True))
        stage_text=page.read_text('utf8')
        if add_or_update_toc(stage_text)!=stage_text or f'](../docs/work-notes/overall-percentiles/清单/T{t}-子职.md)' not in stage_text:
            raise ValueError(('missing cross-source link or outdated tier navigation',page))
        jobs.append((page,parts,(t,)))
        for (anchor,keys),label in zip(parts,(MAIN,EXPANDED),strict=True):
            if f'](Tier-{t}.md#{anchor})' not in main_text:
                raise ValueError(('unreachable tier board',page,anchor))
            full=order(keys,t);threshold=boards.stages[full[min(PREVIEW_SIZE,len(full))-1],t].primary.continuous if full else 0.
            wanted=[k for k in full if boards.stages[k,t].primary.continuous>=threshold]
            rows=preview_rows.get((label,t),[])
            if len(rows)!=len(wanted):raise ValueError(('portal previews omit or mix entries',label,t))
            for cells,k in zip(rows,wanted,strict=True):
                if len(cells)!=5 or _destination(cells[4],portal)!=standalone[k,t][0] or cells[1]!=boards.grade(boards.stages[k,t]) or cells[2]!=percent_position(t,boards.stages[k,t].primary,include_band=False):
                    raise ValueError(('incorrect portal preview',label,t,k))
                preview_count+=1
        if set(_tables(page))!={(section,t) for section,names in parts if order(names,t)}:
            raise ValueError(('tier file contains a wrong stage or section',page))
    for key,parent in boards.all_results.items():
        if parent.kind!='base':continue
        children=[k for k,s in boards.all_results.items() if s.kind=='subclass' and s.class_name==parent.class_name]
        official=[k for k in children if k in first or boards.docs[parent.identity_key]['authority'] not in FIRST_PARTY]
        jobs.append((root/boards.named[key],[(MAIN,official),(EXPANDED,[k for k in children if k in other])],range(1,5)))
    for prefix,rel in [('Wizard/Theurgy/','Rankings/法师/神圣奇术/README.md'),('Blood Hunter/Order of the Profane Soul/','Rankings/血猎手/渎魂圣约（血猎手）.md')]:
        jobs.append((root/rel,[('分支的四阶段排序',[k for k in boards.all_results if k.startswith(prefix)])],range(1,5)))
    for path,partitions,stages in jobs:
        actual=_tables(path)
        for title,keys in partitions:
            for t in stages:
                wanted=order(keys,t)
                rows=actual.get((title,t),[])
                if len(rows)!=len(wanted):raise ValueError(('board omissions or duplicates',path,title,t,len(rows),len(wanted)))
                if rows:sections+=1
                for cells,k in zip(rows,wanted,strict=True):
                    endpoint=boards.stages[k,t].primary;dest,reason=standalone[k,t]
                    if cells[4]!=boards.comparison(boards.stages[k,t]):
                        raise ValueError(("incorrect batch positions",path,k,t))
                    if cells[3]!=boards.ranges.get((k,t),"未测"):
                        raise ValueError(("incorrect paired score range",path,k,t))
                    if cells[1]!=boards.grade(boards.stages[k,t]) or cells[2]!=percent_position(t,endpoint,include_band=False) or _destination(cells[-2],path)!=dest or cells[-1]!=reason:
                        raise ValueError(('score, rank order, link, or reason differs from the individual review',path,title,k,t))
                    total+=1
    return {'indexes':len(jobs)+1,'tier_tables':sections,'score_reason_links':total,
            'portal_preview_rows':preview_count,'linked_build_originals':len(originals),
            'build_progressions':sum(len(variants) for variants in joined.values())}
