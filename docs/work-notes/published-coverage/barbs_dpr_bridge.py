"""Export the paid official utility-card spell career, without assigning it to an unrelated DPR build."""
from collections import Counter
from functools import lru_cache
import csv,gzip
from barbs_inputs import WORK,packed
from barbs_profiles import SPELL,receipt,normalize_profile
from barbs_projection import writer
from library import HERE
from official_func_summary import SUBJECTS

def metric(p):
    on=normalize_profile(p,'on');off=normalize_profile(p,'off');stamp=receipt(p)
    new=set(on['known']);recovered=set(off['known'])-new
    other=(on.get('publication') or {});ch=other.get('chassis') or {};gear=other.get('equipment') or {}
    flags={'prepared':SPELL in new,'free':any(SPELL in (on.get(k) or []) for k in ('free','mastery','arcanum')),
          'chargedItem':'sccEnspelledStaff' in (on.get('gear') or []) or SPELL in (gear.get('spell') or []),
          'other':any(q.get('name')==SPELL for q in ch.get('originalSpells') or []),
          'paid':stamp['policy'] in ('paid','inherited') and SPELL in new,
          'distinct':stamp['policy']=='distinct' and SPELL in new}
    return flags,recovered

def run():
    legal={}
    with gzip.open(HERE/'barbs-eligibility.csv.gz','rt',encoding='utf-8-sig') as f:
        for r in csv.DictReader(f):legal[r['身份'],int(r['等级'])]=(r['普通法表与法系'],r['其他具名资格'])
    spells=('Dissonant Whispers','Magic Missile','Feather Fall')
    features=('prepared','free','chargedItem','other','paid','distinct')
    fields=['身份','本职','等级','准备窗口','装备档','已备下界','已备上界','实际免槽下界','实际免槽上界','具名物品下界','具名物品上界','其他实选来源下界','其他实选来源上界','普通格已支付下界','普通格已支付上界','独立选择下界','独立选择上界',
            *[n+'撤术恢复'+end for n in spells for end in ('下界','上界')],'其他真实恢复法术及份额','普通法表与法系','其他具名资格','输入SHA256']
    from barbs_named_engine import sha
    total=0;free=0;actual=Counter();recover=Counter()
    with writer('official-barbs-dpr-eligibility.csv.gz',fields) as put:
        for lv in range(1,21):
            file=WORK/'inputs-annotated/official'/f'level-{lv}.json.gz';d=packed(file);validated=sha(file);cache={}
            for k,cls in SUBJECTS.items():
                for win in range(4):
                    gear=d['families'][k][win][0];lo=Counter();hi=Counter();extra=set()
                    for ids,w in gear:
                        if w==0:continue
                        rows=[]
                        for i in ids:
                            if i not in cache:cache[i]=metric(d['profiles'][i])
                            rows.append(cache[i])
                        names=set.union(*(r[1] for r in rows));extra|=names-set(spells)
                        for name in [*features,*names]:
                            bits=[f[name] if name in features else name in r for f,r in rows]
                            lo[name]+=w*min(bits);hi[name]+=w*max(bits)
                    if hi['free']:free+=1
                    if hi['prepared']:actual[cls]+=1
                    for name in spells:
                        if hi[name]:recover[name]+=1
                    extras='|'.join(f'{n}={lo[n]:.12g}..{hi[n]:.12g}' for n in sorted(extra) if hi[n])
                    put([k,cls,lv,win,0,*[v for n in (*features,*spells) for v in (lo[n],hi[n])],extras,*legal.get((k,lv),('','')),validated]);total+=1
    assert total==151*20*4
    print(total,'rows; active class/window counts',dict(actual),'free',free,'refund',dict(recover),flush=True)
if __name__=='__main__':run()
