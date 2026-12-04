"""Rebuild secondary evidence in the same transaction as the SCC physical tables."""
import argparse
import hashlib
import json
import math
from collections import defaultdict

from official_damage_barbs_inputs import HERE, OUT, rows, save
from official_damage_barbs_parent import asset
from dpr.resource_matrix.model import CN, TIER_LEVELS, targets, tier
from dpr.resource_matrix.scoring import RAW_EX_SCREEN_PERCENT, VIEWS, states
from dpr.resource_matrix.subclasses.deployment_ex import COLUMNS, screen_rows


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def table(name, header, data):
    save(OUT / name, header, ([r.get(k, '') for k in header] for r in data))


def nova():
    from official_damage_barbs_run import stamp
    from official_damage_barbs_kernel import program
    signed = json.loads((HERE / 'official-barbs-nova-run.json').read_text('utf8'))
    src = HERE / signed['table']
    assert (signed['rules'], signed['dice']) == (stamp(), program()[1])
    assert signed['observations'] == 600 and sha(src) == signed['tableSHA256']
    expected = {(k, lv, lane) for k in signed['identities'] for lv in range(1, 21) for lane in CN}
    installed = {(r['身份'], int(r['等级']), r['lane']):r for r in rows(OUT / 'official-barbs-dpr-personal-ready.csv.gz')}
    measured = []
    paired = []
    for r in rows(src):
        k, lv, lane = r['身份'], int(r['实际等级']), r['lane']
        expected.remove((k, lv, lane))
        if (r['规则签名'],r['骰核签名']) != (stamp(),signed['dice']):
            raise ValueError(('反事实混用了签名', k, lv, lane))
        row = installed[k, lv, lane]
        opened = [row[n+'可归因%'] for n in ('N','own')]
        disabled = []
        for n, absolute in zip(('N','own'),opened):
            on = float(r['混合'+n+'新星开%']); off = float(r['混合'+n+'新星关%'])
            if abs(on-float(absolute)) > 2e-12 or on!=off or float(r[n+'差pp']) != 0:
                raise ValueError(('需逐张卡合并有差异的新星反事实',k,lv,lane,n,absolute,on,off))
            # Preserve the production grouping of fixed-card sums after the
            # independently paired portfolios prove a zero mechanism delta.
            disabled.append(absolute)
        measured.append((k,lv,CN[lane],*disabled,r['依据']))
        paired.append((k,lv,CN[lane],opened[0],disabled[0],0.,opened[1],disabled[1],0.,r['依据']))
    if expected or len(measured)!=600:raise ValueError(('新星范围不齐',expected))
    save(OUT/'dpr-nova-off-levels.csv.gz',('身份','等级','分项','N可归因%','own可归因%','口径'),measured)
    save(OUT/'dpr-nova-counterfactual.csv',('身份','等级','分项','N开%','N关%','N差pp','own开%','own关%','own差pp','判定依据'),paired)
    return len(measured)


