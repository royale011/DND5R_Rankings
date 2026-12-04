"""Distribution, neighboring observations and class-block sensitivity of the DPR display scale."""
import csv
import os
from bisect import bisect_left, bisect_right
from collections import Counter
from itertools import pairwise
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

from .rank_density import GROUPS, OLD, Population, fit, group_for, letter
from .resource_matrix.rank_bands import RANKS


def write_table(path, columns, records):
    with path.open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.writer(stream,lineterminator='\n')
        writer.writerow(columns)
        writer.writerows(records)


def indicators(points, scale, e_min, e_max):
    near=ref=stress=tight=empty=imbalanced=0
    max_share=[]
    for name in GROUPS:
        group=[p for p in points if group_for(p.lane,p.tier)==name]
        edges=(*scale[name],e_min,e_max)
        pop=Population(group)
        for p in pop.rows:
            distance=min(abs(p.score-cut) for cut in edges)
            ref+=distance<=p.error
            near+=distance<=max(.025,p.error)
            stress+=distance<=max(.025,2*p.error)
        for cut in edges:
            i=bisect_left(pop.x,cut)
            if 0<i<len(pop.x):tight+=pop.x[i]-pop.x[i-1]<=.02+1e-12
        counts=Counter(letter(p.score,scale[name],e_min,e_max) for p in group)
        core=[counts[r] for r in RANKS[:13]]  # D to S+, outside the common low-end anchors.
        empty+=core.count(0)
        imbalanced+=sum((max(a,b)+1)>4*(min(a,b)+1) for a,b in pairwise(core))
        max_share.append(100*max(core)/sum(core) if sum(core) else 0.)
    return near,ref,stress,tight,empty,imbalanced,max(max_share,default=0.)


def distributions(points, new):
    cuts,lo,hi=new
    for label,subset in (("第一方子职",[p for p in points if p.scope=="官方子职"]),
                         ("未参与定线对照",[p for p in points if p.scope!="官方子职"]),
                         ("完整发布",points)):
        panels=[("全部","全部","全部",subset)]
        panels.extend((g,"全部","全部",[p for p in subset if group_for(p.lane,p.tier)==g]) for g in GROUPS)
        for tier,lane in sorted({(p.tier,p.lane) for p in subset}):
            panels.append((group_for(lane,tier),tier,lane,[p for p in subset if p.tier==tier and p.lane==lane]))
        for name,tier,lane,rows in panels:
            raw=[Counter(),Counter()];units=[set(),set()]
            for p in rows:
                g=group_for(p.lane,p.tier)
                for i,rank in enumerate((letter(p.score,OLD[g],1,3),letter(p.score,cuts[g],lo,hi))):
                    raw[i][rank]+=1
                    units[i].add((rank,p.cls,p.tier,p.lane,round(p.score,6)))
            support=[Counter(r[0] for r in ls) for ls in units]
            for rank in RANKS:
                yield (label,name,tier,lane,rank,len(rows),raw[0][rank],raw[1][rank],support[0][rank],support[1][rank])


def boundaries(points,new):
    cuts,lo,hi=new
    for g in GROUPS:
        data=[p for p in points if p.scope=="官方子职" and group_for(p.lane,p.tier)==g and p.score>0]
        pop=Population(data,1.,.025)
        for rank,old,cut in zip(RANKS[:14],(*OLD[g],3,1),(*cuts[g],hi,lo)):
            exclusive=rank=='D'
            below=[p for p in data if p.score<cut or (exclusive and p.score==cut)]
            above=[p for p in data if p.score>cut or (not exclusive and p.score==cut)]
            left=max((p.score for p in below),default=None);right=min((p.score for p in above),default=None)
            lower=[p for p in below if p.score==left];upper=[p for p in above if p.score==right]
            def names(rows):return ' / '.join(f"{p.who} T{p.tier} {p.lane}" for p in rows)
            def support(a,b):return bisect_right(pop.units,b)-bisect_left(pop.units,a)
            yield (g,rank,"下档" if exclusive else "本档",old,cut,left,right,
                   right-left if left is not None and right is not None else None,
                   names(lower),names(upper),max((p.error for p in lower),default=None),max((p.error for p in upper),default=None),
                   support(cut-.10,cut+.10),support(cut-.50,cut+.50)-support(cut-.10,cut+.10),
                   *pop.exposures(old),*pop.exposures(cut),
                   ' / '.join(f'{p.who} T{p.tier} {p.lane} {p.score:.6f}% ±{p.error:.6f}pp'
                              for p in data if abs(p.score-cut)<=max(.025,p.error)))


