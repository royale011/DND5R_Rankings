"""Reunite disjoint subject partitions of a single official level, preserving every per-draw sum."""
from pathlib import Path
import argparse,json,time
from barbs_base_priority import original,HERE
from barbs_inputs import WORK,packed,save
from barbs_named_engine import sha
from barbs_named_jobs import jdump
from library import TMP

def existing_full(level):
    import os,subprocess
    if os.name!='nt':return False
    cmd="Get-CimInstance Win32_Process -Filter \"Name='node.exe'\" | Select-Object -ExpandProperty CommandLine | ConvertTo-Json -Compress"
    result=subprocess.run(['powershell','-NoProfile','-Command',cmd],capture_output=True,encoding='utf8',errors='replace')
    if result.returncode or not result.stdout.strip():return False
    raw=json.loads(result.stdout);lines=[raw] if isinstance(raw,str) else raw or []
    token='work='+str(WORK)+' group=official region=standard '
    return any(token.lower() in line.lower() and f' lv={level} ' in line and 'barbs_runner.mjs' in line for line in lines if line)

def combine(lv):
    rev=json.loads((WORK/'official-confirmation-plan.json').read_text('utf8'))['revision']
    plans=packed(WORK/'policies/official/standard'/f'level-{lv}.json.gz');order={k:i for i,k in enumerate(plans['subjects'])}
    full=WORK/'batches'/rev/'official/standard'/f'level-{lv}-0-2048.json.gz'
    while not full.with_suffix('.receipt.json').is_file() and existing_full(lv):time.sleep(60)
    a,base=original(lv,'base');b,rest=original(lv,'rest')
    if (set(a['subjects'])&set(b['subjects'])) or (set(a['subjects'])|set(b['subjects']))!=set(order):raise ValueError(('身份拆分不闭合',lv))
    out={**base}
    for key,pos in (('days',lambda r:(r[1],r[3],r[2],order[r[0]])),('fields',lambda r:(r[1],r[2],r[3],r[4],order[r[0]]))):
        vals=base[key]+rest[key];assert len({tuple(row[:4 if key=='days' else 5]) for row in vals})==len(vals)
        out[key]=sorted(vals,key=pos)
    out['simulated']=base['simulated']+rest['simulated'];out['skipped']=base['skipped']+rest['skipped']
    f=WORK/'batches'/rev/'official/standard'/f'level-{lv}-0-2048.json.gz';receipt=f.with_suffix('.receipt.json');root=WORK/'inputs-annotated/official'
    if receipt.is_file() and f.exists():
        previous=packed(f)
        for key in ('days','fields'):
            count=4 if key=='days' else 5
            if {tuple(r[:count]):r for r in previous[key]}!={tuple(r[:count]):r for r in out[key]}:raise ValueError(('分片与整批既有落盘不一致',lv,key))
        return 'equal to full'
    for k in ('absolute','screen','n','start','anchor'):assert rest.get(k)==base.get(k)
    save(f,out)
    inputs=dict(engine=rev,group='official',region='standard',level=lv,n=2048,start=0,absolute=True,anchor='legacy',screen=160,field_screen=128,
                policies=sha(WORK/'policies/official/standard'/f'level-{lv}.json.gz'),world=sha(root/'world.json.gz'),input=sha(root/f'level-{lv}.json.gz'))
    parts={p:sha(HERE/p/'batches'/rev/'official/standard'/f.name) for p in ('base','rest')}
    jdump(receipt,dict(inputs=inputs,output=sha(f),paired=out['simulated'],exact_equal=out['skipped'],partitions=parts))
    return 'signed from disjoint complete parts'

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--levels',type=int,nargs='+',required=True);p.add_argument('--after-bases',action='store_true');a=p.parse_args()
    if a.after_bases:
        while not all((HERE/'results'/f'level-{l}.json.receipt.json').exists() for l in range(11,21)):time.sleep(45)
    for lv in a.levels:print(lv,combine(lv),flush=True)
