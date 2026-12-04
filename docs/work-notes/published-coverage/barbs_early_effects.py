"""Count distinct physical changes and verify the old and corrected alias endpoints independently."""
import csv,json,time
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from barbs_early_alias import ROOT as EARLY
from barbs_inputs import packed
from barbs_fixed_service import FIXROOT
from barbs_named_engine import sha
from barbs_projection import writer
from library import TMP,write

@lru_cache(20)
def visit(g,r,l):
    base=TMP/'parity'/g.removeprefix('final-')/'batches/complete'/r
    rows=[];unified=[]
    for j in (0,1):
        seen=packed(base/f'day{j}'/f'level-{l}.json.gz')['rows'];rows.append({(q['key'],q['day'],q['shell']):q for q in seen})
        f=FIXROOT/'results/common'/g/r/f'L{l}'/f'confirmation{j}.json.gz'
        while not f.exists():time.sleep(30)
        unified.append({(q['key'],q['day'],q['shell']):q for q in packed(f)['rows']})
    fields={(k,i,c,h):[pol,a,b] for k,lv,i,c,h,pol,a,b in packed(base/'field0'/f'level-{l}.json.gz')['data']}
    return rows,unified,fields

def run():
    m=json.loads((EARLY/'mapping.json').read_text('utf8'));summary=[];scopes=defaultdict(set)
    with writer('barbs-early-inheritance-witnesses.csv.gz',['组','环境','等级','身份','父职','类型','题号','队伍或分支','预留','确认','旧同卡父职最大误差','前置已统一满编第四席的旧值','正式本职首席值','六项或本项最大绝对差','实选策略改变']) as line:
        for g,r,l,a,c in m['rows']:
            base,old,field=visit(g,r,l);w=m['worlds'][f'{g}|{r}|{l}'];file=EARLY/'final'/w/r/f'L{l}'/(c+'.json.gz');actual=packed(file)
            changed=0;physical=0;tests=0;proofmax=0.;largest=0.;largest_field=0.;selected=0;daydelta=0.
            for j,v in enumerate(actual['days']):
                for suffix,variants in v.items():
                    di,s=map(int,suffix.split('|'));before=base[j][a,di,s];base0=base[j][c,di,s]
                    proof=max(abs(x-y) for x,y in zip(before['means'],base0['means'],strict=True));proofmax=max(proofmax,proof)
                    if before['policy']!=base0['policy'] or proof>2e-10:raise ValueError(('旧卡映射不能还原物理结果',g,r,l,a,c,j,suffix))
                    if s:
                        before=old[j][a,di,s];base0=old[j][c,di,s]
                        after_ref=max(abs(x-y) for x,y in zip(before['means'],base0['means'],strict=True));proofmax=max(proofmax,after_ref)
                        if before['policy']!=base0['policy'] or after_ref>2e-10:raise ValueError(('原卡在新同伴下不同',g,r,l,a,c,j,suffix))
                    q=variants['on'];max6=max(abs(x-y) for x,y in zip(before['means'][:6],q['means'][:6],strict=True));max13=max(abs(x-y) for x,y in zip(before['means'],q['means'],strict=True))
                    switched=before['policy']!=q['policy'];tests+=1;changed+=int(max6>2e-10);physical+=int(max13>2e-10);selected+=switched;largest=max(largest,max6);daydelta+=q['means'][0]-before['means'][0]
                    line([g,r,l,a,c,'日',di,s,'',j,proof,before['means'][0],q['means'][0],max6,switched])
            field_count=0
            for suffix,v in actual['fields'].items():
                i,b,h=map(int,suffix.split('|'));before=field[a,i,b,h];base0=field[c,i,b,h]
                diff=max(abs(x-y) for x,y in zip(before[1:],base0[1:],strict=True));proofmax=max(proofmax,diff)
                if diff>2e-10 or before[0]!=base0[0]:raise ValueError(('原单人岗不同',g,r,l,a,c,suffix))
                for j in (0,1):
                    change=v['on'][j+1]-before[j+1];field_count+=abs(change)>2e-10;largest_field=max(largest_field,abs(change));line([g,r,l,a,c,'岗位',i,b,h,j,diff,before[j+1],v['on'][j+1],abs(change),before[0]!=v['on'][0]])
            yes=bool(changed or field_count);scopes[w,r,l,c].add((a,g))
            summary.append([g,r,l,a,c,tests,changed,physical,field_count,selected,100*largest,100*largest_field,100*daydelta/tests,proofmax,yes,sha(file)])
    write('barbs-early-inheritance-summary.csv',['组','环境','等级','身份','本职','20个场景确认','六项中有改变的确认','13项中有改变的确认','单人岗位改变的确认','冒险日策略改变的确认','日六项最大变化pp','岗位最大变化pp','两队五日均值变化pp','被复用父职的原值最大误差','至少一项实际达成变化','受评本职确认SHA256'],summary)
    print('aliases, unique physical, changes, unchanged',len(summary),len(scopes),sum(r[-2] for r in summary),sum(not r[-2] for r in summary),flush=True)
if __name__=='__main__':run()
