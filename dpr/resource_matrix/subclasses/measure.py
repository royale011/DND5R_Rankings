"""Pair each subclass and build with its parent at the same target and seed."""
import os
import hashlib
import json
import sqlite3
import tempfile
import functools
from collections import defaultdict
from pathlib import Path

from ..engine import native, node, solve_class_level
from ..model import CASES, LANES
from .adoption import probabilities
from .crossbook import crossbook_routes
from .martial_leap import leap_routes
from .shining_smite import self_shining
from .catalog import catalog
from .actor_origins import mark_origins
from .deployment import preparation
from .intervention import cleric_routes, prayer_routes, war_divine_strike
from .planar import planar_routes
from .simulacrum import simulacrum_routes
from .transformation import transformation_routes, transform_base
from .transmutation_adept import transmutation_adept_routes
from .other_resources import artifact_routes, overload
from .resources import costed_build, empowered, feat_spells, native_extras, hero_portfolio

OPTIONS=("ordinary","evocation","conjuration","spellfire","fury","transmutation")
HOLDOUTS=("EldritchKnight","ValorTurret")

def family(cls):
    if cls in ("Cleric","Druid","Bard","Wizard"):
        from . import full_casters as mod
    elif cls in ("Barbarian","Fighter","Monk","Ranger","Rogue"):
        from . import martial_classes as mod
    else:
        from . import hybrid_classes as mod
    return mod

def options(cls,level,spec):
    weights=probabilities(cls,level,spec)
    if cls=="Paladin" and spec is None:
        from .paladin_paths import control_builds
        return [*weights,*control_builds(level,weights)]
    return list(weights)

def signature(routes):
    return hashlib.blake2b(repr(routes).encode(),digest_size=16).digest()

_PLANNING_FIELDS=frozenset((
    "actionEconomy","lightAttack","ownHolyWeapon","gwmBonus","selfHasted","paladinWeaponRound",
    "paladinHasteTemplate","paladinReactionGuarantee","paladinRestrains","paladinSmiteRank","paladinVowFarFallback",
    "weaponObject","weaponType","attackAbility","weaponAbilityMod","usesAbilityDamage","weaponSheet",
))

def dice_event(event):
    """Drop weapon/action selectors only after every action and damage rider is resolved."""
    if "link" not in event and _PLANNING_FIELDS.isdisjoint(event):
        return event
    numeric={key:value for key,value in event.items() if key not in _PLANNING_FIELDS}
    if numeric.get("link") is not None:
        numeric["link"]=dice_event(numeric["link"])
    return numeric

class JobCache:
    def __init__(self, path, certified_dice=()):
        self.db=sqlite3.connect(path)
        self.db.execute("CREATE TABLE IF NOT EXISTS dice (h BLOB PRIMARY KEY,v TEXT NOT NULL) WITHOUT ROWID")
        self.values={k:json.loads(v) for k,v in self.db.execute("SELECT h,v FROM dice")}
        self.priors=[]
        for source in certified_dice:
            if source!=Path(path) and source.is_file():
                self.priors.append(sqlite3.connect(source.as_uri()+"?mode=ro",uri=True))

    def close(self):
        self.db.close()
        for db in self.priors:db.close()
    def __call__(self,jobs,samples,seed):
        if any("replicaFace" in e for job in jobs for turn in job["turns"] for e in turn):
            from .artificer_elements import sample_jobs
            return sample_jobs(jobs,samples,seed,self.numeric)
        return self.numeric(jobs,samples,seed)

    def numeric(self,jobs,samples,seed):
        prefix=f"{samples}/{seed}/".encode()
        keys=[];pending={}
        for j in jobs:
            physical={**j,"turns":[[dice_event(e) for e in turn] for turn in j["turns"]]}
            encoded=json.dumps(physical,sort_keys=True,separators=(",",":"))
            key=hashlib.blake2b(prefix+encoded.encode(),digest_size=16).digest()
            keys.append(key)
            if key not in self.values:pending[key]=physical
        for db in self.priors:
            keys_left=list(pending)
            for start in range(0,len(keys_left),500):
                batch=keys_left[start:start+500]
                marks=','.join('?' for _ in batch)
                for key,payload in db.execute(f"SELECT h,v FROM dice WHERE h IN ({marks})",batch):
                    self.values[key]=json.loads(payload)
                    pending.pop(key)
        uncached=list(pending.items())
        for start in range(0,len(uncached),800):
            group=uncached[start:start+800]
            outcomes=node([v for _,v in group],samples,seed)
            with self.db:
                self.db.executemany("INSERT OR IGNORE INTO dice VALUES (?,?)",
                    [(k,json.dumps(v,separators=(",",":"))) for (k,_),v in zip(group,outcomes)])
            self.values.update((k,v) for (k,_),v in zip(group,outcomes))
        return [self.values[k] for k in keys]

