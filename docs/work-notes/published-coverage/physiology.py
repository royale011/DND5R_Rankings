"""Playable advancement for non-PHB chassis. Equipment and abilities belong to one career."""
from functools import cache
import re
from casting_book import base_subject,raw_table,numeric,grant_rows,top,slots
from library import CORE,DATA,load,catalogue,plain
from dpr.resource_matrix.model import proficiency
ATTR=("str","dex","con","int","wis","cha")
# Point buy including the chosen three background ability points. The primary
# statistic is advanced before the secondary one, except on a named feat path.
SHEETS={
"Magus":((8,16,14,17,10,8),"int","dex","Arcana Investigation Insight Athletics",8,80),
"Mystic":((8,14,16,17,10,8),"int","dex","Arcana Insight Perception Investigation",6,80),
"Psion":((8,14,16,17,10,8),"int","dex","Arcana Insight Perception Investigation",6,80),
"Pugilist":((17,14,16,8,10,8),"str","str","Athletics Intimidation Perception Survival",8,20),
"Blood Hunter":((13,17,14,14,9,8),"int","dex","Investigation Survival Perception Arcana",8,150),
"Illrigger":((16,10,14,8,8,17),"cha","str","Deception Persuasion Intimidation Athletics",8,120),
"Gunslinger":((8,17,14,10,12,14),"dex","dex","Perception Sleight Insight Investigation",6,80),
"Kindred":((8,16,14,8,10,17),"cha","dex","Deception Persuasion Stealth Insight",8,80),
"Warlord":((8,16,14,12,8,16),"cha","dex","Persuasion Insight Investigation Perception",8,80),
"Monster Hunter":((8,17,14,16,10,8),"int","dex","Investigation Nature Survival Perception",8,150),
"Tamer":((8,14,14,10,12,17),"cha","dex","Animal Handling Nature Survival Perception",6,80),
"Apothecary":((8,14,14,17,12,10),"int","dex","Medicine Nature Arcana Investigation",6,80),
"Captain":((17,10,14,8,8,16),"cha","str","Athletics Persuasion Insight Perception",8,80),
"Champion":((17,14,16,8,10,8),"str","str","Athletics Survival Intimidation Perception",10,80),
"Messenger":((8,17,14,10,12,14),"cha","dex","Stealth Persuasion Survival Perception",8,80),
"Scholar":((8,14,14,17,12,10),"int","dex","Medicine History Investigation Insight",6,80),
"Treasure Hunter":((8,17,14,14,12,10),"dex","dex","Stealth Sleight Investigation Perception",8,80),
"Warden":((16,12,14,8,16,8),"wis","str","Survival Perception Nature Athletics",8,80),
"Ranger (Revised)":((10,17,14,8,16,8),"wis","dex","Survival Perception Nature Stealth",8,150),
"Ranger (Ambuscade)":((10,17,14,8,16,8),"wis","dex","Survival Perception Nature Stealth",8,150)}
SIDEKICKS=("Expert Sidekick","Warrior Sidekick","Spellcaster Sidekick")
SIDE_CREATURES={"Expert Sidekick":("Scout","Guard"),"Warrior Sidekick":("Guard","Wolf"),"Spellcaster Sidekick":("Noble","Priest Acolyte","Scout")}
@cache
def monsters():return {r['name']:r for r in load(DATA/'bestiary/bestiary-xmm.json')['monster']}
def side_template(c):
    name=next((s for s in SIDE_CREATURES[c.cls] if s in c.mode),SIDE_CREATURES[c.cls][0])
    obj=monsters()[name]
    from fractions import Fraction
    assert Fraction(obj['cr'])<=Fraction(1,2) and (c.cls=='Warrior Sidekick' or obj.get('languages'))
    return obj
def side_role(mode):
    return next((s for s in ('healer','mage','prodigy','attacker','defender') if s in mode),'')
@cache
def features(cls):return tuple((l,f['name']) for l,f in base_subject(cls).features)
def attack_stat(c):
    if c.cls in SIDEKICKS:
        r=side_template(c);return 'dex' if r['dex']>=r['str'] else 'str'
    if c.cls=='Illrigger' and c.lv>=2 and c.mode=='魔刃':return 'cha'
    if c.cls=='Champion' and c.mode=='弓射':return 'dex'
    return SHEETS[c.cls][2]
