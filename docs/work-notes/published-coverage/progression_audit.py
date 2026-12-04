"""Bound the number of high-rank paid selections reachable at each actual level, independent of the generator."""
from collections import defaultdict
from library import TMP,catalogue,write
from book_parents import register
from prepare import readzip,evidence_identity
from spell_growth import bound
from valda_selective import KEY as GUN,SELECT

def check(root):
    register();ss=catalogue()[0];world=readzip(root/'world.json.gz');history=defaultdict(dict)
    for lv in range(1,21):
        doc=readzip(root/f'level-{lv}.json.gz')
        for who,family in doc['families'].items():
            key=GUN if who==SELECT else evidence_identity(who)
            if key not in ss or not(bound(key) or key==GUN):continue
            ids={i for win in family for stock in win for pack,_ in stock for i in pack}
            for i in ids:
                p=doc['profiles'][i];mode=p['mode']
                rank=max((j for j,x in enumerate(p['slots'],1) if x),default=0)
                paid=tuple(sorted(n for n in p['releasable'] if world['spells'].get(n,{}).get('level',0)>0))
                history[who,mode].setdefault(lv,set()).add((rank,p['prepCapacity'],paid))
    count=0;broken=[]
    for (who,mode),levels in history.items():
        for lv,cards in levels.items():
            for top,cap,paid in cards:
                for rank in range(2,top+1):
                    first=min(i for i,opts in levels.items() if i<=lv and any(mx>=rank for mx,_,_ in opts))
                    before=min((n for mx,n,learned in levels.get(first-1,())),default=0)
                    limit=min(cap,max(0,cap-before)+lv-first+1)
                    chosen=tuple(n for n in paid if world['spells'][n]['level']>=rank)
                    count+=1
                    if len(chosen)>limit:broken.append((who,lv,mode,rank,first,before,cap,limit,len(chosen),' | '.join(chosen)))
    return count,broken

def run():
    rows=[];issues=[]
    for source,new in [('production',False),('final-production',True),('shelves',False),('final-shelves',True),('valda-selective',True)]:
        n,bad=check(TMP/source);rows.append((source,n,len(bad),len({q[0] for q in bad}),len({q[:2] for q in bad})))
        issues.extend((source,*q) for q in bad)
        if new and bad:raise ValueError(('unreachable paid selections in the corrected population',source,bad[:4]))
    write('spell-growth-capacity-audit.csv',['输入组','法表环级上限检查数','超过上限的配置检查','涉及身份','涉及身份等级'],rows)
    write('spell-growth-before-capacity.csv',['原输入组','身份','等级','配法','起算环阶','首次可及等级','先前普通格下界','当前普通格','该环及以上最多几项','实取几项','已知或准备的普通法术'],issues)
    print('direct paid acquisition bounds',rows,flush=True)
if __name__=='__main__':run()
