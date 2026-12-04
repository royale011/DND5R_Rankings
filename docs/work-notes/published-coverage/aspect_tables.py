"""Rebuild the stage-level damage, controlled functions and field roles directly from published measurements."""
import gzip
import json
import argparse
from collections import defaultdict
from itertools import groupby
from statistics import mean
from library import HERE,catalogue,read,write
from model_scores import FIELDS,AXES,CASES,WINDOWS,EXPEND,samplepair
from dpr.resource_matrix.model import CN,LANES,tier,TIER_LEVELS
from dpr.resource_matrix.rank_bands import grade
from importlib.util import spec_from_file_location,module_from_spec
spec=spec_from_file_location('functional_pilot_scale',HERE.parent/'functional-pilot/measure.py')
scale=module_from_spec(spec);spec.loader.exec_module(scale)

def official_ids():
    return {s.key for s in catalogue()[0].values() if s.group in ('官方','EGW对照')}

def neutral_values(vals):
    x,b,h=vals
    if 1-b<1e-12:return (100*x,100*b,100*h,'','对照已满')
    gain=0. if abs(x-b)<1e-12 else 100*(x-b)/(1-b)
    return (100*x,100*b,100*h,gain,'本组零增量' if gain==0 and x>0 else scale.band(gain))

def functions(eligible,official,folder=HERE):
    cells=defaultdict(list)
    with gzip.open(folder/'measured-controlled.jsonl.gz','rt',encoding='utf8') as fp:
        for lv,entries in groupby((json.loads(l) for l in fp),key=lambda r:r[1]):
            group={k:o['panel'] for k,_,o in entries}
            for k,raw in group.items():
                t=tier(lv)
                if (k,t) not in eligible or k in official:continue
                for i,axis in enumerate(AXES):
                    cells[k,t,axis].append(tuple(sum(x*w for x,w in zip(panel[i],CASES,strict=True))
                                                  for panel in (raw,group['Ref'],group['Bard'])))
    out=[]
    for (k,t,axis),raw in cells.items():
        out.append((k,t,axis,len(raw),*neutral_values(tuple(map(mean,zip(*raw)))),'出版人物四题'))
    for r in read(folder/'official-controlled-features.csv.gz'):
        k=r['身份'];t=int(r['Tier']);axis=r['分项']
        if (k,t) not in eligible:continue
        out.append((k,t,axis,int(r['实测等级数']),*neutral_values(tuple(float(r[n]) for n in ('本席完成率','普通替补完成率','固定诗人完成率'))),'官方复测四题'))
    wanted={(k,t,ax) for k,t in eligible for ax in AXES}
    assert {(r[0],r[1],r[2]) for r in out}==wanted and len(out)==len(wanted)
    write(folder/'controlled-tiers.csv.gz',['身份','Tier','分项','实测等级数','本人完成%','普通替补完成%','固定诗人完成%','缺口补足分','现行试读档','测量来源'],sorted(out))
    return len(out)

def damage(eligible,official,signed_budgets=False,folder=HERE,extension_file=None):
    cells=defaultdict(list);formal={}
    if signed_budgets:
        from model_scores import source_dpr
        signed=source_dpr(release=folder)
    else:
        official_tiers=(folder if (folder/'dpr-run.json').is_file() else HERE)/'dpr-tiers.csv'
        for r in read(official_tiers):
            k,t,l=r['身份'],int(r['Tier']),r['分项']
            if k in official and (k,t) in eligible:formal[k,t,l]=r
    expanded={}
    if extension_file is not None:
        for r in read(extension_file):
            k,t,l=r["计算身份"],int(r["Tier"]),r["分项"]
            if (k,t,l) in expanded:raise ValueError(("duplicate expansion tier",k,t,l))
            expanded[k,t,l]=r
    for r in read(folder/'damage-levels.csv.gz'):
        k,t=r['身份'],int(r['Tier'])
        if (k,t) in eligible and k not in official:
            cells[k,t,r['分项']].append(tuple(float(r[f]) for f in ('N可归因%','own可归因%')))
    lane={cn:en for en,cn in CN.items()}
    out=[]
    for k,t in sorted(eligible):
        for l in map(CN.get,LANES):
            f=formal.get((k,t,l))
            if k in official and signed_budgets:
                lo,hi=TIER_LEVELS[t-1]
                n,own=[100*mean(signed[k,lv,l][i] for lv in range(lo,hi+1)) for i in (0,1)]
                full=['','','']
            elif k in official:
                if f is None:raise ValueError(('missing published official damage',k,t,l))
                n,own=[float(f[c]) for c in ('N可归因%','own可归因%')];full=[f['查档用未舍入%'],f['DPR评级'],f['条件EX见证']]
            else:
                n,own=map(mean,zip(*cells[k,t,l]));full=['','','']
                if (k,t,l) in expanded:
                    entry=expanded[k,t,l]
                    if max(abs(n-float(entry['N可归因%'])),abs(own-float(entry['own可归因%'])))>1e-7:
                        raise ValueError(("physical level/tier mismatch",k,t,l))
                    full=[entry['查档用未舍入%'],entry['DPR评级'],entry.get('条件EX见证','')]
            paid=EXPEND[l[-2:]]
            window=[.05*(1-paid)/6,.05*paid/6]
            for damage_lane,exposure,_ in WINDOWS[t-1]:
                if damage_lane==l:window[int(exposure)]+=.05/8
            central=(n*window[0]+own*window[1])/sum(window)
            out.append((k,t,l,n,grade(lane[l],n,t),own,grade(lane[l],own,t),*window,central,grade(lane[l],central,t),*full))
    write(folder/'damage-tiers.csv.gz',['身份','Tier','伤害分项','日常N可归因%','N单独查档','自身追加own可归因%','own单独查档','通用N占全评机会','通用own占全评机会','通用综合窗口平均削血%','通用窗口查档','正式全资源查档%','正式DPR档','条件EX见证'],out)
    return len(out)