def make_portfolios(cls,level,spec,option,initial):
    result={}
    full_option=option
    from dpr.area_routing import ring_candidates, spike_candidates, qualify_eighth, finish_window
    from .paladin_paths import chosen_rune, fixed_arms, native_for_career, sheet_path, split_build
    general,career=split_build(option)
    if cls=="Artificer" and career=="elements":
        from .artificer_elements import portfolios
        return portfolios(level,make_portfolios(cls,level,spec,general,initial),spec)
    option, _, epic=general.partition("+")
    from dpr import drop_pacts
    pact=option in drop_pacts.CHOICES
    sheet=None
    if cls=="Paladin":
        from ..martial import paladin_style_sheet
        sheet=paladin_style_sheet(level,sheet_path(career),tax_level=4 if option!="ordinary" and not pact else None)
        if pact:
            chosen=drop_pacts.sheet(cls,level,option,spec)
            sheet={**sheet,"ability_mod":chosen["strength"],"strength":chosen["strength_score"],
                   "feats":frozenset(x for condition,x in ((chosen["gwm"],"GWM"),(chosen["pam"],"PAM")) if condition)}
    for lane in LANES:
        chassis=initial[lane]
        weapons=None
        if cls=="Paladin":
            path=sheet_path(career)
            weapons=fixed_arms(level,lane,path,option!="ordinary" and not pact)
            chassis=native_for_career(chassis,level,lane,path,option!="ordinary" and not pact,
                                      free_smite=not spec or spec.file_class!="deathknight")
        extra=native_extras(cls,level,lane,spec)
        if pact:
            chassis=drop_pacts.chassis(cls,level,lane,option,spec,chassis)
            if cls=="Paladin":weapons=[r for r in chassis if r.name.startswith("契约固定武器")]
            extra=drop_pacts.legal_extras(cls,level,lane,option,spec,extra)
        base=hero_portfolio(spec,level,lane,chassis+extra)+artifact_routes(cls,level,lane,sheet)
        if lane.endswith("aoe"):
            from dpr.cleave import official_routes
            base+=official_routes(cls,level,lane,spec,full_option)
        cross=crossbook_routes(cls,level,lane,spec)
        if pact:cross=drop_pacts.legal_extras(cls,level,lane,option,spec,cross)
        base=base+cross+self_shining(cls,level,lane,spec,fixed_weapons=weapons)
        if option in ("evocation","conjuration"):base=base+feat_spells(cls,level,lane,spec,option)
        # Preserve the unmodified weapon for Gathered Swarm: push and direct damage are exclusive.
        swarm_base=base if spec and spec.name=="Swarmkeeper" else ()
        base=ring_candidates(cls,level,lane,spec,full_option,base)
        base=mark_origins(cls,level,lane,base)
        if spec and spec.name!="Eldritch Knight":
            base=family(spec.cls).routes(spec,level,lane,base)+leap_routes(cls,level,lane,spec)
        rune=chosen_rune(career,spec,level) if cls=="Paladin" else None
        if rune:
            from .paladin_weapons import ebon_runes
            base=[r for r in base if rune in ebon_runes(r)]
        if swarm_base:base+=spike_candidates(cls,level,lane,spec,swarm_base)
        if spec and spec.name=="War Domain":base+=war_divine_strike(level,base)
        base+=cleric_routes(cls,level,lane,spec)+prayer_routes(cls,level,lane,spec)
        if option=="fury":
            from .martial_fury import fury_routes
            base=fury_routes(level,lane,base)
        elif option!="ordinary" and not pact:
            base=costed_build(cls,level,lane,base,spec)
            if option=="evocation":
                base=empowered(cls,level,lane,base,spec)
            elif option=="spellfire":
                from .hybrid_spellfire import spellfire_routes
                base=spellfire_routes(cls,level,lane,base,spec=spec)
        base=mark_origins(cls,level,lane,base)
        if cls=="Sorcerer" and level>=2:
            from .team_advantage import with_heightened_spell
            from ..model import Access, targets
            from dataclasses import replace
            changed=[]
            if not lane.endswith("sustained") or level>=4:
                for r in base:
                    if r.access.gear or r.access.allies:continue
                    # Some detailed subclass itineraries explicitly spend the same pool.
                    if any(tag in r.name for tag in ("超魔","术法点","升阶","迅捷")):continue
                    for idx,e in enumerate(r.turns[0]):
                        if e.get("kind")!="save" or not e.get("castSpell"):continue
                        if e["castSpell"]=="Lightning Ring":continue  # an opponent outside the field is not an initial target of Heightened Spell
                        positions=[(0,idx)]
                        from ..spells import ONGOING
                        if r.conc and e["castSpell"] in ONGOING and "分摊" not in r.name:
                            positions.extend((i,j) for i,tr in enumerate(r.turns[1:],1) for j,later in enumerate(tr)
                                             if later.get("castSpell")==e["castSpell"] and later.get("kind")=="save")
                        h=with_heightened_spell(r,e["castSpell"],0,positions,targets()[level,lane]["count"])
                        if h:changed.append(h.variant(access=replace(r.access,build=1,spend=1)))
            base=base+changed
        base=transform_base(cls,level,lane,spec,base)+transformation_routes(cls,level,lane,spec)
        if option=="transmutation":
            base+=costed_build(cls,level,lane,transmutation_adept_routes(cls,level,lane,spec),spec)
        if epic=="overload":
            base=overload(level,base)
        elif epic=="simulacrum":
            base=[r.variant(boon=False) for r in base if not ("暴龙" in r.name and "双" in r.name)]
        if level>=15 and (cls=="Warlock" or cls=="Cleric" and spec and spec.name=="Arcana Domain"):
            base=[bound for r in base if (bound:=qualify_eighth(cls,level,spec,r)) is not None]
        from .magen import routes as magen_routes
        extras=planar_routes(cls,level,lane,spec,base)+magen_routes(cls,level,lane,spec,base,full_option)+simulacrum_routes(cls,level,lane,spec,full_option,base)
        combined=base+extras
        if epic in ("simulacrum","magen"):combined=[r.variant(boon=False) for r in combined]
        result[lane]=[finish_window(r) for r in mark_origins(cls,level,lane,combined)]
    return result

