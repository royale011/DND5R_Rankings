"""Book-qualified spell access, leveling, and preparation choices."""
from collections import defaultdict
from functools import cache
import re
from library import catalogue,plain,walk,ROOT,CORE,load,DATA
from books import scope,archive,book_spells,optional_shelves
from dpr.resource_matrix.model import spell_data

FAMILIES=("rescue","defense","control","counter","help","movement","recon","talk","explore","supply","campaign","area","damage")
# Illustrative tiebreaks among equally useful legal spells. Within a type, reserve
# breadth before buying a second way to do the same job. These names grant no access.
PRIORITY={
"rescue":("Healing Word","Cure Wounds","Holy Nova","Mass Healing Word","Heal","Mass Cure Wounds","Mass Heal","Power Word Heal","Aura of Vitality","Healing Spirit","Prayer of Mending","Prayer of Healing"),
"defense":("Shield","Absorb Elements","Armor of Agathys","Death Ward","Tortoise Shell","Mirror Image","Divine Shield","Foresight"),
"control":("Web","Entangle","Command","Hypnotic Pattern","Hold Person","Plant Growth","Wall of Force","Wall of Stone","Banishment","Forcecage","Maze","Hold Monster","Slow","Polymorph"),
"counter":("Counterspell","Dispel Magic","Silence","Buzzing Bee","Insidious Rhythm","Antimagic Field"),
"help":("Bless","Guidance","Faerie Fire","Haste","Aid","Enhance Ability","Greater Invisibility","Beacon of Hope"),
"movement":("Misty Step","Fly","Dimension Door","Freedom of Movement","Longstrider","Water Breathing","Vortex Warp","Passwall","Jump"),
"recon":("Find Familiar","Detect Magic","Speak with Animals","Arcane Eye","Clairvoyance","Speak with Dead","Scrying","Hindsight","Commune with Nature","Locate Object","Divination","Detect Thoughts"),
"talk":("Suggestion","Zone of Truth","Comprehend Languages","Tongues","Mass Suggestion","Disguise Self","Pinky Swear","Charm Person","Quick Clothier"),
"explore":("Pass without Trace","Invisibility","Knock","Spider Climb","Gaseous Form","Arcane Lock","Find the Path","Locate Creature"),
"supply":("Goodberry","Create or Destroy Water","Create Food and Water","Conjure Tools","Fabricate","Stone Shape","Mending","Creation"),
"campaign":("Sending","Revivify","Raise Dead","Teleport","Plane Shift","Gate","Wish","Transport via Plants","Teleportation Circle","Word of Recall","Resurrection","True Resurrection"),
"area":("Fireball","Spirit Guardians","Conjure Minor Elementals","Meteor Swarm","Shatter","Synaptic Static","Sticks to Snakes","Astral Flood","Lightning Bolt","Chain Lightning","Cone of Cold","Ice Storm","Conjure Barrage","Conjure Volley","Conjure Animals"),
"damage":("True Strike","Eldritch Blast","Fire Bolt","Magic Missile","Guiding Bolt","Scorching Ray","Chromatic Orb","Disintegrate","Steel Wind Strike","Void Star","Searing Orb"),
}
FAMILIES_ORDER=("damage","rescue","control","defense","area","recon","counter","movement","help","campaign","explore","talk","supply")
def normalize(name):return name.split('|')[0].split('#')[0].strip().casefold()
NAMES={n.casefold():n for n in spell_data()}
def uid(value,books):
    bits=value.split('#')[0].split('|');n=bits[0].strip()
    if len(bits)>1 and bits[1].lower() not in ('phb','xphb','tce','xge','') and bits[1].casefold() not in {b.casefold() for b in books}:
        # A printed grant is itself authority for referencing a named other book.
        obj=source_spell(n,bits[1])
        if obj:return obj['name']
    return NAMES.get(n.casefold(),next((q for b in sorted(books) for q in book_names(b) if q.casefold()==n.casefold()),n))
@cache
def book_names(b):return tuple(n for (k,n,_,_) in archive()[0].get(b,{}) if k=='spell')
@cache
def source_spell(n,b):
    ss=archive()[0];key=next((i for i in ss if i.casefold()==b.casefold()),None)
    if key:
        return next((v[0] for (k,nm,_,_),v in ss[key].items() if k=='spell' and nm.casefold()==n.casefold()),None)
def lookup(name,sources=()):
    for src in sorted(sources):
        v=source_spell(name,src)
        if v:return v
    return spell_data().get(name,(None,()))[0]

