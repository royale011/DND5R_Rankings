"""Source-qualified Cleave candidates with signed primary modifier, paid weapon choice and a second independent attack."""
import re,json
from collections import Counter
from types import SimpleNamespace
from library import HERE,CORE,read,write,catalogue
from characters import PublishedCard,active
from dpr.cleave import cleave_route,geometry,weapon_shares
from dpr.resource_matrix.engine import route_job,node,SEED
from dpr.resource_matrix.model import dice,attack,targets,proficiency
NEW={'Blood Hunter':(.035,.065),'Illrigger':(.08,.20),'Magus':(.025,.055),'Monster Hunter':(.06,.16)}
def extra(s,lv):
    bonus=[];notes=[]
    for r in active(s.key,lv,''):
        if r['kind']!='rider' or r.get('once') or r.get('resource') or r['name']=='Crimson Rite':continue
        if r.get('on') not in ('weaponHit','weaponOrUnarmedHit','meleeWeaponHit'):continue
        if r.get('condition') not in ('',None,'proficientWeapon'):continue
        v=r.get('amount')
        if r.get('scales'):
            v=next((z for t,z in sorted(r['scales'].items(),key=lambda x:-int(x[0])) if lv>=int(t)),v)
        match=re.fullmatch(r'(\d+)d(\d+)',str(v))
        if match:bonus.extend(dice(int(match[1]),int(match[2])));notes.append(r['name'])
    return bonus,notes
def build():
    engine={};jobs=[];plan=[]
    def put(job):
        sig=json.dumps(job,sort_keys=True,separators=(',',':'))
        if sig not in engine:engine[sig]=len(jobs);jobs.append(job)
        return engine[sig]
    for s in catalogue()[0].values():
        if s.group in ('官方','EGW对照','旧中文档案对照') or s.mapped:continue
        if s.cls not in (*NEW,'Fighter','Barbarian','Ranger','Paladin'):continue
        for lv in range(1,s.limit+1):
            if s.cls in CORE and lv<3:continue
            c=PublishedCard(s.cls,lv,key=s.key);riders,why=extra(s,lv)
            if s.cls in CORE and not riders:continue # common route already included in contemporary official parent
            mod=max(c.stat('str'),c.stat('dex'))
            if s.cls=='Magus':mod=c.stat('dex') # swap starting Dex/Str, keep the actual Int advancements
            if s.cls=='Paladin':mod=c.stat('str')
            if mod<1:continue
            corr=c.stat('int') if s.cls=='Monster Hunter' and lv>=5 else 0
            aims=targets()[lv,'close_aoe'];pb=proficiency(lv);attacks=c.attacks
            chances=NEW[s.cls] if s.cls in NEW else weapon_shares(s.cls,lv,SimpleNamespace(name=s.name),'ordinary')
            if s.cls=='Blood Hunter' and 'Lycan' in s.name:chances=tuple(v*.5 for v in chances)
            if s.cls=='Illrigger' and s.obj.get('shortName')=='Painkiller':chances=(.12,.30)
            for j,(name,faces,reach) in enumerate((('Greataxe',12,5),('Halberd',10,10))):
                share=chances[j]
                if not share:continue
                plain=attack(dice(1,faces),mod+corr,pb+mod+corr)
                added=riders.copy();rite=(s.cls=='Blood Hunter' and lv>=2)
                if rite:added+=dice(1,4+2*sum(lv>=q for q in (5,11,17)))
                candidate=attack(plain['dice']+added,mod+corr,pb+mod+corr)
                def simulate(e):
                    route=cleave_route(name,e,mod,attacks,reach,weapon=name,secondary=e)
                    return put(route_job(s.cls,lv,'close_aoe',route,aims))
                normal=simulate(plain);specific=simulate(candidate)
                plan.append((s,lv,name,share,geometry()[j],normal,specific,rite,' / '.join(why)))
    results=[]
    for i in range(0,len(jobs),320):results.extend(node(jobs[i:i+320],8192,SEED))
    out=[]
    for s,lv,w,share,geo,i,j,rite,notes in plan:
        t=targets()[lv,'close_aoe'];den=t['count']*t['hp']
        bare=results[i][1]/den;with_rider=results[j][1]/den
        # Rite uses a bonus action and irreducible HP; a specific target mark and
        # spent seals on the first enemy never get copied to the secondary foe.
        normal=(bare+with_rider)/2 if rite else with_rider
        out.append((s.key,lv,w,share,geo,100*bare,100*normal,100*with_rider,'已有同本职横扫基础' if s.cls in CORE else '独立重武配置',
                    ('同一把已启用猩红仪式的武器，按准备窗另一半无仪式' if rite else notes)))
    write('cleave-published-cases.csv',['身份','等级','武器','重武路径份额','可兑现阵形份额','无子职附伤%','N第二目标%','own第二目标%','与母职关系','来源或成本'],out)
    print(len(out),'weapon/level choices;',len(jobs),'distinct official dice paths')
if __name__=='__main__':build()
