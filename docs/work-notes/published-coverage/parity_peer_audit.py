"""Compare individual, fixed-rear and paid alternatives without assigning a new total grade."""
from collections import Counter,defaultdict
from itertools import product
from pathlib import Path
from library import HERE,TMP,CORE,write,read
from prepare import paid_baseline,readzip
from run_trial import digest
from parity_peer_inputs import legacy,WHO,add_stats,WORK

def rawlevel(lv):
    f=f'level-{lv}.json.gz'
    # The exact additional paid person is in the earlier all-roster archive
    # even when the focused later supplement contains only the ordinary 14.
    choices=(TMP/'parity-joint-controls/production/legacy'/f,TMP/'parity/production/legacy'/f,
             TMP/'final-production/legacy'/f)
    return next(p for p in choices if p.is_file())

def coordinates(row):
    for typ,vals in row.items():
        for i,entry in enumerate(vals):
            if isinstance(entry,list):
                for j,x in enumerate(entry):yield (typ,i,j),x
            else:yield (typ,i,-1),entry

def qualifies(k):
    group,i,j=k
    if group=='panel':return i in (2,3,6,7,8,9,10)
    if group=='ward':return i%2==1 and j==1
    if group=='alarm':return i%4 in (1,2)
    return group in ('civil','joint')

def bound(values,excluded):
    second=sorted((values[k] for k in CORE if k!=excluded),reverse=True)[1]
    return max(second,values['Ref'],values.get('Bard@fixed',values['Bard']))

def run():
    rows=[];cuts=[];ledger=[];source,prob=add_stats()
    for lv in range(1,21):
        f=rawlevel(lv);old=readzip(f);current={k:dict(coordinates(v)) for k,v in legacy(lv).items()}
        fs={k:dict(coordinates(old[k])) for k in ('Ref',*CORE)};fs['Bard@fixed']=fs['Bard']
        full=TMP/'final-production/legacy'/f.name
        additional=readzip(full) if full.is_file() else {}
        for k in WHO:
            true=current[k];p=prob.get(k,0);alt=paid_baseline(k) if k in CORE else None
            prior=old.get(alt,additional.get(alt)) if alt else None
            bought=dict(coordinates(prior)) if prior else None
            for cell,x in true.items():
                ordinary=fs[k][cell];price=bought.get(cell) if bought else None
                mixed=(1-p)*ordinary+p*price if price is not None and p else ordinary
                rows.append((k,lv,*cell,ordinary,price if price is not None else '',p,mixed,x,x-mixed,qualifies(cell)))
        for c in current['Ref']:
            if not qualifies(c):continue
            before={k:v[c] for k,v in fs.items()};after={k:v[c] for k,v in current.items()}
            for omit in ('扩展主职',*CORE):
                was,now=bound(before,omit),bound(after,omit)
                cuts.append((lv,*c,omit,was,now,now-was))
        ledger.append((lv,str(f.relative_to(TMP)),digest(f),str(full.relative_to(TMP)) if full.exists() else '',digest(full) if full.exists() else ''))
    write('parity-peer-independent-benchmarks.csv.gz',['身份','等级','功能','题序','子项','原普通本职','原已有付费本职','正式付费占比','原两卡合成','正式本职完成率','与原两卡差','属于实际资格坐标'],rows)
    write('parity-peer-independent-cuts.csv.gz',['等级','功能','题序','子项','排除的本职','原比较门槛','当前比较门槛','门槛变化'],cuts)
    write('parity-peer-independent-sources.csv',['等级','现有扩展参照路径','SHA256','前期付费底盘','SHA256'],ledger)
    changed=[r for r in cuts if abs(r[-1])>1e-9]
    print(len(rows),'official paid/fixed cases',len(changed),'of',len(cuts),'indexed threshold changes',flush=True)
if __name__=='__main__':run()