def roles(eligible,official,folder=HERE):
    settings={(r['人物'],int(r['等级'])):(r['环境'],float(r['场景内采用率'])) for r in read(HERE/'setting-shares.csv.gz')}
    pool=defaultdict(list);changes=defaultdict(list)
    field_order={name:w for name,w in FIELDS}
    for lv,rows in groupby(read(folder/'measured-fields.csv.gz'),key=lambda r:int(r['等级'])):
        values=defaultdict(dict);t=tier(lv)
        for r in rows:
            if int(r['主动作与专注已占用']):continue
            values[r['环境']][r['身份'],r['岗位'],int(r['现场'])]=(float(r['甲批达成率']),float(r['乙批达成率']))
        def field(k,loc,axis):
            v=values[loc];lines=[]
            for case in (0,1):
                x=v[k,axis,case];b=v['Ref',axis,case];h=v.get(('Bard@fixed',axis,case),v['Bard',axis,case])
                lines.append((100*mean(x),*samplepair(x,b,h)))
            return tuple(map(mean,zip(*lines)))
        for k,tt in eligible:
            if tt!=t or lv>eligible[k,tt]:continue
            original=k.removesuffix(' [关联出版物]')
            region,p=settings[original,lv]
            if (k,FIELDS[0][0],0) not in values['standard']:
                if k in official:continue
                raise ValueError(('missing field role',k,lv))
            if k in official and not p:continue
            for axis in field_order:
                standard=field(k,'standard',axis);local=field(k,region,axis) if p else standard
                shift=tuple(p*(y-x) for x,y in zip(standard,local))
                if k in official:
                    changes[k,t,axis].append(shift);continue
                pool[k,t,'标准',axis].append(standard)
                pool[k,t,'设定加权',axis].append(tuple(x+delta for x,delta in zip(standard,shift)))
    output=[]
    for (k,t,env,axis),samples in pool.items():
        raw,m,b=map(mean,zip(*samples));w=field_order[axis]
        output.append((k,t,env,axis,w,raw,m,b,w*(m+b)/2,'出版人物岗位'))
    for r in read(folder/'official-roles.csv.gz'):
        k=r['身份'];t=int(r['Tier']);axis=r['岗位']
        if (k,t) not in eligible:continue
        w=float(r['全评份额']);base=tuple(float(r[n]) for n in ('本席成功率%','混合队可归因pp','诗人队可归因pp'))
        for env in ('标准','设定加权'):
            a,m,b=base
            if env=='设定加权' and (k,t,axis) in changes:
                first=(1,5,11,17)[t-1];count=eligible[k,t]-first+1
                da,dm,db=(sum(x)/count for x in zip(*changes[k,t,axis]))
                a,m,b=a+da,m+dm,b+db
            output.append((k,t,env,axis,w,a,m,b,w*(m+b)/2,'官方复测岗位'))
    keys={(r[0],r[1],r[2],r[3]) for r in output}
    assert len(keys)==len(output)==len(eligible)*len(FIELDS)*2
    write(folder/'field-tiers.csv.gz',['身份','Tier','环境','岗位','占全评份额','本人完成%','混合队归因pp','诗人队归因pp','两队加权贡献pp','测量来源'],sorted(output))
    return len(output)

def main(signed_budgets=False):
    starts=(1,5,11,17)
    eligible={(r['身份'],int(r['Tier'])):starts[int(r['Tier'])-1]+int(r['本阶出版等级数'])-1 for r in read(HERE/'scores.csv')}
    off=official_ids()
    extension=HERE/'extension-damage-tiers.csv' if (HERE/'parity-run.json').is_file() else None
    print('stage rows:',functions(eligible,off),'controlled,',damage(eligible,off,signed_budgets,extension_file=extension),'damage,',roles(eligible,off),'field',flush=True)
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--signed-budgets',action='store_true',help='Publish complete N/own while the separate high-resource display finish is pending.')
    main(parser.parse_args().signed_budgets)