def lane_keys(ports,scopes):
    from .deployment import relevant_scopes
    keys={}
    for lane,port in ports.items():
        tags=[(i,r.deploy,r.unit_opportunity) for i,r in enumerate(port) if r.deploy or r.unit_opportunity is not None]
        conditions=[(i,r.conditions) for i,r in enumerate(port) if r.conditions]
        key=(lane,signature(port))
        if tags:
            weights=relevant_scopes(scopes,{tag for _,tag,_ in tags},lane=lane)
            shape=tuple((v,tuple(sorted((tuple(sorted(state)),p) for state,p in choices.items()))) for v,choices in weights.items())
            key=(*key,hashlib.blake2b(repr((tags,shape)).encode(),digest_size=16).digest())
        if conditions:key=(*key,hashlib.blake2b(repr(conditions).encode(),digest_size=16).digest())
        keys[lane]=key
    for lane in LANES[-2:]:
        keys[lane]=(keys[lane],keys[lane.replace("aoe","burst")])
    return keys

def compute(task):
    cls,level,coarse,samples,seed,cache,dice_cache,selection,*extension=task
    prior=json.loads(Path(extension[0]).read_text("utf-8")) if extension and extension[0] else {}
    certified=extension[1] if len(extension)>1 else ()
    specs=[s for s in catalog() if s.cls==cls and s.name!="Eldritch Knight"]
    if selection=="base":specs=[]
    elif selection!="all":specs=[s for s in specs if s.name in selection]
    cache=Path(cache); out=cache/f"{cls}-{level}-{selection if selection in ('all','base') else 'filtered'}.json"
    if out.exists() and selection in ("all","base"):
        return str(out)
    measured=JobCache(Path(dice_cache)/f"{cls}-{level}.sqlite3",certified)
    initial={lane:native(cls,level,lane) for lane in LANES}
    by_signature={};rows={}
    # Checkpoint each completed lane. Late source errors in a different
    # subclass do not discard complete projections from this same rule revision.
    saved=sqlite3.connect(cache/f"{cls}-{level}-lanes.sqlite3",timeout=30)
    saved.execute("CREATE TABLE IF NOT EXISTS result (key TEXT PRIMARY KEY,value TEXT NOT NULL) WITHOUT ROWID")
    for spec in [None,*specs]:
        name=spec.key if spec else cls
        row={}
        for opt in options(cls,level,spec):
            if opt in prior.get(name,{}):
                row[opt]=prior[name][opt];continue
            ports=make_portfolios(cls,level,spec,opt,initial)
            scopes=preparation(cls,level,spec,opt)
            keys=lane_keys(ports,scopes)
            for l in LANES:
                if keys[l] not in by_signature:
                    found=saved.execute("SELECT value FROM result WHERE key=?",(repr(keys[l]),)).fetchone()
                    if found:by_signature[keys[l]]=json.loads(found[0])
            needed=[l for l in LANES if keys[l] not in by_signature]
            if needed:
                _,_,new=solve_class_level(cls,level,coarse,samples,seed,
                    portfolios=ports,simulation=measured,lanes=needed,party=True,deployments=scopes)
                by_signature.update((keys[l],new[l]) for l in needed)
                with saved:
                    saved.executemany("INSERT OR IGNORE INTO result VALUES (?,?)",
                        [(repr(keys[l]),json.dumps(new[l],ensure_ascii=False,separators=(",",":"))) for l in needed])
            row[opt]={l:by_signature[keys[l]] for l in LANES}
        rows[name]=row
    measured.close();saved.close()
    with tempfile.NamedTemporaryFile(dir=cache,mode="w",encoding="utf-8",delete=False) as fp:
        json.dump(rows,fp,ensure_ascii=False,separators=(",",":"))
        tmp=Path(fp.name)
    tmp.replace(out)
    return str(out)


