"""Recover final paid official comparator endpoints as their last reaction checks are signed."""
from pathlib import Path
import json,time
from barbs_base_priority import HERE,original,corrected,project
from barbs_inputs import WORK,packed,save
from barbs_named_engine import sha
from barbs_named_jobs import jdump
from barbs_projection import writer
from library import CORE,write

def run():
    keep=set(CORE)|{'Ref','Bard@fixed'};seen=set();summary=[];changes=[]
    while len(seen)<20:
        for lv in range(1,21):
            raw=WORK/'official-reaction-guard/base'/f'L{lv}'/'guard.json.gz';rec=raw.parent/'receipt.json'
            if lv in seen or not rec.is_file():continue
            p,o=original(lv,'base');patch=corrected(lv,p);strict=packed(raw);assert sha(raw)==json.loads(rec.read_text())['sha256']
            for j,period in enumerate(strict['days']):
                for code,v in period.items():
                    for m,row in v.items():patch[j].setdefault(code,{})[m]=[row['policy'],row['means'][:6]]
            new=project(lv,p,o,patch);prior=packed(HERE/'results'/f'level-{lv}.json.gz')
            dest=HERE/'verified-reactions'/f'level-{lv}.json.gz';save(dest,new);jdump(dest.with_suffix('.receipt.json'),{'source':sha(raw),'sha256':sha(dest),'engine':strict['engine']})
            for m,v in new.items():
                for j,period in enumerate(v['days']):
                    for c,after in period.items():
                        who,di,s=c.rsplit('|',2)
                        if who not in keep:continue
                        old=prior[m]['days'][j][c];diff=[b-a for a,b in zip(old['means'],after['means'],strict=True)];change=max(map(abs,diff));depends=abs(old['gain']-after['gain'])
                        summary.append((lv,m,who,int(di),int(s),j,old['policy'],after['policy'],change,depends))
                        if change>2e-12 or depends>2e-12 or old['policy']!=after['policy']:
                            changes.append([lv,m,who,di,s,j,*old['means'],*after['means'],old['gain'],after['gain'],old['policy'],after['policy']])
            seen.add(lv);print('final base window',lv,flush=True)
        if len(seen)<20:time.sleep(40)
    write('barbs-official-base-guard-changes.csv',['等级','模式','身份','冒险日','队伍','确认',*['旧'+n for n in ('总','战','非战','主','副','双')],*['现'+n for n in ('总','战','非战','主','副','双')],'旧席位净增','现席位净增','旧策略','现策略'],changes)
    with writer('barbs-official-base-guard-evidence.csv.gz',['等级','模式','身份','冒险日','队伍','确认','旧策略','现策略','六项最大变化率','净席位变化率']) as put:
        for row in sorted(summary):put(row)
    print(len(summary),len(changes),flush=True)
if __name__=='__main__':run()
