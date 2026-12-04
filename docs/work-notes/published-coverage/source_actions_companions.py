"""Enumerate legal Tamer bodies and Spell Swap in the companion's printed state."""
from collections import Counter,defaultdict
from fractions import Fraction
from functools import cache
import re
from books import archive
from library import DATA,ROOT,DROPS,read,sha,write,walk,plain
from casting_book import base_subject
from dpr.resource_matrix.model import spell_data

SIZES={"T":0,"S":1,"M":2,"L":3,"H":4,"G":5}
SIZE_NAMES={"Small":1,"Medium":2,"Large":3,"Huge":4}
OWN="HelianasGuidetoMonsterHunting"
REMOVED={"Regeneration","Rejuvenation","Legendary Resistance","Spellcasting","Innate Spellcasting","Summon Demon","Split","Create Specter","Create Spectre"}
ROWSPELL=re.compile(r'\{@spell\s+([^}|]+)(?:\|[^}]*)?}',re.I)
CORE_SOURCE=('XMM','XPHB','XDMG','MPMM','MM','PHB','DMG')


def crval(value):
    if isinstance(value,dict):value=value.get('cr')
    if value is None or '\u2014' in str(value):return None
    if str(value)=='½':return Fraction(1,2)
    try:return Fraction(str(value))
    except (ValueError,ZeroDivisionError):return None


@cache
def limits(level):
    tamer=base_subject('Tamer')
    summary=next(t['rows'] for _,f in tamer.features if f['name']=='Tamer Companion Summary' for t in walk(f) if t.get('type')=='table')
    row=summary[level-1]
    return int(row[1]),SIZE_NAMES[row[2]],crval(row[3]),row[4:]


@cache
def creatures():
    shelf=defaultdict(list)
    for src,classes in archive()[0].items():
        for (kind,name,_,_),(r,path) in classes.items():
            if kind!='monster' or (src not in (DROPS,OWN) and not path.is_relative_to(DATA)):continue
            if not r.get('type') or not r.get('size') or not r.get('hp') or r.get('reprintedAs'):continue
            typ=r['type'];kind=typ.get('type','') if isinstance(typ,dict) else typ
            if kind in ('humanoid','giant') or isinstance(typ,dict) and typ.get('swarmSize'):continue
            cr=crval(r.get('cr'))
            if cr is None or cr>6:continue
            sizes=[SIZES[x] for x in r['size'] if x in SIZES]
            # A variable-size creature may enter play in its actual, unaltered
            # printed size. No Polymorph/size-changing magic may unlock it.
            if not sizes:continue
            shelf[name].append((src,r,path,cr,min(sizes)))
    result={}
    for name,versions in shelf.items():
        preferred=next((v for s in CORE_SOURCE for v in versions if v[0]==s),None)
        if not preferred:
            # Adventure-specific bodies remain separate records; a named NPC
            # never becomes guaranteed simply because it is in the official index.
            for v in versions:result[(name,v[0])]=v
        else:result[(name,preferred[0])]=preferred
    return result


def monster_spells(r):
    result={}
    for s in r.get('spellcasting',[]):
        if 'coven' in s['name'].casefold():continue
        def visit(x):
            if isinstance(x,str):
                for n in ROWSPELL.findall(x):
                    result[n]=x
            if isinstance(x,list):
                for v in x:visit(v)
            if isinstance(x,dict):
                for v in x.values():visit(v)
        for k,v in s.items():
            if k in ('headerEntries','footerEntries','name','shortName','displayAs','ability','hidden','type'):continue
            visit(v)
    return result


@cache
def eligible(level):
    count,size,cr,train=limits(level)
    return {key:v for key,v in creatures().items() if v[3]<=cr and v[4]<=size}


def training(level,cr):
    row=limits(level)[3]
    index=0 if cr<=Fraction(1,2) else int(cr)
    q=str(row[index])
    if '/' not in q:return (0,0)
    return tuple(map(int,q.split('/')))


def max_spell_rank(level):
    from casting_book import slots,top
    return top(slots(base_subject('Tamer').key,level))


@cache
def spell_shelf(name,source,level):
    if level<2:return {}
    record=eligible(level).get((name,source))
    if not record:return {}
    rank=max_spell_rank(level);out={}
    for n,spell_ref in monster_spells(record[1]).items():
        actual=spell_data().get(n)
        if actual and actual[0].get('level',10)<=rank:
            out[n]=(actual[0]['level'],spell_ref)
    return out


# One actual body for each sheet at each level, chosen independently of an
# encounter or of whether the next check is a skill test or social encounter.
# At replacement obtain the new body in play, pay the vessel, and complete a
# long rest. The initial bonded companion is already supplied at level 1.
def companion_choice(level,mode):
    if "侦察" in mode:
        return ("Sprite","XMM")
    if "作战" in mode:
        return ("Pseudodragon","XMM") if level<5 else ("Dryad","XMM")
    return ("Pixie","XMM")


def profile(level,name,source):
    r=eligible(level)[name,source][1]
    return dict(name=name,source=source,maximumActive=1 if level<20 else "threeOnlyDuringHorde",hp=r.get('hp'),ac=r.get('ac'),size=r['size'],physicalActions=[a.get('name') for a in r.get('action',[]) if a.get('name') not in REMOVED and (level>=5 or a.get('name')!='Multiattack')],canCast=False,known=spell_shelf(name,source,level),training=training(level,crval(r['cr'])),PB=2+(level-1)//4)


def export():
    rows=[];rates=[];control=[]
    for lv in range(1,21):
        ok=eligible(lv);caster=0;options=set()
        for (n,src),(_,r,file,cr,size) in ok.items():
            sp=monster_spells(r);actual=spell_shelf(n,src,lv) if sp else {}
            for q in actual:options.add(q)
            if actual:caster+=1
            if sp or (n,src) in [companion_choice(lv,mode) for mode in ('侦察','作战','支援')]:
                rows.append((lv,n,src,str(cr),r['size'],*training(lv,cr),len(sp),len(actual),' / '.join(sorted(actual)),' / '.join(sorted(set(sp)-set(actual))),sha(r)))
        rates.append((lv,*limits(lv)[:3],len(ok),caster,len(options),max_spell_rank(lv)))
        for mode in ('侦察','作战','支援'):
            n,src=companion_choice(lv,mode);p=profile(lv,n,src)
            control.append((lv,mode,n,src,p['training'],p['PB'],p['hp']['average'],' / '.join(p['physicalActions']),' / '.join(sorted(p['known']))))
    write('source-effects-tamer-options.csv.gz',['级','生物','来源','CR','尺寸','训练次数','额外生命骰','印有法术','当前可施展数','当前准用','超当前环位或尚未解锁','生物指纹'],rows)
    write('source-effects-tamer-limits.csv',['级','可结契数','尺寸索引','最大CR','合格生物数','此时提供可施展法术的生物数','其法术并集只供检索','角色环位上限'],rates)
    write('source-effects-tamer-cards.csv',['级','对照配置','在场同伴','来源','训练/额外生命骰','主人PB','未训练生命值','可选行动','换入角色已知且有槽'],control)
    return len(rows),rates[-1]


if __name__=="__main__":
    print(export())

