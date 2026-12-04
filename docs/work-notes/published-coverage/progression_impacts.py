"""Compare the completed legality/ward replays against the archived first pass without changing the grade scale."""
import argparse
from collections import defaultdict
from pathlib import Path
from library import HERE,TMP,read,write
from dpr.resource_matrix.model import tier

def compare(new):
    old={ (r['身份'],int(r['Tier'])):r for r in read(TMP/'expanded-confirmed/preview-scores.csv')}
    output=[];reasons=defaultdict(set)
    for r in read(HERE/'spell-growth-final-affected-production.csv'):
        reasons[r['身份'],tier(int(r['等级']))].add(r['归并原因'])
    for r in read(new):
        k=r['身份'],int(r['Tier'])
        if k not in old:continue
        o=old[k];change=float(r['综合定档分'])-float(o['综合定档分'])
        if not reasons[k] and not change and r['主版本']==o['主版本']:continue
        label='／'.join(sorted(reasons[k])) or '全生涯主版变化'
        if not reasons[k] and r['主版本']==o['主版本'] and abs(change)>1e-8:
            raise ValueError(('unexplained score movement',k,change))
        output.append((*k,r['书目条件'],label,o['主版本'],r['主版本'],o['综合定档分'],o['综合档'],r['综合定档分'],r['综合档'],change,o['综合档']!=r['综合档']))
    write('spell-growth-grade-impact.csv',['身份','Tier','书目条件','该阶段的复核来源','首次选版','修正后选版','首次分数','首次档','修正后分数','修正后档','定档分差','实际跨档'],output)
    print(len(output),'stage/source checks;',sum(r[-1] for r in output),'letter changes;',sum(abs(r[-2])>1e-8 for r in output),'numerical changes')
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--scores',type=Path,default=HERE/'scores.csv');compare(ap.parse_args().scores)