def branches(s):
    rec=catalogue()[0][s.mapped].obj if s.mapped else s.obj
    pool=rec.get('additionalSpells',[])
    if isinstance(pool,dict):pool=[pool]
    if not pool:return ('',)
    if len(pool)==1:return (pool[0].get('name',''),)
    return tuple(str(r.get('name',i)) for i,r in enumerate(pool))

def listed(node):
    if isinstance(node,str):
        if '=' not in node:yield node
    elif isinstance(node,list):
        for x in node:yield from listed(x)
    elif isinstance(node,dict):
        if 'choose' in node:
            # A choice of a named list is not all of that list.
            chosen=node['choose']
            if isinstance(chosen,dict) and chosen.get('from'):
                yield from chosen['from'][:int(chosen.get('count',node.get('count',1)))]
        else:
            for k,v in node.items():
                if k not in ('name','ability','resourceName'):yield from listed(v)

@cache
def grant_rows(key,branch=''):
    s=catalogue()[0][key];rec=catalogue()[0][s.mapped].obj if s.mapped else s.obj
    groups=rec.get('additionalSpells',[]) or []
    if isinstance(groups,dict):groups=[groups]
    if len(groups)>1:
        ix=branches(s).index(branch) if branch in branches(s) else 0;groups=[groups[ix]]
    out=[];books=scope(s)
    def add(lv,typ,value):
        n=uid(value,books);r=lookup(n,books)
        if r:out.append((lv,typ,n))
    for group in groups:
        for kind,t in group.items():
            if kind not in ('prepared','known','innate','expanded') or not isinstance(t,dict):continue
            for when,thing in t.items():
                mat=re.fullmatch(r'(s)?(\d+)|_',str(when))
                if not mat:continue
                lv=int(mat[2] or 1)
                if mat[1]:
                    full=s.cls in ('Cleric','Druid','Wizard','Bard','Warlock','Sorcerer','Psion','Apothecary')
                    lv=2*lv-1 if full else max(1,4*lv-3)
                if not s.base:lv=max(3,lv)
                typ={'prepared':'always','known':'always','innate':'free','expanded':'list'}[kind]
                for v in listed(thing):add(lv,typ,v)
    # An explicit printed domain table is authoritative even when additionalSpells
    # was omitted by the converter. Reading the actual table avoids a class-list leak.
    if not out:
        for lv,f in s.features:
            for t in walk(f.get('entries',[])):
                if t.get('type')!='table' or not t.get('rows') or not any('spell' in str(k).lower() for k in t.get('colLabels',[])):continue
                for row in t['rows']:
                    if not isinstance(row,list) or len(row)<2:continue
                    level=re.match(r'\d+',str(row[0]))
                    if not level:continue
                    for n in re.findall(r'\{@spell ([^}]+)}',str(row[1:])):add(max(3,int(level[0])),'list' if s.cls=='Warlock' and s.obj.get('classSource')=='PHB' else 'always',n)
    if s.branch:
        for lv,f in s.features:
            if f['name'] not in ('Revealed Arcana','Unsealed Arcana'):continue
            for o in walk(f['entries']):
                if o.get('name')!=s.branch:continue
                for n in re.findall(r'\{@spell ([^}]+)}',str(o)):
                    n=n.replace('branding smite','Shining Smite');add(lv,'onceSlot' if lv==7 else 'free',n)
    return tuple(dict.fromkeys(out))
@cache
def base_subject(cls):
    return next(s for s in catalogue()[0].values() if s.base and s.cls==cls)
def raw_table(s,lv,what):
    for g in s.obj.get('classTableGroups',[])+s.obj.get('subclassTableGroups',[]):
        labs=g.get('colLabels',[])
        for j,label in enumerate(labs):
            if what.casefold() in str(label).casefold() and len(g.get('rows',[]))>=lv:
                return g['rows'][lv-1][j]
    return None
def numeric(v):
    if isinstance(v,(int,float)):return int(v)
    if isinstance(v,dict):
        if 'value'in v:return int(v['value'])
        if v.get('toRoll'):return int(v['toRoll'][0].get('faces',0))
    n=re.search(r'\d+',str(v));return int(n[0]) if n else 0