def casting_stat(c):
    if c.cls=='Spellcaster Sidekick':return {'mage':'int','healer':'wis','prodigy':'cha'}.get(side_role(c.mode),'wis')
    if c.cls in SIDEKICKS:return attack_stat(c)
    if c.cls=='Blood Hunter' and 'wis' in c.mode:return 'wis'
    return SHEETS[c.cls][1]
@cache
def scores(cls,lv,mode,feat):
    class Sheet:pass
    c=Sheet();c.cls=cls;c.mode=mode;c.lv=lv
    if cls in SIDEKICKS:row=[side_template(c)[k] for k in ATTR]
    else:row=list(SHEETS[cls][0])
    if cls=='Gunslinger' and '兼修智力' in mode:row=[8,17,14,16,10,8]
    if cls=='Champion' and mode=='弓射':row[0],row[1]=row[1],row[0]
    if cls=='Blood Hunter' and 'wis' in mode:row[3],row[4]=row[4],row[3]
    prime=casting_stat(c);weapon=attack_stat(c);order=list(dict.fromkeys(([prime,weapon] if cls in ('Psion','Mystic','Magus','Tamer','Apothecary','Kindred','Scholar','Spellcaster Sidekick') else [weapon,prime])+['con','wis','dex']))
    gates=sorted({level for level,n in features(cls) if n in ('Ability Score Improvement','Epic Boon','Virtue') and level<=lv})
    for gate in gates:
        pts=1 if gate==feat or gate==19 and cls in ('Blood Hunter','Illrigger','Mystic','Pugilist','Kindred','Monster Hunter','Gunslinger','Magus','Psion') else 2
        limit=30 if gate==19 and pts==1 else 20
        for _ in range(pts):
            ix=next((ATTR.index(n) for n in order if row[ATTR.index(n)]<limit),None)
            if ix is not None:row[ix]+=1
    if lv==20 and cls=='Magus':
        for n in ('int','dex'):row[ATTR.index(n)]=min(23,row[ATTR.index(n)]+2)
    elif lv==20 and cls=='Kindred':
        for n in ('dex','con','wis','cha'):row[ATTR.index(n)]=min(25,row[ATTR.index(n)]+2)
    elif lv==20 and cls=='Pugilist':
        for n in ('str','con'):row[ATTR.index(n)]=min(23,row[ATTR.index(n)]+2)
    return tuple(row)
