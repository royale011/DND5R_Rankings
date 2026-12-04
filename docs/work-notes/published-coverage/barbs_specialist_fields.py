"""Give unchanged SCC arms the actual specialist field endpoints only after all fixed solo cards pass."""
from pathlib import Path
import json
from collections import defaultdict
from barbs_named_engine import sha
from barbs_named_jobs import SPEC,LROOT,jdump
from barbs_inputs import WORK,packed,save
from barbs_profiles import normalize_profile
from library import TMP,write
import time

FIELDS=('known','free','mastery','arcanum','shortBook','longBook','flex','ritual','releasable')
def eligible(p):
    q=normalize_profile(p,'on')
    pub=q.get('publication') or {}
    gear=pub.get('equipment') or {}
    chassis=pub.get('chassis') or {}
    return (any('Silvery Barbs' in (q.get(f) or []) for f in FIELDS)
            or 'sccEnspelledStaff' in (q.get('gear') or [])
            or 'Silvery Barbs' in (gear.get('spell') or [])
            or any(r.get('name')=='Silvery Barbs' for r in chassis.get('originalSpells') or []))


def run():
    root=TMP/'specialist-actions';plan=json.loads((root/'affected.json').read_text('utf8'));jobs=defaultdict(set)
    for t in plan['tasks']:
        if t['kind']=='field0':jobs[t['lv'],t['env']].add(t['key'])
    totals=[];pending=[]
    for lv in sorted({l for l,r in jobs}):
        original=TMP/'parity/production'/f'level-{lv}.json.gz';source=root/'production'/f'level-{lv}.json.gz'
        if sha(original)!=sha(source):raise ValueError(('人物输入不符',lv))
        data=packed(original)
        for (l,region),keys in jobs.items():
            if l!=lv:continue
            for key in keys:
                ids={i for win in data['families'][key] for gear in win for available,w in gear if w>0 for i in available}
                if any(eligible(data['profiles'][i]) for i in ids):raise ValueError(('单人岗位需实投开关',lv,key))
                totals.append((key,lv,region,len(ids),'本人无准备、赠予、免槽施放、法杖或同书施放入口'))
            pending.append((lv,region,keys))
    write('barbs-specialist-field-access.csv',['身份','实际等级','环境','正权重不同人物卡','银光开关依据'],totals)
    while pending:
        missing=[]
        for lv,region,keys in pending:
            f=root/'production/measured/on'/region/'field0'/f'level-{lv}.json.gz'
            if not f.is_file():missing.append((lv,region,keys));continue
            d=packed(f);assert d['n']==512 and d['seeds']==[1512201,8804107]
            out=[r for r in d['data'] if r[0] in keys]
            if set(r[0] for r in out)!=keys:raise ValueError(('缺少新岗位',lv,region))
            dest=LROOT/'specialist-fields'/region/f'level-{lv}.json.gz'
            save(dest,{'source':sha(f),'engine':plan['engine'],'rows':out,'n':d['n'],'seeds':d['seeds'],'training':d['training']})
        pending=missing
        if pending:time.sleep(45)
    jdump(LROOT/'specialist-fields-complete.json',{'rows':len(totals),'scopes':len(jobs),'source':sha(root/'affected.json')})

if __name__=='__main__':run()
