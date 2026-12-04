"""Feed actual prepared spells and actual paid slots to the official spell event builders."""
from functools import cache
from types import FunctionType
import re
from dpr.resource_matrix import spells
from dpr.resource_matrix.subclasses import transformation,new_spells
from dpr.resource_matrix.model import Access,Route,attack,auto,cantrip,dice,proficiency,save,spell_data,targets
from extension_damage_weapons import amount,attack_event
from library import plain


def bind(fn,**locals_):
    f=FunctionType(fn.__code__,{**fn.__globals__,**locals_},fn.__name__,fn.__defaults__,fn.__closure__)
    f.__kwdefaults__=fn.__kwdefaults__
    return f


def record_range(r):
    x=r.get("range",{});d=x.get("distance",{})
    if d.get("type") in ("touch","self"):return 5
    if d.get("type")=="feet":return int(d.get("amount",0) or 0)
    if d.get("type")=="miles":return 5280*int(d.get("amount",1))
    if x.get("type") in ("cone","line","radius","sphere","cube","hemisphere"):return int(d.get("amount",5))
    return 0


def cantrip_events(s,near):
    level=s.lv;step=cantrip(level);at=s.pb+s.mod;dc=s.dc
    damage=s.mod if s.cls=="Spellcaster Sidekick" and level>=6 else 0
    output=[]
    for name in sorted(s.cantrips):
        r=s.spells.get(name,{})
        if name in ("True Strike","Booming Blade","Green-Flame Blade"):
            w=attack_event(s,near)
            if not w:continue
            _,reach,hit=w
            if name!="True Strike" and not near:continue
            if name=="True Strike":
                hit=dict(hit,bonus=at,flat=s.mod,dice=list(hit["dice"])+dice(step-1,6))
            else:hit=dict(hit,dice=list(hit["dice"])+dice(step-1,8))
            output.append((name,reach,dict(hit,cantrip=True,castSpell=name)))
            continue
        reach=record_range(r)
        if (reach<=15)!=near or not reach:continue
        known={"Fire Bolt":("attack",10),"Eldritch Blast":("beams",10),"Ray of Frost":("attack",8),
               "Chill Touch":("attack",10),"Shocking Grasp":("attack",8),"Mind Sliver":("int",6),
               "Mind Thrust":("int",10),"Sacred Flame":("dex",8),"Starry Wisp":("attack",8),
               "Toll the Dead":("wis",8),"Vicious Mockery":("wis",6),"Poison Spray":("attack",12),
               "Produce Flame":("attack",8),"Thorn Whip":("attack",6),"Telekinetic Fling":("attack",10)}
        kind,face=known.get(name,("",0))
        if not kind:
            t=plain(r.get("entries",[]));match=re.search(r"(?:takes?|deals?|dealing) (\d+)d(\d+).*? damage",t,re.I)
            sv=r.get("savingThrow",[]);sa=r.get("spellAttack",[])
            if not match or int(match[1])!=1 or not (sv or sa):continue
            kind=sv[0][:3].lower() if sv else "attack";face=int(match[2])
        if kind=="beams":e=attack(dice(1,face),damage,at,count=step)
        elif kind=="attack":e=attack(dice(step,face),damage,at)
        else:e=save(dice(step,face),dc,kind,half=False,flat=damage)
        output.append((name,reach,dict(e,cantrip=True,castSpell=name)))
    return output


def fallback(s,lane):
    near=lane.startswith("close")
    options=cantrip_events(s,near)
    w=attack_event(s,near)
    if w:options.append((w[0],w[1],dict(w[2],count=s.person.attacks)))
    if not options:return auto([],0),5 if near else 60
    from dpr.resource_matrix.engine import rough
    name,r,e=max(options,key=lambda v:rough(Route(v[0],[[v[2]]],reach=v[1]),targets()[s.lv,lane]))
    return e,r


