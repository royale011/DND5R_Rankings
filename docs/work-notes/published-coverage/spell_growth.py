"""Carry one printed spell list through actual class levels, with growth and one legal replacement."""
from functools import cache
import re
from library import catalogue,plain
from casting_book import branches,slots,top
from character_spells import loadout,spell_shelf,order,db

@cache
def bound(key):
    s=catalogue()[0][key]
    if s.group in ('官方','EGW对照','旧中文档案对照') or s.mapped:return False
    if s.name=='Spellslinger' and s.cls=='Gunslinger':
        return False  # Its verified three growth sheets are prepared in the named Valda comparison.
    if s.cls in ('Magus','Psion','Ranger (Revised)','Tamer','Spellcaster Sidekick'):return True
    if s.cls=='Blood Hunter':return bool(s.branch)
    if s.name in ('Architect of Ruin','Occultist Guild'):return True
    if s.cls not in ('Fighter','Rogue','Barbarian','Monk','Pugilist','Warlord','Illrigger','Gunslinger','Monster Hunter','Kindred'):return False
    return any(re.search(r'(?:whenever|when) you gain a.{0,40}level.{0,85}replace one',plain(f.get('entries',[])).lower())
               for _,f in s.features if 'spellcasting' in f['name'].lower() or 'pact magic' in f['name'].lower())

def choose(previous,prior_capacity,capacity,priority,initial_allowed,replacement_allowed,printed):
    if not capacity:return ()
    if not prior_capacity:return tuple(n for n in priority if n in printed and initial_allowed(n))[:capacity]
    # A spell which later becomes always prepared may still occupy the old learned
    # position until that position is legally exchanged. It never gives two actions.
    roster=[n for n in previous[:capacity] if n in printed]
    newly_opened=max(0,capacity-prior_capacity)
    for n in priority:
        if len(roster)>=capacity or not newly_opened:break
        if n not in roster and n in printed and initial_allowed(n):
            roster.append(n);newly_opened-=1
    ranking={n:i for i,n in enumerate(priority)}
    new=next((n for n in priority if n not in roster and n in printed and replacement_allowed(n)),None)
    if new is not None:
        if len(roster)<capacity:roster.append(new)
        elif roster:
            worst=max(range(len(roster)),key=lambda i:(ranking.get(roster[i],len(priority)),i))
            if ranking[new]<ranking.get(roster[worst],len(priority)):roster[worst]=new
    return tuple(sorted(roster,key=lambda n:ranking.get(n,len(priority))))

@cache
def history(key,mode,variant,branch,prime,related,invest):
    from spell_growth_extras import special_grants,allowed_new,allowed_replacement,fixed_cantrips,ritual_choices,free_once
    s=catalogue()[0][key];shelf=spell_shelf(key,mode,related);records=db(key,related)
    out={};previous=();prior_capacity=0
    for lv in range(1,s.limit+1):
        raw=loadout(key,lv,mode,variant,branch,prime,related,invest)
        desired,fixed,free,expanded,book,cantrips,once=raw
        level_cap=top(slots(key,lv,mode));extra=frozenset(special_grants(key,lv,mode,related))
        printed={n for n,r in shelf.items() if 0<r.get('level',99)<=level_cap}
        printed.update(n for n in expanded if n in records and 0<records[n]['level']<=level_cap)
        special_rituals=set(ritual_choices(key,lv,mode,related))
        printed.update(n for n in special_rituals if n in records and 0<records[n]['level']<=level_cap)
        fixed=frozenset(fixed)|extra
        pool={n:records[n] for n in printed}
        ordered=order(pool,level_cap,book_first=invest)
        # When learning an extra ritual actually opens a new book choice, give the
        # first distinct ritual an opportunity to use a real elective position.
        elective=next((n for n in ordered if n in special_rituals and n not in shelf),None)
        priority=tuple(dict.fromkeys(n for n in (elective,*desired,*ordered) if n not in fixed and n in printed))
        if s.cls=='Psion' and lv>=17:
            from parity_profiles import ninth
            n=ninth(mode)
            if n not in printed:raise ValueError(('Published Psion ninth-level choice',key,lv,n))
            priority=(n,*(q for q in priority if records[q]['level']!=9))
        cap=len(desired)
        selected=choose(previous,prior_capacity,cap,priority,lambda n:allowed_new(key,lv,n,records[n]),
                        lambda n:allowed_replacement(key,lv,n,records[n]),printed)
        if len(selected)>cap or len(set(selected))!=len(selected):raise ValueError((key,lv,selected))
        gained=set(selected)-set(previous)
        if prior_capacity and len(gained)>max(0,cap-prior_capacity)+1:raise ValueError(('growth or replacement budget',key,lv,gained))
        out[lv]=(selected,fixed,frozenset(free)|free_once(key,lv,mode,related),expanded,book,frozenset(fixed_cantrips(key,lv,cantrips)),once)
        previous=selected;prior_capacity=cap
    return out

def corrected(card,current):
    if card.key=='Gunslinger/Spellslinger/ValdaGunslinger':
        branch=branches(card.source)[card.branch]
        return gunslinger_growth(card.mode,card.variant,branch,card.prime,card.related,card.invest)[card.lv]
    if not bound(card.key):return current
    branch=branches(card.source)[card.branch]
    return history(card.key,card.mode,card.variant,branch,card.prime,card.related,card.invest)[card.lv]

@cache
def gunslinger_growth(mode,variant,branch,prime,related,invest):
    from valda_selective import KEY,route
    result={};previous=[]
    for lv in range(1,21):
        raw=loadout(KEY,lv,mode,variant,branch,prime,related,invest)
        previous=route(previous,list(raw[0]));result[lv]=(tuple(previous),*raw[1:])
    return result