def measure_subject(task):
    """Keep a single official source and its chassis in a separate reusable cache."""
    cls, level, coarse, samples, seed, cache, dice_cache, selection = task
    identity, name, parent, parent_cache = selection
    folder = cache / "selected" / hashlib.sha256(identity.encode()).hexdigest()[:24]
    folder.mkdir(parents=True, exist_ok=True)
    output = folder / f"{cls}-{level}.json"
    if output.is_file():
        return str(output)
    entire = cache / f"{cls}-{level}-all.json"
    if not entire.is_file():
        # The standard worker shares the dice cache. Its private 'filtered' file
        # can also include a later book with the same subclass name.
        scope = "base" if cls == "EldritchKnight" else (name,)
        entire = Path(compute((cls, level, coarse, samples, seed, folder, dice_cache, scope)))
    measurements = json.loads(entire.read_text(encoding="utf-8"))
    if parent == cls:
        selected = {parent: measurements[parent], identity: measurements[identity]}
    else:
        # The corpus represents Eldritch Knight as its own build. Its official
        # subclass delta still uses an un-subclassed Fighter of the same level.
        parent_source = parent_cache / f"{parent}-{level}-all.json"
        if not parent_source.is_file():
            parent_source = Path(compute((parent, level, coarse, samples, seed, parent_cache, dice_cache, "base")))
        chassis = json.loads(parent_source.read_text(encoding="utf-8"))[parent]
        selected = {parent: chassis, identity: measurements[cls]}
    handle = tempfile.NamedTemporaryFile(dir=folder, mode="w", encoding="utf-8", delete=False)
    pending = Path(handle.name)
    try:
        with handle as stream:
            json.dump(selected, stream, ensure_ascii=False, separators=(",", ":"))
        os.replace(pending, output)
    finally:
        pending.unlink(missing_ok=True)
    return str(output)
