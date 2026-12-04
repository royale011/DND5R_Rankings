"""Check actual on-disk leaderboard membership, numerical order and row reasons against individual reviews."""
from collections import defaultdict
from pathlib import Path
from urllib.parse import unquote
import re

from ..boards import FIRST_PARTY,MAIN,EXPANDED
from ..formal_measures import percent_position
from ..report import CORE
from ..storage import ROOT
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
    first,other=[],[]
    for key,s in boards.all_results.items():
        if s.kind=='build':first.append(key);continue
        if s.kind!='subclass':continue
        authority=boards.docs[s.identity_key]['authority'];guest=s.category=='EGW对照'
        if authority in FIRST_PARTY or guest:first.append(key)
        if authority not in FIRST_PARTY or guest:other.append(key)
    jobs=[(root/'Rankings/README.md',[(MAIN,first),(EXPANDED,other)])]
    for key,parent in boards.all_results.items():
        if parent.kind!='base':continue
        children=[k for k,s in boards.all_results.items() if s.kind=='subclass' and s.class_name==parent.class_name]
        official=[k for k in children if k in first or boards.docs[parent.identity_key]['authority'] not in FIRST_PARTY]
        jobs.append((root/boards.named[key],[(MAIN,official),(EXPANDED,[k for k in children if k in other])]))
    for prefix,rel in [('Wizard/Theurgy/','Rankings/法师/神圣奇术/README.md'),('Blood Hunter/Order of the Profane Soul/','Rankings/血猎手/渎魂圣约（血猎手）.md')]:
        jobs.append((root/rel,[('分支的四阶段排序',[k for k in boards.all_results if k.startswith(prefix)])]))
    for path,partitions in jobs:
        actual=_tables(path)
        for title,keys in partitions:
            for t in range(1,5):
                wanted=sorted((k for k in keys if (k,t) in boards.stages),
                              key=lambda k:(-boards.stages[k,t].primary.continuous,-boards.stages[k,t].primary.net_pp,k))
                rows=actual.get((title,t),[])
                if len(rows)!=len(wanted):raise ValueError(('board omissions or duplicates',path,title,t,len(rows),len(wanted)))
                if rows:sections+=1
                for cells,k in zip(rows,wanted,strict=True):
                    endpoint=boards.stages[k,t].primary;dest,reason=standalone[k,t]
                    if cells[1]!=percent_position(t,endpoint) or _destination(cells[-2],path)!=dest or cells[-1]!=reason:
                        raise ValueError(('score, rank order, link, or reason differs from the individual review',path,title,k,t))
                    total+=1
    return {'indexes':len(jobs),'tier_tables':sections,'score_reason_links':total}
