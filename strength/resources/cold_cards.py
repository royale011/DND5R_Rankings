"""Recreate one family's real, mutually exclusive preparations from authored choices and printed rules.

This adapter does not import a signed sheet, a score, a sample, or a previous
level's serialized profile. Its authoritative inputs are the versioned source
objects and the existing character/optimization policies.
"""
from __future__ import annotations

from dataclasses import replace
from functools import cache
from collections import Counter
from . import sources
from .schema import pack

@cache
def inherited_input_vocabulary():
    """The explicitly declared first encounter vocabulary, before later publication investments."""
    import ast
    file=sources.NOTES.parent/'tier-adventure-days/trial/inputs.py'
    module=ast.parse(file.read_text('utf8'))
    for line in module.body:
        if isinstance(line,ast.Assign) and isinstance(line.targets[0],ast.Name) and line.targets[0].id=='SPELL_NAMES':
            expr=line.value
            if isinstance(expr,ast.Call) and isinstance(expr.func,ast.Attribute) and expr.func.attr=='split' and isinstance(expr.func.value,ast.Constant):
                return tuple(expr.func.value.value.split(ast.literal_eval(expr.args[0])))
    raise ValueError('explicit pre-subclass scenario spell vocabulary changed')

def inherited_core(c,p):
    """Original uninvested published replacement seat. Derive its menu from the same Card and source rules.

    Before a subclass is available, the comparison protocol uses that asset's
    existing ordinary loadout; the DDB investment and the new paid spell
    reconnaissance cards have separate owners. This is not a rule banning the
    new spells from the actual class list.
    """
    row=p.inputs.profile(c);pool=tuple(n for n in inherited_input_vocabulary() if n in p.inputs.SPELL)
    active=[];flex=[];ritual=[];free=[];arc=[];mastery=[]
    for n in pool:
        mode=c.base_access(n,ritual=False)
        if mode=='换备':flex.append(n)
        elif mode:
            active.append(n)
            if mode in ('子职免槽','招牌','宗主'):free.append(n)
            if mode=='秘奥':arc.append(n)
            if mode in ('精通','坟茔殁语','书契'):mastery.append(n)
        if p.inputs.SPELL[n].get('meta',{}).get('ritual') and c.base_access(n,ritual=True) in ('书中仪式','书契'):ritual.append(n)
    def later(w):
        rec=replace(c,stock=p.PRIMARY[0],window=p.WINDOWS[w])
        return [n for n in pool if rec.base_access(n)=='换备']
    row.update(known=active,flex=flex,ritual=ritual,free=free,arcanum=arc,mastery=mastery,
               releasable=[n for n in c.known if n in pool],shortBook=later(2),longBook=later(3))
    return row

@cache
def modules():
    ss,_=sources.projects()
    import characters as exp
    import prepare as p
    import official_paid_choices as paid
    from parity_inputs import annotate_profile
    from barbs_profiles import normalize_profile
    from parity_residual_choices import fix_raw
    from warlord_pack import BOOK
    import warlord_pack_cards as war
    p.sourcespell_to_engine()
    return ss,exp,p,paid,annotate_profile,normalize_profile,fix_raw,BOOK,war