def raw_screens():
    fixed=OUT/'dpr-measured-profiles.csv.gz'; deployed=OUT/'dpr-formation-profiles.csv.gz'
    new=[*screen_rows(fixed),*screen_rows(deployed,deployment=True)]
    key=lambda r:(r['记录'],r['身份'],str(r['Tier']),r['分项'])
    old={key(r):r for r in rows(asset('dpr-ex-screens.csv'))}
    fresh={key(r):r for r in new}
    if len(fresh)!=len(new):raise ValueError('同一送验键重复')
    table('dpr-ex-screens.csv',COLUMNS,new)
    added=[]
    for k,r in fresh.items():
        if k in old:continue
        mode,who,t,lane=k
        parent=(mode,who.split('/')[0],t,lane)
        relation='同项本职已触线' if who!=parent[1] and parent in old else '上一签出版无此送验项'
        if mode=='逐部署原始送验' and ('全表原始送验',who,t,lane) in old:
            relation='该身份的平均配置此前已送验，本次另保留逐部署记录'
        added.append((relation,*(r.get(c,'') for c in COLUMNS)))
    save(OUT/'dpr-ex-new-screens.csv',('与旧表及本职的关系',*COLUMNS),added)
    save(OUT/'official-barbs-dpr-removed-screens.csv',COLUMNS,
         ([r.get(c,'') for c in COLUMNS] for k,r in old.items() if k not in fresh))
    targets_to_check={(k[1],int(k[2]),k[3]) for k in fresh.keys()-old.keys() if k[0]=='全表原始送验'}
    by_name={v:k for k,v in CN.items()}; evidence=defaultdict(list)
    for r in rows(fixed):
        lv=int(r['等级']); k=r['身份'],tier(lv),r['分项']
        if k not in targets_to_check:continue
        lane=by_name[k[2]]; ref=targets()[lv,lane]
        for view in VIEWS:
            raw=100*float(r[view+'原始DPR'])/(ref['count']*ref['hp'])
            if raw>=RAW_EX_SCREEN_PERCENT[lane.rsplit('_',1)[1]]:
                evidence[k].append((lv,view,raw,r[view+'路线']))
    if set(evidence)!=targets_to_check:raise ValueError('新增预筛项不能从运行物理数复现')
    bounds=[]; digest=sha(fixed)
    for (who,t,label),hits in sorted(evidence.items()):
        lane=by_name[label]; left,right=TIER_LEVELS[t-1]; levels=sorted({q[0] for q in hits})
        expensive=all('升华龙怒武器' in v and '血怒刺青' in v for _,_,_,v in hits)
        rates={lv:math.fsum(p for st,p in states(lv,lane) if st.gear>=2) for lv in range(left,right+1)}
        full=100*math.fsum(rates.values())/len(rates) if expensive else ''
        subset=100*math.fsum(rates[lv] for lv in levels)/len(rates) if expensive else ''
        bounds.append((who,t,label,','.join(map(str,levels)),len(hits),'/'.join(v for v in VIEWS if any(x[1]==v for x in hits)),
                       max(x[2] for x in hits),'升华龙怒武器与血怒刺青' if expensive else '原始HP送验，阶段成功率需同一实名任务实证',full,subset,digest))
    head=next(iter(rows(asset('dpr-ex-new-bounds.csv')))).keys()
    save(OUT/'dpr-ex-new-bounds.csv',head,bounds)
    return len(fresh),len(added),len(bounds)


def comparison():
    levels=list(rows(OUT/'official-barbs-dpr-levels.csv.gz'))
    tiers=list(rows(OUT/'official-barbs-dpr-tiers.csv.gz'))
    if len(levels)!=18360 or len(tiers)!=3672:raise ValueError('完整官方范围未签齐')
    sorrow='Fighter/Sorrow Knight/DnDBeyondDrops'
    for name,src in [('dpr-sorrow-levels.csv.gz',levels),('dpr-sorrow-tiers.csv',tiers)]:
        idx={(r['身份'],r['等级'],r['Tier'],r['lane']):r for r in src}
        subset=[]
        for r in src:
            if r['身份']!=sorrow:continue
            q=idx['Fighter',r['等级'],r['Tier'],r['lane']]
            subset.append(dict(r,**{'配对上版%':q['查档用未舍入%'],'改变pp':float(r['查档用未舍入%'])-float(q['查档用未舍入%']),'先前档位':q['DPR评级']}))
        table(name,src[0].keys(),subset)
    changes=[r for r in tiers if abs(float(r['改变pp']))>1e-9 or r['DPR评级']!=r['先前档位']]
    table('dpr-changes.csv',tiers[0].keys(),changes)
    return len(changes)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('step',choices=('nova','screens','comparison'))
    chosen=parser.parse_args().step
    print(chosen,{'nova':nova,'screens':raw_screens,'comparison':comparison}[chosen](),flush=True)
