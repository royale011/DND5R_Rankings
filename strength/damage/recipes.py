"""Portable, content-addressed source inputs for previously signed joint physical results.

These receipts preserve inherited dice. Each complete action and all its riders
remain inside one ordered turn sequence. The foreground evaluates new menus in
the action catalogue. This smaller store describes the exact previously signed
menus that did not require any new rolls.
"""
from contextlib import closing
from dataclasses import astuple
from pathlib import Path
from .store import connection,digest,packed,unpack

def filename(cls):
    return "damage-recipes-"+digest(cls)[:12]+".sqlite3"

def open_shard(root,cls):
    db=connection(Path(root)/filename(cls),write=True)
    db.executescript("""
        CREATE TABLE IF NOT EXISTS candidate(id TEXT PRIMARY KEY,payload BLOB NOT NULL) WITHOUT ROWID;
        CREATE TABLE IF NOT EXISTS portfolio(id TEXT PRIMARY KEY,role_rows BLOB NOT NULL) WITHOUT ROWID;
        CREATE TABLE IF NOT EXISTS input(raw_key TEXT PRIMARY KEY,portfolio TEXT NOT NULL REFERENCES portfolio,
            target BLOB NOT NULL,availability BLOB NOT NULL,physics TEXT NOT NULL,rule TEXT NOT NULL) WITHOUT ROWID;
        CREATE TABLE IF NOT EXISTS character(id TEXT PRIMARY KEY,fields BLOB NOT NULL) WITHOUT ROWID;
        CREATE TABLE IF NOT EXISTS use_site(identity TEXT NOT NULL,shelf TEXT NOT NULL,level INTEGER NOT NULL,
            profile TEXT NOT NULL,lane TEXT NOT NULL,raw_key TEXT NOT NULL REFERENCES input,
            character TEXT NOT NULL REFERENCES character,weight TEXT NOT NULL,PRIMARY KEY(identity,shelf,level,profile,lane,raw_key)) WITHOUT ROWID;
        CREATE INDEX IF NOT EXISTS site_by_key ON use_site(raw_key);
    """)
    return db

def saved_route(r):
    return dict(name=r.name,turns=r.turns,access=astuple(r.access),reach=r.reach,ledger=r.ledger,loadout=r.loadout,
                boon=r.boon,conc=r.conc,occupied=r.occupied,portable_area=r.portable_area,deploy=r.deploy,
                unit_opportunity=r.unit_opportunity,conditions=r.conditions)

def card_fields(card):
    schedule={variant:[[sorted(scope),w] for scope,w in sorted(choices.items(),key=lambda p:tuple(sorted(p[0])))]
              for variant,choices in card.scopes.items()}
    return {"family":card.source,"class":card.cls,"level":card.lv,"paid_slot":card.fee,"selected_reaction":card.selected,
            "choices":card.choices,"derived":card.values,"resources":card.resources,"funded_availability":schedule}

class Recorder:
    def __init__(self,directory,cls):
        self.db=open_shard(directory,cls)
        self.candidates=set()
        self.last_card=None
        self.last_character=None

    def __enter__(self):return self

    def __exit__(self,*exc):
        self.db.close()

    def add(self,identity,shelf,card,lane,proof):
        from dpr.resource_matrix.model import targets
        from .edition import RULES,signed_key
        key=proof["raw_key"]
        if card is not self.last_card:
            fields=card_fields(card);self.last_card=card;self.last_character=digest(fields)
            self.db.execute("INSERT OR IGNORE INTO character VALUES(?,?)",(self.last_character,packed(fields)))
        recorded=self.db.execute("SELECT 1 FROM input WHERE raw_key=?",(key,)).fetchone()
        if not recorded:
            rule=RULES[card.source]
            if signed_key(card,lane)!=key:
                rule=proof.get("previous_rules")
                if not rule or signed_key(card,lane,rule)!=key:
                    raise ValueError(("source recipe differs from the original physical input",identity,card.lv,card.label,lane,key))
            candidates=[]
            for role,rows in (("native",card.ports[lane]),("same-action-price",card.ports[lane.replace("aoe","burst")] if lane.endswith("aoe") else [])):
                keys=[]
                for r in rows:
                    shape=saved_route(r);k=digest(shape);keys.append(k)
                    if k not in self.candidates:
                        self.db.execute("INSERT OR IGNORE INTO candidate VALUES(?,?)",(k,packed(shape)))
                        self.candidates.add(k)
                candidates.append([role,keys])
            port=digest(candidates)
            schedule={variant:[[sorted(scope),w] for scope,w in sorted(choices.items(),key=lambda p:tuple(sorted(p[0])))]
                      for variant,choices in card.scopes.items()}
            self.db.execute("INSERT OR IGNORE INTO portfolio VALUES(?,?)",(port,packed(candidates)))
            self.db.execute("INSERT OR IGNORE INTO input VALUES(?,?,?,?,?,?)",
                (key,port,packed(targets()[card.lv,lane]),packed(schedule),proof["physics"],rule))
        self.db.execute("INSERT OR IGNORE INTO use_site VALUES(?,?,?,?,?,?,?,?)",
                         (identity,shelf,card.lv,card.label,lane,key,self.last_character,str(card.weight)))
        self.db.commit()

