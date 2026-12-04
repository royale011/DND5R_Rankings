"""One legal sheet, including the opportunities displaced by a partner spell."""
from functools import cache
import re
from casting_book import (base_subject, branches, grant_rows, legal_list, lookup, raw_table, numeric, slots, top,
                          theurgy_book, PRIORITY, FAMILIES_ORDER)
from books import scope,book_spells
from library import catalogue,CORE,plain

# These spells have a distinct permission used in the battery. Time/range/cost
# are verified again at the point of use. Ordered lists break ties within a job.
BOOK_CHOICES={
    'recon':('Clue','Memorize','Moment to Think','Séance','Detect City','Commune with City'),
    'rescue':('Flawed Reconstruction','Summer Winds','Healing Mist','Healing Water'),
    'counter':('Paradox','Recall','Shutdown','Infallible Relay'),
    'campaign':('Flashback','Commune with City','Find Vehicle','Find the Path','Arcane Hacking'),
    'explore':('Swift Flight','Arcane Hacking','Remote Access','Passwall','Spider Climb'),
    'defense':('Transient Bulwark','Stone Bones','Kinetic Jaunt'),
    'movement':("Zephyr's Feather",'Swift Flight','On/Off','Instant Connectivity'),
    'area':('Rocks Fall','Cosmic Horror','Acid Rain','Burning Hands'),
    'damage':('Arc Blade','Burning Blade','Frigid Blade','Finger Guns','Acrid Orb','Mind Thrust'),
    'control':('Rusting Grasp','Protect Threshold','Polybrachia','Blunder'),
    'talk':('Rumor','Pinky Swear','Friends','Charm Person'),
}
CANTRIPS=('Eldritch Blast','Fire Bolt','Mind Sliver','True Strike','Ray of Frost','Produce Flame','Sacred Flame','Starry Wisp','Toll the Dead','Guidance','Mind Thrust','Spare the Dying','Mending','Mage Hand','Minor Illusion','Prestidigitation','Message')
@cache
def db(key,related):
    s=catalogue()[0][key]
    from books import assets
    from dpr.resource_matrix.model import spell_data
    out={n:r for n,(r,_) in spell_data().items()}
    # Resolve duplicated spell names to the sheet's own printing. An optional
    # book can supply a missing spell, never silently change an owned spell.
    for b in [*sorted(scope(s,related)-{s.book}),s.book]:out.update(assets(b,'spell'))
    return out
@cache
def spell_shelf(key,mode,related):
    s=catalogue()[0][key];d=db(key,related)
    owned=legal_list(key,mode,related)
    if s.cls in ('Rogue','Fighter','Monk','Illrigger','Barbarian') and slots(key,20,mode):
        if not owned:
            text=' '.join(plain(f['entries']) for _,f in s.features if 'spellcast' in f['name'].lower()).lower()
            from dpr.resource_matrix.model import spell_data
            owners=[part for part in ('Wizard','Sorcerer','Cleric','Druid','Bard','Warlock','Paladin') if part.lower()+' spell list' in text]
            owned={n for n,(r,o) in spell_data().items() if set(owners)&o}
    return {n:d[n] for n in sorted(owned) if n in d}