def options(key,level,window,stock,*,variant='same',paid=False,mode='on',before_residual=False):
    """Return [(weight, tuple(raw legal choices))] for one real pre-encounter window and stock.

    Window and stock are ordered indices 0..3. Sources and spell lists are
    re-evaluated by the source-specific fixed-card rules; alternative bodies
    of one candidate are kept together.
    """
    ss,exp,p,purchases,annotate,normalize,fix,book,war=modules()
    if variant not in ('same','related','selective') or mode not in ('on','off'):raise ValueError('unknown card world')
    if not 0<=window<len(p.WINDOWS) or not 0<=stock<len(p.PRIMARY):raise ValueError('invalid window or equipment')
    if key=='Ref':s=None
    else:
        s=ss[key]
        if type(level) is not int or not 1<=level<=s.limit:raise ValueError('beyond legal career')
    related=variant=='related';wname=p.WINDOWS[window];gear=p.PRIMARY[stock]
    def payable(card):
        if paid:return purchases.paired_profile(card)
        return p.inputs.profile(card)
    def original_base(kk,invest):
        for w,c in p.inputs.variants_of(kk,level):
            current=replace(c,window=wname,stock=gear)
            choices=p.inputs.available_cards(current) if isinstance(current,p.inputs.Subject) else (current,)
            yield w,[payable(z) if invest else p.inputs.profile(z) for z in choices]
    if key=='Ref' or key in p.inputs.SUBJECTS and (s.group in ('官方','EGW对照','Plane Shift 出版对照') or key in exp.CORE):
        if variant!='same':raise ValueError('unoffered related shelf')
        if paid and (s is None or s.cls not in purchases.SHARES):raise ValueError('unfunded background')
        candidates=original_base(key,True)
    else:
        if s is None:raise ValueError('missing source')
        if paid:raise ValueError('published character funds its alternative inside the normal career')
        if related and True not in p.paired_shelves(s):raise ValueError('this title has no related-book career')
        if variant=='selective' and key!='Gunslinger/Spellslinger/ValdaGunslinger':raise ValueError('no such selective route')
        if level<3 and (not s.base or s.group=='同书本职配对对照') and s.cls in exp.CORE and not any(l<3 for l,f in s.features if 'feature' not in f['name'].lower() and s.source=='UARanger'):
            def basic():
                for v,base_weight in exp.variants(s.cls,level):
                    c=exp.Card(s.cls,level,wname,gear,variant=v)
                    for w,z in exp.paid_options(c):
                        raw=p.inputs.profile(z) if s.cls in purchases.SHARES else inherited_core(z,p)
                        if z is not c:raw['paidFeat']=z.paid
                        yield float(base_weight)*w,[raw]
            candidates=basic()
        else:
            # The 316 programmes buy presence-specific ability allocations/kit from
            # level one. A Psion similarly selects actual disciplines before its
            # subclass unlocks. No subclass power is advanced by keeping that plan.
            if level<3 and not s.base and s.cls not in exp.CORE and not s.branch and s.book!=book and s.cls!='Psion':
                key=__import__('casting_book').base_subject(s.cls).key;s=ss[key]
            ispack=s.book==book and s.cls=='Warlord'
            def generated():
                for w,c in (war.choices(key,level,related) if ispack else exp.cards(key,level,related)):
                    card=replace(c,window=wname,stock=gear);raw=p.raw_profile(card)
                    if ispack:raw['publication'].update(warlordPack=card.pack_data,weapon=war.weapons(card))
                    if card.source.mapped:
                        from casting_book import branches,grant_rows
                        actual=branches(card.source)[card.branch]
                        raw['publication']['sourceGrantedAtThisBranch']=[n for l,how,n in grant_rows(card.key,actual) if l<=level and how in ('always','free','list','onceSlot')]
                    if variant=='selective' and level>=3:
                        from valda_selective import DROP,NEW
                        import copy
                        raw=copy.deepcopy(raw)
                        if DROP not in raw['releasable']:raise ValueError('the selected ordinary preparation is not owned')
                        for f in ('known','releasable'):raw[f]=[NEW if s==DROP else s for s in raw[f]]
                        raw['publication']['innateKnown']=[NEW if s==DROP else s for s in raw['publication']['innateKnown']]
                    yield w,[raw if before_residual else fix(raw)]
            candidates=generated()
    counter=Counter();bodies={}
    for w,opts in candidates:
        signatures=[]
        for raw in opts:
            rr=normalize(annotate(raw,window),mode);sig=pack(rr)
            signatures.append(sig);bodies[sig]=rr
        counter[tuple(dict.fromkeys(signatures))]+=float(w)
    if not counter or abs(sum(counter.values())-1)>1e-8:raise ValueError(('incomplete choice partition',key,level))
    return [(w,tuple(bodies[sig] for sig in sigs)) for sigs,w in counter.items()]


def in_public_scope(s):
    from .public_scope import EXCLUDE
    return s.group!='旧中文档案对照' and s.source not in EXCLUDE and not (s.mapped and s.book in EXCLUDE)

def write_level(builder,conn,resolver,subjects,level,store,integer,*,identities=None):
    """Fresh SQLite generation, without loading prior source/selection/result shards."""
    from books import optional_shelves,paired_shelves
    from .schema import digest
    _,exp,p,paid_source,*_=modules()
    counted=0
    for key,s in sorted(subjects.items()):
        if identities is not None and key not in identities and not (key=='Fighter/Eldritch Knight/XPHB' and 'EldritchKnight' in identities):continue
        if level>s.limit or (key not in builder.admitted if hasattr(builder,'admitted') else not in_public_scope(s)):continue
        variants=['same',*(['related'] if True in paired_shelves(s) else [])]
        if key=='Gunslinger/Spellslinger/ValdaGunslinger':variants.append('selective')
        counted+=1
        for variant in variants:
            if not builder.db.execute('SELECT 1 FROM shelf WHERE identity=? AND variant=? LIMIT 1',(key,variant)).fetchone():raise ValueError(('source and shelf disagree',key,variant))
            books=tuple([s.book,*sorted(optional_shelves(s,variant!='same')-{s.book})]) if not s.mapped else tuple(sorted(optional_shelves(s)))
            funded=key in p.inputs.SUBJECTS and (s.group in ('官方','EGW对照','Plane Shift 出版对照') or key in exp.CORE) and s.cls in paid_source.SHARES
            for paid in ((False,True) if funded else (False,)):
                seen={};incidences=[]
                for wi in range(len(p.WINDOWS)):
                    for gi in range(len(p.PRIMARY)):
                        for j,(mass,raw_group) in enumerate(options(key,level,wi,gi,variant=variant,paid=paid)):
                            alternatives={}
                            for raw in raw_group:
                                state=resolver.state(raw,books,paid,key);h=digest(pack(state).encode());alternatives[h]=state
                            for m,(h,state) in enumerate(sorted(alternatives.items())):
                                if h not in seen:
                                    label=('paid.' if paid else 'ordinary.')+h
                                    loc='strength/resources/cold_cards.py#'+pack([key,level,variant,paid,wi,gi,j,m])
                                    seen[h]=store(key,variant,label,state,loc)
                                incidences.append((seen[h],wi,gi,j*2+int(paid),m,integer('local_mass','literal',str(mass))))
                conn.executemany('INSERT INTO incidence VALUES(?,?,?,?,?,?)',incidences)
    if not counted and identities is None:raise ValueError('Empty published-level coverage')