@cache
def slots(key,lv,mode=''):
    s=catalogue()[0][key]
    row=base_subject(s.cls);options=[s.obj,row.obj] if not s.base else [row.obj]
    if s.branch:
        rank=min(4,1+sum(lv>=n for n in (7,13,19)))
        count=0 if lv<3 else 1 if lv<6 else 2
        return tuple(count if i==rank else 0 for i in range(1,rank+1))
    for r in options:
        if r is s.obj and not s.base and lv<3:continue
        for g in [*r.get('classTableGroups',[]),*r.get('subclassTableGroups',[])]:
            if len(g.get('rowsSpellProgression',[]))>=lv:
                return tuple(g['rowsSpellProgression'][lv-1])
            if len(g.get('rows',[]))>=lv and any('1st|spells' in str(n).casefold() for n in g.get('colLabels',[])):
                return tuple(numeric(v) for v in g['rows'][lv-1])
    if s.cls in ('Warlock','Apothecary'):
        n=numeric(raw_table(row,lv,'Spell Slots'));rank=numeric(raw_table(row,lv,'Slot Level'))
        return tuple(n if i==rank else 0 for i in range(1,rank+1))
    return ()
def top(slots):return max((i for i,x in enumerate(slots,1) if x>0),default=0)
@cache
def legal_list(key,mode='',related=False):
    s=catalogue()[0][key];base=base_subject(s.cls)
    owns=scope(s,related)|{base.source}
    identities={s.cls}
    if s.cls=='Spellcaster Sidekick':
        identities=({'Bard','Warlock'} if 'prodigy' in mode else {'Wizard'} if 'mage' in mode else {'Cleric','Druid'})
    if s.cls=='Ranger (Revised)':identities={'Ranger'}
    if s.branch:identities={'Warlock'}
    printed=s.obj.get('subclassSpells',[])
    identities.update(r['className'] for r in printed if isinstance(r,dict) and r.get('className'))
    out={n for n,(r,classes) in spell_data().items() if classes&identities}
    for n in base.obj.get('classSpells',[]):
        if isinstance(n,str):out.add(uid(n,owns))
    for n in printed:
        if isinstance(n,str):out.add(uid(n,owns))
    for book in sorted(optional_shelves(s,related)):
        for cls in identities:out.update(book_spells(book,cls))
    return frozenset(out)

@cache
def theurgy_book(key,lv,branch='',sheet='混合卡'):
    s=catalogue()[0][key];assert s.mapped
    # Only actual prepared/domain spell list entries. Separate free-use features
    # are gained at their mapped class level and do not delay Arcane Initiate.
    schedule=grant_rows(key,branch)
    domain={n for _,kind,n in schedule if kind in ('list','always')}
    from recon_cards import wizard_book
    known=set();paid=[];open_level=None;clist={n for n,(r,o) in spell_data().items() if 'Cleric'in o}
    priority=list(dict.fromkeys(n for k in ('rescue','help','campaign','recon','defense','control') for n in PRIORITY[k]))
    for l in range(1,lv+1):
        ordinary=set(wizard_book(l,sheet));rank=min(9,(l+1)//2)
        known.update(ordinary & domain)
        if l<3:continue
        if not domain-known and open_level is None:open_level=l
        candidates=sorted(domain-known,key=lambda n:(lookup(n,scope(s))['level'],n))
        if domain<=known:candidates=[n for n in priority if n in clist and n not in known|ordinary]
        n=next((n for n in candidates if lookup(n,scope(s)) and lookup(n,scope(s))['level']<=rank),None)
        if n:known.add(n);paid.append((l,n))
        if domain<=known and open_level is None:open_level=l
    return frozenset(known),tuple(paid),open_level
def mapped_level(s,raw,feature):
    if s.mapped:
        cl=catalogue()[0][s.mapped]
        if raw<=3:
            if 'channel divinity' in feature.casefold() or (cl.source,feature) in CHANNEL_NAMES:return 3
            return 6
        if raw==6:
            return 10
        if raw==17:return 14
        return 99
    if s.source=='UA2021MagesOfStrixhaven':
        if raw<=3:return 3
        if s.cls in ('Druid','Wizard','Warlock'):return raw
        if s.cls=='Bard':return 14 if raw in (10,14) else raw
        if s.cls=='Sorcerer':return 14 if raw in (10,14) else raw
    if not s.base:return max(3,raw)
    return raw
CHANNEL_NAMES=set()
for s in catalogue()[0].values():
    if s.cls!='Cleric' or s.base or s.mapped:continue
    for lv,f in s.features:
        if lv>3:continue
        t=plain(f.get('entries',[])).lower()
        if re.search(r'(expend|use|spend)(?:s|ing)? (?:a |one |your |one use of (?:your )?|a use of (?:your )?|one of your uses of )channel divinity',t):
            CHANNEL_NAMES.add((s.source,f['name']))
