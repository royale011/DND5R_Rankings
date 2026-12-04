"""Inventory actual paid and free preparations after the named-source and early-inheritance replacements."""
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
import csv,gzip,json
from barbs_inputs import WORK,packed
from barbs_named_jobs import LROOT
from barbs_profiles import SPELL,normalize_profile
from barbs_projection import writer
from library import HERE,TMP,write

def rows(path):
    with gzip.open(path,'rt',encoding='utf-8-sig') as f:yield from csv.DictReader(f)

def sources():
    m=json.loads((WORK/'early-inheritance/mapping.json').read_text('utf8'))
    early={(g,r,lv,k):base for g,r,lv,k,base in m['rows']}
    specific={}
    for label in json.loads((LROOT/'source-layers/expected.json').read_text('utf8'))['sources']:
        cfg=json.loads((LROOT/'source-layers'/f'{label}-input.json').read_text('utf8'))
        for g,r,lv,k,kind in cfg['rows']:specific[g,r,lv,k]=(label,Path(cfg['inputs'][g]))
    return early,specific

def carrier(p):
    q=normalize_profile(p,'on');pub=q.get('publication') or {};gear=pub.get('equipment') or {};ch=pub.get('chassis') or {}
    return (SPELL in (q.get('known') or []),
        any(SPELL in (q.get(k) or []) for k in ('free','arcanum','mastery')),
        'sccEnspelledStaff' in (q.get('gear') or []) or SPELL in (gear.get('spell') or []) or any(r.get('name')==SPELL for r in ch.get('originalSpells') or []))

@lru_cache(9)
def compact(path,lv):
    x=packed(path/f'level-{lv}.json.gz');fn=x['families'];a=[carrier(v) for v in x['profiles']];q={}
    for k,choices in fn.items():
        for win,stocks in enumerate(choices):
            lo=[0.]*3;hi=[0.]*3
            for g,menu in enumerate(stocks):
                for profiles,w in menu:
                    share=w*x['gearWeights'][g];bits=[a[i] for i in profiles]
                    for j in range(3):lo[j]+=share*min(b[j] for b in bits);hi[j]+=share*max(b[j] for b in bits)
            q[k,win]=tuple(lo+hi)
    return q

def run():
    early,spec=sources();summary=defaultdict(lambda:[0,0,0]);alias=0
    official=WORK/'inputs-annotated/official';old={};names=defaultdict(set)
    for row in rows(HERE/'barbs-preparations.csv.gz'):
        g=row['输入组'];k=row['身份'];lv=int(row['等级']);win=int(row['准备窗口']);old[g,k,lv,win]=float(row['新卡常备下界']),float(row['新卡常备上界'])
    plan=json.loads((WORK/'published-confirmation-plan.json').read_text('utf8'))['jobs']
    jobs=[('official','standard',l,2048) for l in range(1,21)]+plan+[('final-selective','standard',l,512) for l in range(1,21)]
    with writer('barbs-current-preparations.csv.gz',['组','环境','身份','实际等级','准备窗','原卡已备下界','原卡已备上界','现行已备下界','现行免槽下界','现行具名物品或其他来源下界','现行已备上界','现行免槽上界','现行具名物品或其他来源上界','物理来源','继承本职']) as put:
        for g,r,lv,n in sorted(jobs,key=lambda q:(q[2],q[0],q[1])):
            loc=official if g=='official' else TMP/'parity'/g.removeprefix('final-')
            d=compact(loc,lv);core=compact(official,lv)
            if g=='official':roster={k for k,window in d}
            else:
                f=loc/'batches/complete'/r/'day0'/f'level-{lv}.json.gz'
                # Old policies give the same legal source roster before the new absolute has finished.
                if f.is_file():roster={v['key'] for v in packed(f)['rows']}
                else:roster=set(packed(WORK/'policies'/g/r/f'level-{lv}.json.gz')['subjects'])
            for k in sorted(roster|{'Bard@fixed'}):
                source,base='本组当前卡','';key=(g,r,lv,k)
                if k=='Bard@fixed':source,base='标准固定第四席','Bard'
                elif key in early:source,base='已核印刷能力与全卡完全继承',early[key]
                elif key in spec:source,folder=spec[key]
                flags=[]
                for win in range(4):
                    value=core[base,win] if base else compact(folder,lv)[k,win] if key in spec else d[k,win]
                    prior=old.get((g,'Bard' if k=='Bard@fixed' else k,lv,win))
                    if prior is None:
                        prev=d['Bard' if k=='Bard@fixed' else k,win];prior=prev[0],prev[3]
                    put([g,r,k,lv,win,*prior,*value,source,base]);flags.append(value)
                row=summary[g,r];row[0]+=1;row[1]+=any(v[3]>0 for v in flags);row[2]+=any(v[4]>0 for v in flags)
                if any(v[3]>0 for v in flags):names[g,r].add(k)
                if key in early:alias+=1
    write('barbs-current-access-coverage.csv',['输入组','环境','身份等级合计（含必要对照）','确有常备的身份等级','确有常备的不同身份','确有免费施放的身份等级'],[(g,r,*v[:2],len(names[g,r]),v[2]) for (g,r),v in sorted(summary.items())])
    print('current preparation windows, inherited identity coordinates',sum(v[0] for v in summary.values())*4,alias)
if __name__=='__main__':run()
