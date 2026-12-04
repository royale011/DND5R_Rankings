"""Trace every actual class and subclass object in the local WotC UA collection to a live identity or version decision."""
from collections import defaultdict,Counter
from pathlib import Path
from functools import cache
from library import catalogue,read,write,UA,ROOT,DATA,load,norm
from tools.rebuild_official_review_checklist import Row,canonical_name
def canonical(owner,nm):
    v=Row('- [ ]',(owner+' - ' if owner else '')+nm,nm,'UA','')
    return canonical_name(v)
def trace():
    ss=catalogue()[0];known=defaultdict(list);equiv=defaultdict(list);raw=defaultdict(list)
    for k,s in ss.items():
        if s.mapped or s.branch:continue
        own='' if s.base else s.cls
        for n in (s.name,s.obj.get('shortName','')):
            if n:
                known[canonical(own,n)].append(k)
                equiv[own,norm(n.replace(' (UA)','')).casefold()].append(k)
    for folder in ('class','subclass','collection'):
        for p in sorted((UA/folder).glob('*.json')):
            for kind in ('class','subclass'):
                for r in load(p).get(kind,[]):
                    who=r.get('className','');n=r['name'];src=r['source'];raw[kind,who,n,src].append((r,p))
    checked=[];unknown=[]
    for (typ,cls,n,src),records in sorted(raw.items()):
        r,p=records[0]
        exact=[s.key for s in ss.values() if s.source==src and (s.name==n or s.obj.get('shortName')==r.get('shortName') and r.get('shortName')) and (s.cls==cls or typ=='class' or cls=='Generic') and not s.mapped]
        dest=exact or known.get(canonical(cls,n),[]) or equiv.get((cls,norm(r.get('shortName',n).replace(' (UA)','')).casefold()),[])
        if exact:reason='现行同来源或多本职映射'
        elif r.get('reprintedAs'):reason='源对象具名后继';dest+=[] if dest else [str(v) for v in r['reprintedAs']]
        elif dest:reason='项目同谱系已有现行版本'
        elif r.get('isReprinted'):reason='原档明确标为重印'
        elif cls=='Generic' and 'Strixhaven' in src:reason='斯翠海文公共底稿，按十三个实际本职入口测'
        elif n=='Theurgy (UA)' and src=='UAWizardRevisited':reason='现行原型按每个可选牧师领域独立测';dest=[k for k,s in ss.items() if s.mapped]
        elif n=='Gunsmith' and src=='UAArtificer':reason='项目淘汰 2017 UA 旧奇械师底盘，沿用重评清单的版次规则'
        elif n=='Prestige Class: Rune Scribe':reason='原规则为有先决条件的五级威望职业，详见公开清单的历来范围约定'
        elif n=='Purple Dragon Knight':reason='同谱系 FRHoF 正式版';dest=['Fighter/Banneret/FRHoF']
        elif n in ('Warrior of the Four Elements','Warrior of the Hand'):reason='2024 PHB 武僧开发稿，由正式子职取代';dest=['Monk/Warrior of the '+('Elements' if 'Elements' in n else 'Open Hand')+'/XPHB']
        else:reason='独立核对';unknown.append((cls,n,src,p.relative_to(ROOT).as_posix()))
        checked.append((typ,cls,n,src,reason,' | '.join(dict.fromkeys(dest)),p.relative_to(ROOT).as_posix()))
    write('ua-version-coverage.csv',['类型','本职','源名称','UA版本','处理依据','可追溯身份或后继','源文'],checked)
    return unknown
if __name__=='__main__':
    un=trace()
    print(len(un),'manual cases')
    for item in un:print(' / '.join(item[:3]))