INDICATORS=("临界样本数","仅按档案误差的临界数","双倍误差临界数","两侧间距不超过0.02pp的线数", "D至S+空档数","平滑后相邻样本比大于4的对数","单档最大占比%（各标尺D至S+）")


def _write_diagnostics(points,new,dest,stability):
    cuts,lo,hi=new
    write_table(dest/'distribution.csv',('样本','标尺','Tier','分项','档位','本组样本数','v2.2数量','v2.3数量','v2.2支持组数','v2.3支持组数'),distributions(points,new))
    write_table(dest/'boundaries.csv',('标尺','分界高档','边界等号归属','旧线%','新线%','下方最近%','上方最近%','两侧空档pp','下方最近身份','上方最近身份','下侧最大误差参照pp','上侧最大误差参照pp','线内±0.10pp支持组','外侧0.10–0.50pp支持组','旧线误差覆盖样本','旧线误差覆盖支持组','新线误差覆盖样本','新线误差覆盖支持组','新线误差带内的身份与实值'),boundaries(points,new))
    changes=[]
    for p in points:
        g=group_for(p.lane,p.tier);old=letter(p.score,OLD[g],1,3);current=letter(p.score,cuts[g],lo,hi)
        if old!=current:changes.append((p.who,p.scope,p.tier,p.lane,p.score,p.error,old,current))
    write_table(dest/'changes.csv',('身份','范围','Tier','分项','查档用未舍入%','误差参照pp','dpr-v2.2','dpr-v2.3'),changes)
    if not stability:return
    official=[p for p in points if p.scope=='官方子职'];controls=[p for p in points if p.scope!='官方子职']
    variants=[('旧尺',(OLD,1,3)),('只选疏处',fit(official,balance=0)),('定稿',new),
              ('平衡代价减半',fit(official,balance=.5)),('平衡代价加倍',fit(official,balance=2)),
              ('校准误差带减半',fit(official,error_factor=.5)),('校准误差带加倍',fit(official,error_factor=2))]
    output=[]
    for name,scale in variants:
        for sample,rows in (('第一方子职',official),('未参与定线对照',controls)):
            def ranks(p,v):return letter(p.score,v[0][group_for(p.lane,p.tier)],*v[1:])
            moved=sum(ranks(p,scale)!=ranks(p,(OLD,1,3)) for p in rows)
            output.append((name,sample,len(rows),*indicators(rows,*scale),moved))
    write_table(dest/'sensitivity.csv',('方案','样本','数量',*INDICATORS,'相对旧尺换档数'),output)
    folds=[]
    for cls in sorted({p.cls for p in official}):
        training=[p for p in official if p.cls!=cls];held=[p for p in official if p.cls==cls]
        replica,emin,emax=fit(training)
        moves=[abs(RANKS.index(letter(p.score,replica[group_for(p.lane,p.tier)],emin,emax))-
                   RANKS.index(letter(p.score,cuts[group_for(p.lane,p.tier)],lo,hi))) for p in held]
        shifts=[abs(v-w) for g in GROUPS for v,w in zip(replica[g],cuts[g])]
        folds.append((cls,len(held),moves.count(0),moves.count(1),sum(v>=2 for v in moves),max(moves),median(shifts),max(shifts),
                      indicators(held,replica,emin,emax)[0],indicators(held,OLD,1,3)[0]))
    write_table(dest/'leave-class-out.csv',('留出职业','留出样本数','与正式同档','相邻一档','相差至少两档','最大差档','各线变动中位pp','最大变动pp','留出预测临界数','同组旧尺临界数'),folds)


def diagnostics(points,new,dest,*,stability=False):
    dest.mkdir(parents=True,exist_ok=True)
    # Refresh any optional evidence already living next to the main tables.
    stability = stability or any((dest/name).is_file() for name in ('sensitivity.csv','leave-class-out.csv'))
    with TemporaryDirectory(dir=dest) as temp:
        stage=Path(temp)
        _write_diagnostics(points,new,stage,stability)
        for file in stage.iterdir():
            target=dest/file.name
            if not target.exists() or target.read_bytes()!=file.read_bytes():
                os.replace(file,target)