def read(roots,cls,raw_key,*,include_sequences=True,site=None):
    from .query import NeedsReplay
    for root in roots:
        if not root:continue
        for f in sorted(Path(root).glob(filename(cls).replace(".sqlite3","*.sqlite3"))):
            with closing(connection(f)) as db:
                r=db.execute("SELECT * FROM input WHERE raw_key=?",(raw_key,)).fetchone()
                if r is None:continue
                roles=unpack(db.execute("SELECT role_rows FROM portfolio WHERE id=?",(r["portfolio"],)).fetchone()[0])
                q="SELECT * FROM use_site WHERE raw_key=?";params=[raw_key]
                if site is not None:
                    q+=" AND identity=? AND shelf=? AND level=? AND profile=? AND lane=?";params.extend(site)
                states=[dict(x) for x in db.execute(q,params)]
                if site is not None and not states:continue
                for q in states:
                    q["character_choices"]=unpack(db.execute("SELECT fields FROM character WHERE id=?",(q["character"],)).fetchone()[0])
                outcome={"shard":f.name,"raw_key":raw_key,"physics":r["physics"],"rules":r["rule"],"target":unpack(r["target"]),
                         "availability":unpack(r["availability"]),"roles":roles,"fixed_characters":states}
                if include_sequences:
                    ids={k for _,keys in roles for k in keys}
                    outcome["actions"]={k:unpack(db.execute("SELECT payload FROM candidate WHERE id=?",(k,)).fetchone()[0]) for k in ids}
                return outcome
    raise NeedsReplay(("portable predecessor recipe not registered",cls,raw_key))

def backfill(directory,cls,levels,*,edition=None):
    from .assignment import policy
    from .cards import all_builds
    from .scope import included
    from collections import defaultdict
    root=Path(directory);edition=edition or policy()["edition"]
    todo=defaultdict(dict);source=connection(root/"damage.sqlite3")
    try:
        for lv in levels:
            for r in source.execute("""SELECT i.identity,i.shelf,f.level,f.lane,f.profile,f.provenance FROM current_fixed f
                 JOIN identity i ON f.who=i.id WHERE f.edition=? AND i.base=? AND f.level=?
                 ORDER BY i.id,f.profile,f.lane""",(edition,cls,lv)):
                proof=unpack(r["provenance"])
                if not proof.get("raw_key") or not included(root,r["identity"]):continue
                todo[r["identity"],r["shelf"],lv].setdefault(r["profile"],{})[r["lane"]]=proof
    finally:source.close()
    inherited=already=0;stores={}
    try:
        for (who,shelf,lv),requests in todo.items():
            actual_cls="EldritchKnight" if who.startswith("Fighter/Eldritch Knight/") else cls
            for p in root.glob(filename(actual_cls).replace(".sqlite3","*.sqlite3")):
                with closing(connection(p)) as h:
                    for profile,lane,raw_key in h.execute("""SELECT profile,lane,raw_key FROM use_site
                         WHERE identity=? AND shelf=? AND level=?""",(who,shelf,lv)):
                        saved=requests.get(profile,{}).get(lane)
                        if saved and saved["raw_key"]==raw_key:
                            del requests[profile][lane];already+=1
                            if not requests[profile]:del requests[profile]
            if not requests:continue
            # The Eldritch Knight benchmark is explicitly a distinct physical
            # superclass in the original kernel, even in its Fighter identity.
            for card in all_builds(who,lv,shelf):
                if card.label not in requests:continue
                if card.cls not in stores:stores[card.cls]=Recorder(root,card.cls)
                recorder=stores[card.cls]
                for lane,proof in requests.pop(card.label).items():
                    key=proof["raw_key"]
                    if recorder.db.execute("""SELECT 1 FROM use_site WHERE identity=? AND shelf=? AND level=?
                                 AND profile=? AND lane=? AND raw_key=?""",(who,shelf,lv,card.label,lane,key)).fetchone():
                        already+=1;continue
                    recorder.add(who,shelf,card,lane,proof);inherited+=1
            if requests:raise ValueError(("inherited fixed preparation missing",who,shelf,lv,sorted(requests)))
    finally:
        for db in stores.values():db.__exit__(None,None,None)
    return {"class":cls,"levels":list(levels),"bound_new":inherited,"previously_bound":already}