def _limits(key,lv,mode,prime):
    s=catalogue()[0][key];b=base_subject(s.cls).obj
    for owner in (s.obj,b):
        for what in ('preparedSpellsProgression','spellsKnownProgression'):
            if (r:=owner.get(what)) and len(r)>=lv:return numeric(r[lv-1])
        if 'preparedSpells' in owner and s.cls=='Apothecary':return max(1,lv+prime)
    if not s.base and not s.branch:return numeric(raw_table(s,lv,'Spells Known') or raw_table(s,lv,'Prepared Spells') or raw_table(s,lv,'Spells Prepared'))
    return min(11,2+(lv-1)//3) if s.branch and lv>=3 else 0
def order(candidates,rank,offset=0,book_first=False):
    result=[]
    for i in range(6):
        for job in FAMILIES_ORDER:
            a=BOOK_CHOICES.get(job,()) if book_first else ()
            choices=(*a,*PRIORITY.get(job,()))
            avail=[n for n in choices if n in candidates and 0<candidates[n]['level']<=rank]
            if i<len(avail):result.append(avail[i])
    rest=sorted((n for n in candidates if 0<candidates[n]['level']<=rank),key=lambda n:(-candidates[n]['level'],n))
    return tuple(dict.fromkeys([*result,*rest]))
@cache
def loadout(key,lv,mode,variant,branch,prime,related,invest,unavailable_preparations=()):
    from cards import Card
    from recon_cards import wizard_book
    s=catalogue()[0][key];b=base_subject(s.cls);d=db(key,related)
    shelf=spell_shelf(key,mode,related);raw=slots(key,lv,mode)
    core=s.cls in CORE;c=Card(s.cls,lv,variant=variant) if core else None
    rank=max(top(raw),c.rank if core else 0)
    fixed=set();free=set();expanded=set();once_slot=set();book=set();paid=()
    for g,kind,n in grant_rows(key,branch):
        if lv<g or n not in d:continue
        if kind=='onceSlot':once_slot.add(n)
        elif kind=='free':free.add(n)
        elif kind=='list':expanded.add(n)
        elif not s.mapped:fixed.add(n)
    if s.mapped:
        acquired,paid,_=theurgy_book(key,lv,branch,c.sheet)
        book.update(wizard_book(lv,c.sheet))
        # Each nonstandard spell permanently replaces a real spell acquisition.
        for gl,n in paid:
            previous=set(wizard_book(gl-1,c.sheet)) if gl>1 else set()
            gained=[v for v in wizard_book(gl,c.sheet) if v not in previous and v in book and v not in acquired]
            if gained:book.discard(gained[-1])
            elif n not in book:
                candidates=sorted(book-acquired,key=lambda v:(-(d.get(v) or {}).get('level',0),v))
                if candidates:book.discard(candidates[0])
            book.add(n)
        options={n:d[n] for n in book if n in d}
    else:
        options={**shelf,**{n:d[n] for n in expanded}}
        if s.cls=='Bard' and lv>=10:
            from books import optional_shelves,book_spells
            for book_id in sorted(optional_shelves(s,related)):
                for caster in ('Cleric','Druid','Wizard'):
                    options.update(book_spells(book_id,caster))
        if core and s.cls=='Wizard':book.update(wizard_book(lv,c.sheet))
    standard=list(c.known) if core else []
    count=len(standard) if core and (standard or not raw) else _limits(key,lv,mode,prime)
    if s.mapped:standard=[n for n in standard if n in book]
    ordinary=legal_list(key,mode,False)
    book_choices={n for group in BOOK_CHOICES.values() for n in group}
    custom=[n for n in order(options,rank,book_first=True) if n in expanded or n not in ordinary or 
            n in book_choices and (options[n]['source'] in scope(s,related) or n in expanded) or s.mapped and n in acquired and n not in standard]
    # One scarce slot for each new spell. Study/learn or prepare in place of a
    # normal utility/attack pick. A Wizard without the spell in the book buys
    # it as one of that level's two selections, not free unlimited transcription.
    choices=[n for n in standard if n not in fixed and n not in unavailable_preparations]
    if core and invest and lv>=3:
        replacements=[n for n in custom if n not in choices and n not in fixed and n not in unavailable_preparations][:min(1+(lv>=9),count)]
        for n in replacements:
            if len(choices)>=count:choices.pop()
            if s.cls=='Wizard' and n not in book:
                start=max(3,2*d[n]['level']-1)
                charged=False
                for level in range(start,lv+1):
                    before=set(wizard_book(level-1,c.sheet)) if level>1 else set()
                    drop=next((v for v in reversed(wizard_book(level,c.sheet)) if v in book and v not in before and v not in choices and v not in replacements),None)
                    if drop:
                        book.remove(drop);book.add(n);charged=True;break
                if not charged:continue
            choices.insert(0,n)
    for n in order(options,rank,book_first=invest):
        if len(choices)>=count:break
        if n not in fixed and n not in choices and n not in unavailable_preparations:choices.append(n)
    raw_count=0
    for rec in (s.obj,b.obj):
        prog=rec.get('cantripProgression') or rec.get('cantripsKnownProgression') or []
        if len(prog)>=lv:raw_count=max(raw_count,numeric(prog[lv-1]))
    if s.branch and lv>=3:raw_count=2 if lv<10 else 3
    if not raw_count and not s.base:raw_count=numeric(raw_table(s,lv,'Cantrips Known') or raw_table(s,lv,'Cantrips'))
    available=[n for n,r in options.items() if r['level']==0]
    if core and not s.branch:
        # Core reference protocols already fix the class cantrip; keep the same
        # choice first. No new signature attack for a subclass with zero cantrips.
        first={'Wizard':'Ray of Frost','Bard':'Vicious Mockery','Cleric':'Sacred Flame','Druid':'Starry Wisp','Sorcerer':'Fire Bolt','Warlock':'Eldritch Blast','Artificer':'Fire Bolt'}.get(s.cls,'')
    else:first=''
    cans=[n for n in dict.fromkeys([first,*CANTRIPS,*sorted(available)]) if n in available][:raw_count]
    return tuple(choices),frozenset(fixed),frozenset(free),frozenset(expanded),frozenset(book),frozenset(cans),frozenset(once_slot)
