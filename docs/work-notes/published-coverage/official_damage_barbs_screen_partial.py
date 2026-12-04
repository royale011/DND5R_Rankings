"""Identify emerging raw-HP screen entries in complete stages of a signed subset."""
from collections import defaultdict
from official_damage_barbs_inputs import OUT,rows,save
from official_damage_barbs_parent import asset
from dpr.resource_matrix.model import CN,TIER_LEVELS,targets,tier
from dpr.resource_matrix.scoring import RAW_EX_SCREEN_PERCENT,VIEWS


def scan():
    code={v:k for k,v in CN.items()}
    old={(r['记录'],r['身份'],int(r['Tier']),r['分项']) for r in rows(asset('dpr-ex-screens.csv'))}
    seen=defaultdict(set);peaks={};fees={}
    for deployed in (False,True):
        mode='逐部署原始送验' if deployed else '全表原始送验'
        prefix='official-barbs-dpr-compatible-ready-';name='formation-profiles.csv.gz' if deployed else 'measured-profiles.csv.gz'
        for r in rows(OUT/(prefix+name)):
            level=int(r['等级']);phase=tier(level);label=r['分项'];lane=code[label];who=r['身份'];k=mode,who,phase,label
            if not deployed:seen[who,phase,label].add(level)
            if k in old:continue
            t=targets()[level,lane];limit=RAW_EX_SCREEN_PERCENT[lane.rsplit('_',1)[1]];total=t['hp']*t['count']
            for view in (('N','own','A','Xt','sacrifice') if deployed else VIEWS):
                raw=float(r[view+'本体原始HP'])+float(r[view+'部署原始HP']) if deployed else float(r[view+'原始DPR'])
                pct=100*raw/total
                if pct<limit:continue
                variant=(pct,level,view,r['固定选择代码'],r.get('部署条件',''),r[view+'路线'])
                if k not in peaks or variant>peaks[k]:peaks[k]=variant
                fees.setdefault(k,set()).add(view)
    result=[]
    for (mode,who,t,cn),v in sorted(peaks.items()):
        a,b=TIER_LEVELS[t-1]
        if seen[who,t,cn]!=set(range(a,b+1)):continue
        result.append((mode,who,t,cn,*v,'/'.join(k for k in VIEWS if k in fees[mode,who,t,cn])))
    save(OUT/'official-barbs-dpr-partial-new-screens.csv',('记录','身份','Tier','分项','最高新原始%','峰值等级','机会','固定卡','部署条件','具体路线','所有达线机会'),result)
    print('完整阶段分项',sum(v==set(range(TIER_LEVELS[t-1][0],TIER_LEVELS[t-1][1]+1)) for (_,t,_),v in seen.items()),'暂时新增原始送验',len(result),flush=True)
    for r in result[:12]:print(r[:7],r[-2:],flush=True)


if __name__=='__main__':scan()