def hp(c):
    con=c.stat('con')
    if c.cls in SIDEKICKS:
        r=side_template(c);die=int(re.search(r'd(\d+)',r['hp']['formula'])[1])
        return r['hp']['average']+(c.lv-1)*(die//2+1+con)
    h=base_subject(c.cls).obj['hd'];die=h['faces'];n=h.get('number',1)
    return n*die+con+(c.lv-1)*(n*(die//2+1)+con)
def save_profs(c):
    if c.cls in SIDEKICKS:
        r=side_template(c);return set(r.get('save',{}))|({cast} if (cast:={'Warrior Sidekick':'con','Expert Sidekick':'dex','Spellcaster Sidekick':casting_stat(c)}[c.cls]) else set())|({'wis'} if c.cls=='Expert Sidekick' and c.lv>=18 else set())
    return set(base_subject(c.cls).obj.get('proficiency',[]))
def weapon_attacks(c):
    cls=c.cls;l=c.lv
    if cls in SIDEKICKS:
        multi=2 if side_template(c)['name']=='Scout' else 1
        return max(multi,1+(l>=6)+(l>=15)) if cls=='Warrior Sidekick' else multi
    if cls=='Champion' and l>=10:return 3
    if c.source.name=='Herald' and l>=7:return 2
    if cls=='Ranger (Revised)' and any(f['name']=='Extra Attack' and g<=l for g,f in c.source.features):return 2
    return 2 if any(n in ('Extra Attack','Extra attack') and g<=l for g,n in features(cls)) else 1
def armor(c):
    dex=c.stat('dex');t=c.t
    if c.cls in SIDEKICKS:
        r=side_template(c);natural=r['ac'][0];ac=natural['ac'] if isinstance(natural,dict) else natural
        training=16+int(t>=2)+int(t>=3)+2 if c.cls=='Warrior Sidekick' and r['name']=='Guard' else 11+int(t>=2)+dex if r['type'] in ('humanoid',) or isinstance(r['type'],dict) and r['type'].get('type')=='humanoid' else ac
        return max(ac,training)+int(c.cls=='Warrior Sidekick' and c.lv>=10)
    gear=str(base_subject(c.cls).obj.get('startingProficiencies',{}).get('armor',[])).lower()
    if c.cls=='Pugilist':return 12+c.stat('con')
    if c.cls in ('Scholar','Messenger'):
        return max(11+dex,10+dex+c.stat('wis' if c.cls=='Scholar' else 'cha'))
    base=16+int(t>=2)+int(t>=3) if 'heavy' in gear else (13+int(t>=2)+min(2,dex) if 'medium' in gear else 11+int(t>=2)+dex if 'light' in gear else 10+dex)
    if c.cls=='Blood Hunter':return base+(2 if c.mode.endswith('剑盾') else 0)
    if c.cls in ('Magus','Illrigger'):return base+2
    if c.cls=='Monster Hunter' or c.cls=='Champion' and c.source.name=='Sharp-Shooter':return base
    return base+2*int('shield' in gear and c.cls not in ('Ranger (Revised)','Ranger (Ambuscade)'))
def native_skills(c):
    if c.cls in SIDEKICKS:
        r=side_template(c);sk={n.title() for n in r.get('skill',{})}
        extra={'Expert Sidekick':('Investigation','Persuasion','Stealth','Sleight','Insight'),
               'Warrior Sidekick':('Athletics','Perception'),'Spellcaster Sidekick':('Medicine','Arcana')}[c.cls]
        return sk|set(extra)
    return set(SHEETS[c.cls][3].split())
def extra_exp(c,sk):
    cls=c.cls;l=c.lv
    if cls=='Expert Sidekick':return (l>=3 and sk in ('Investigation','Persuasion')) or (l>=15 and sk in ('Stealth','Perception'))
    if cls=='Treasure Hunter':return sk in ('Stealth','Investigation') or l>=9 and sk in ('Sleight','Perception')
    if cls=='Scholar':return l>=3 and sk in ('Medicine','Investigation') or l>=10 and sk in ('History','Insight')
    if cls=='Warlord':return l>=3 and sk=='Persuasion'
    return False

def side_weapon(c,near):
    r=side_template(c);n=r['name'];l=c.lv
    role=side_role(c.mode);crit=19 if c.cls=='Warrior Sidekick' and l>=3 else 20
    flat=c.stat('dex') if c.stat('dex')>=c.stat('str') and (n in ('Noble','Scout','Wolf') or not near) else c.stat('str')
    hit=flat+c.prof+(2 if role=='attacker' else 0);quantity=1;bonus=0;bonusDie=0;edge=0
    if n=='Wolf':
        return dict(name='Bite' if near else '狼无远程动作',hit=hit,dice=1 if near else 0,die=6,flat=flat if near else 0,edge=0,crit=crit,
                    type='piercing',range=5 if near else 0,packTactics=True)
    if n=='Scout':name,die,rng=('Shortsword',6,5) if near else ('Longbow',8,150)
    elif n=='Priest Acolyte':
        flat=c.stat('str') if near else 0;hit=c.stat('str' if near else 'wis')+c.prof;name,die,rng=('Mace',6,5) if near else ('Radiant Flame',6,60)
        quantity=1 if near else 2;bonusDie=4 if near else 0
    elif n=='Noble':name,die,rng=('Rapier',8,5) if near else ('Light Crossbow',8,80)
    elif c.cls=='Warrior Sidekick':name,die,rng=('Longsword',8,5) if near else ('Longbow',8,150)
    else:name,die,rng=('Spear',6,5) if near else ('Light Crossbow',8,80)
    return dict(name=name,hit=hit,dice=quantity,die=die,flat=flat,edge=edge,crit=crit,range=rng,bonusDie=bonusDie,
                type='radiant' if name=='Radiant Flame' else 'piercing' if name not in ('Mace','Longsword') else 'bludgeoning' if name=='Mace' else 'slashing')