def official_spells(s,lane,extra=()):
    near=lane.startswith("close");sus=lane.endswith("sustained");area=lane.endswith("aoe")
    known=s.known|set(extra);data={n:(r,set()) for n,r in s.spells.items()}
    if not known and not s.pool:return []
    reliable=lambda c,l,n:n in known
    budget=lambda c,l,repeat:s.budget(repeat)
    expanded=bind(new_spells.extra_blasts,spell_data=lambda:data)
    make=bind(spells.spell_routes,class_knows=reliable,class_budget=budget,spell_data=lambda:data,extra_blasts=expanded)
    out=make(s.cls,s.lv,lane,casting_modifier=s.mod)
    replacement,_=fallback(s,lane)
    fixed=[]
    for r in out:
        if r.portable_area and not area:continue
        # This routine's embedded weapon-cantrip is an example for the official
        # chassis. Put back this preselected expansion sheet's actual legal turn.
        turns=[[replacement if e.get("cantrip") and not e.get("castSpell") and e.get("weapon")=="main"
                else e for e in tr] for tr in r.turns]
        if s.cls=="Spellcaster Sidekick" and s.lv>=14:
            school="A" if "healer" in (s.person.mode+" "+s.person.variant).lower() or "治疗" in s.person.mode else "V"
            turns=[[dict(e,flat=e.get("flat",0)+s.mod)
                    if e.get("castSpell") in known and s.spells.get(e["castSpell"],{}).get("level",0)>0 and
                    s.spells.get(e["castSpell"],{}).get("school")==school and "oneRollRider" not in e
                    else e for e in tr] for tr in turns]
        if turns!=r.turns:r=r.variant(turns=turns)
        fixed.append(r)
    out=fixed
    if not area:
        for n,reach,e in cantrip_events(s,near):
            out.append(Route(n,[[e] for _ in range(3 if sus else 1)],Access(),reach,"已取得的职业戏法。","施法"))
    for name,rank,zh in (("Polymorph",4,"变形术"),("Shapechange",9,"形体变化"),("True Polymorph",9,"完全变形术"),("Animal Shapes",8,"动物形态")):
        if name not in known:continue
        fund=(lambda c,l,repeat: (() if repeat else (s.formulas[name],))) if name in s.formulas else budget
        fn=bind(transformation.self_form,budget=fund,slot_owner=lambda *_:s.cls,access_to=lambda c,l,sp,n:n in known,
                form_deployment_weight=lambda *args,**kw: .04 if name=="True Polymorph" else 0.)
        transformed=fn(s.cls,s.lv,lane,None,name,rank,zh,extra_spells=known)
        out.extend(r.variant(deploy="ext_jade") if name=="Shapechange" else r for r in transformed)
    out+=simple_book_spells(s,lane,known)
    for n,rank in s.formulas.items():
        if n in ("True Polymorph","Shapechange"):continue
        # A specific greater formula is one casting of its own spell/LR.
        # Its rank never becomes a slot, and cannot upcast another formula.
        single=bind(spells.spell_routes,class_knows=lambda c,l,name:name==n,class_budget=lambda c,l,repeat:() if repeat else (rank,),
                    spell_data=lambda:data,extra_blasts=expanded)
        for r in single(s.cls,s.lv,lane,casting_modifier=s.mod):
            if not r.access.spend or r.portable_area:continue
            if any(e.get("castSpell")==n for t in r.turns for e in t):
                out.append(r.variant(name="高等配方／"+r.name,ledger=r.ledger+" 此具名配方每长休一次。"))
    return out


def first_damage(r):
    if r.get("name") in ("Infect","Blood Worm","Pestilence"):return None
    text=plain(r.get("entries",[]))
    if any(v in text.casefold() for v in ("if it moves","when you are hit","when you take damage","whenever another","end of each of its turns")):return None
    # Match a damage delivery, never a healing or hit-point pool elsewhere
    # in the text. Complex tick, weapon or grant spells have named handlers.
    terms=re.search(r"(?:takes?|deals?|dealing|suffers?) (?:an extra )?(\d+)d(\d+) (?:\w+ |or ){0,3}damage",text,re.I)
    if not terms:return None
    n,face=map(int,terms.groups())
    if n<1:return None
    sv=r.get("savingThrow",[]);sa=r.get("spellAttack",[])
    if not sv and not sa and "automatically hits" not in text.lower():return None
    return ("attack" if sa else sv[0][:3].lower() if sv else "auto",n,face,"half as much" in text.lower())


def simple_book_spells(s,lane,known):
    near=lane.startswith("close");sus=lane.endswith("sustained");area=lane.endswith("aoe")
    count=targets()[s.lv,lane]["count"]
    represented={v[0] for v in (*spells.AREAS,*spells.SINGLE,*spells.SUMMONS)}|set(new_spells.SAVES)|set(spells.NAMES)
    represented.update(("True Strike","Polymorph","Shapechange","True Polymorph","Animal Shapes","Chromatic Orb","Spirit of Death","Searing Orb","Void Star","Sticks to Snakes"))
    out=[];backup,_=fallback(s,lane)
    for n in sorted(known-represented):
        r=s.spells.get(n,{});base=r.get("level",0);reach=record_range(r)
        if base==0 or not reach or (reach<=15)!=near:continue
        if not any(x.get("unit")=="action" and x.get("number",1)==1 for x in r.get("time",[])):continue
        if area and not (r.get("areaTags") or r.get("range",{}).get("type") in ("cone","line","radius","sphere","cube")):continue
        direct=first_damage(r)
        if n=="Power Word Kill" and not area:direct=("auto",12,12,False)
        if not direct:continue
        kind,qty,face,half=direct
        for spend in (0,1):
            ranks=s.budget(sus or not spend)
            if not ranks or ranks[0]<base:continue
            def one(rank):
                extra=0
                scaling=str(r.get("entriesHigherLevel",[]))
                step=re.search(r'(?:increases? by|additional) (?:\{@damage )?(\d+)d'+str(face),scaling,re.I)
                if step:extra=int(step[1])*(rank-base)
                pool=dice(qty+extra,face)
                if kind=="attack":return attack(pool,0,s.pb+s.mod,castSpell=n)
                if kind=="auto":return auto(pool,castSpell=n,extPowerWord=n=="Power Word Kill")
                return save(pool,s.dc,kind,half=half,targets=count,castSpell=n)
            turns=[[one(ranks[0])]]
            if sus:turns.extend([[one(x)] if spend and x>=base else [backup] for x in (tuple(ranks[1:3])+(0,0))[:2]])
            out.append(Route(n+"／实付法术位",turns,Access(spend),reach,
                f"固定备法，环位按本级与两战预算逐一扣除。来源 {r.get('source','')}。","施法",conc=any(v.get("concentration") for v in r.get("duration",[]))))
    return out
