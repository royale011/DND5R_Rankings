"""Independent full old/new normal entries check conditional coverage, policy and squared-error algebra."""
import argparse
import math
import os
from pathlib import Path
import subprocess
from barbs_guard_engine import guarded
from barbs_fixed_service import BASIC,ORIGINAL,FIXROOT,build,sha,snapshot_dir
from barbs_inputs import save,packed
from barbs_named_jobs import jdump
from library import TMP,write

def task(lv,di,n,screen):
    eng=build(BASIC);checked=guarded(eng);run=snapshot_dir(checked);root=FIXROOT/'validation'/str(lv)
    controllers=TMP/'parity/production';old=packed(controllers/f'level-{lv}.json.gz');off=packed(ORIGINAL/f'level-{lv}.json.gz')
    ids=['Ref','Bard','Rogue','Cleric','Wizard']
    def create(dest,changed):
        dest.mkdir(parents=True,exist_ok=True)
        inp={'gearWeights':old['gearWeights'],'families':{},'profiles':[]};maps={}
        def ap(key,pack,role):
            def member(i):
                k=(role,i)
                if k not in maps:maps[k]=len(inp['profiles']);inp['profiles'].append(pack['profiles'][i])
                return maps[k]
            inp['families'][key]=[[[[[member(j) for j in choices],w] for choices,w in gear] for gear in window] for window in pack['families']['Bard' if key in ('Bard','Bard@fixed') else key]]
        for k in ids:ap(k,old,'old')
        ap('Bard@fixed',off if changed else old,'new' if changed else 'old')
        save(dest/f'level-{lv}.json.gz',inp);(dest/'world.json.gz').write_bytes((controllers/'world.json.gz').read_bytes())
    computed={}
    for label,changed in [('old',False),('new',True)]:
        spot=root/label;create(spot,changed)
        cmd=['node',str((checked if changed else eng)/'tier-adventure-days/trial/roll.mjs'),f'levels={lv}',f'days={di}',f'n={n}',f'screen={screen}','seed=870251','train=290117','run=validation','bard='+('Bard@fixed' if changed else 'Bard'),
             'keys='+'|'.join([*ids,'Bard@fixed'])]
        subprocess.run(cmd,env={**os.environ,'DND5R_TRIAL_CACHE':str(spot),'DND5R_BARBS':'on'},check=True,capture_output=True)
        computed[label]=packed(spot/'validation'/f'level-{lv}.json.gz')['rows']
    source=root/'old';cf=root/'cells.json.gz';dest=root/'conditional.json.gz';rows={0:{},1:{}}
    for q in computed['old']:rows[q['shell']][q['key']]=q
    save(cf,{'days':{di:rows}})
    cmd=['node',str(run/'published-coverage/barbs_fixed_rear.mjs'),'region=standard','source='+str(source),'official='+str(ORIGINAL),f'lv={lv}','rep=0',f'n={n}',f'screen={screen}','cells='+str(cf),'dest='+str(dest)]
    subprocess.run(cmd,check=True,capture_output=True)
    seen={(q['key'],q['shell']):q for q in packed(dest)['rows']};summary=[]
    for q in computed['new']:
        k=q['key'],q['shell'];v=seen[k]
        a=max(abs(i-j) for i,j in zip(q['means'],v['means'],strict=True));b=abs(q['se']-v['se']);c=max(abs(i-j) for i,j in zip(q['blocks'],v['blocks'],strict=True))
        if max(a,b,c)>3e-10 or q['policy']!=v['policy']:raise ValueError(('normal entry mismatch',k,lv,di,q['policy'],v['policy'],a,b,c))
        summary.append((lv,di,*k,n,screen,v['changed'],v['reused'],v['policy'],a,b,c))
    for mode in ('off','legacy'):
        folder=root/'new'
        cmd=['node',str(checked/'tier-adventure-days/trial/roll.mjs'),f'levels={lv}',f'days={di}',f'n={n}',f'screen={screen}','seed=870251','train=290117',
             'run=validate-'+mode,'policies=validation','bard=Bard@fixed','keys='+'|'.join([*ids,'Bard@fixed'])]
        subprocess.run(cmd,env={**os.environ,'DND5R_TRIAL_CACHE':str(folder),'DND5R_BARBS':mode},check=True,capture_output=True)
        for r in packed(folder/('validate-'+mode)/f'level-{lv}.json.gz')['rows']:
            selected=seen[r['key'],r['shell']];error=max(abs(x-y) for x,y in zip(r['means'][:6],selected[mode],strict=True))
            if error>3e-10 or selected['policy']!=r['policy']:raise ValueError(('三个模式的正常入口不符',mode,lv,r['key'],r['shell'],error))
    return summary

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--samples',type=int,default=128);p.add_argument('--screen',type=int,default=32);a=p.parse_args()
    out=[]
    for lv,di in ((1,0),(6,9),(15,14),(20,18)):
        out.extend(task(lv,di,a.samples,a.screen));print(lv,flush=True)
    write('barbs-fixed-normal-checks.csv',['等级','冒险日','角色','队伍','确认样本','训练','重投','复用','策略','13项最大误差','配对标准误差误差','八分块最大误差'],out)
