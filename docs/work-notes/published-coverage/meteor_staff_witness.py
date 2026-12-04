"""Two existing meteors, three real targets and at most two independent SCC staff reactions."""
import csv,re
from collections import Counter
from functools import lru_cache
from pathlib import Path
from library import HERE,ROOT,read,write
from dpr.resource_matrix.subclasses.deployment_ex import _meteor_joint,monster,modifier,has_trait

TARGETS=((17,'Archmage'),(17,'Erinyes'),(18,'Death Tyrant'),(19,'Mummy Lord'),(20,'Githyanki Dracomancer'))

def damage_states(enemy):
    """Shared damage: exact-response mask for each target and whether the first
    spell already killed it. No independent per-monster fictional damage rolls."""
    hp=monster(enemy)['hp']['average'];distribution=Counter();raw=_meteor_joint(enemy,None)
    for a,b,p in raw:
        first=(int(b>=hp)<<4)|(int(a>=hp)<<5)
        for c,d,s in raw:
            mask=first|int(b+d>=hp)|(int(b+c>=hp)<<1)|(int(a+d>=hp)<<2)|(int(a+c>=hp)<<3)
            distribution[mask]+=p*s
    assert abs(sum(distribution.values())-1)<1e-10
    return distribution

def solve(mask,q,natural,legendary,cap,policy):
    @lru_cache(None)
    def visit(index,first,second,stock):
        if index==6:
            won=all(mask&(1<<(2*((first>>j)&1)+((second>>j)&1))) for j in range(3))
            return float(won),float(cap-stock)
        j=index%3;wave=index//3
        if wave and mask&(1<<(4+((first>>j)&1))):return visit(index+1,first,second,stock)
        def follow(fail,remaining):
            return (visit(index+1,first|(int(fail)<<j),second,remaining) if not wave else
                    visit(index+1,first,second|(int(fail)<<j),remaining))
        if legendary:return follow(False,stock) # >=2 LRs; either natural or converted success, no reason to spend.
        outright=follow(True,stock)
        may=stock and (policy=='first-then-second' or policy==('first only' if not wave else 'second only'))
        if may:
            reversed0=follow(True,stock-1);retained=follow(False,stock-1)
            after=tuple(q*x+(1-q)*y for x,y in zip(reversed0,retained))
        else:after=follow(False,stock)
        return tuple(natural*x+(1-natural)*y for x,y in zip(outright,after))
    return visit(0,0,0,cap)

def run():
    source=ROOT/'docs/work-notes/dpr-class-matrix/official/deployment-ex.csv';baseline={}
    for r in read(source):
        if r['记录']=='具名路线' and r['身份']=='Wizard' and r['任务']=='双九环流星爆同回合清场':
            baseline[int(r['等级']),r['目标'].split(' × ')[-1].split('（')[0]]=float(r['单场或单回合成功率'])
    rows=[]
    for lv,name in TARGETS:
        m=monster(name);q=max(0,min(1,(19-modifier(m,'dex')-1)/20));nat=q**(2 if has_trait(m,'Magic Resistance') else 1)
        lr=next((int(re.search(r'\((\d+)/Day',r['name'])[1]) for r in m.get('trait',()) if r['name'].startswith('Legendary Resistance')),0)
        assert not lr or lr>=2
        states=damage_states(name);old=baseline[lv,name]
        for cap,policy in ((0,'without'),(1,'first only'),(1,'second only'),(1,'first-then-second'),(2,'first only'),(2,'second only'),(2,'first-then-second')):
            val=count=0.
            for mask,weight in states.items():
                p,cost=solve(mask,q,nat,lr,cap,policy);val+=weight*p;count+=weight*cost
            if not cap and abs(val-old)>1e-9:raise ValueError((name,'old named result failed',val,old))
            rows.append((lv,name,m['hp']['average'],modifier(m,'dex'),has_trait(m,'Magic Resistance'),lr,cap,policy,old,val,val-old,count,'条件EX' if val>=.5 else '该条件未达EX'))
    write('meteor-staff-witness.csv',['等级','XMM敌人（各三名）','每敌HP','敏捷豁免','魔抗','每敌初始传奇抗性','独立支援人数','固定反应策略','原始群灭概率','现群灭概率','增量','平均法杖充能与反应支出数','此具名条件结论'],rows)
    for lv,n in TARGETS:
        group=[r for r in rows if r[1]==n];print(n,*[round(max(r[9] for r in group if r[6]==cap),6) for cap in (0,1,2)],flush=True)
if __name__=='__main__':run()
