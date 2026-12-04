"""Published-comparison and pure-subclass comparison are separate numeric estimands."""
from __future__ import annotations
from functools import cache
from .store import HERE,read_rows,parse_name,identity_id,calculation_name

@cache
def book_map():
    return {r["受评身份与真实书架"]:r["使用同书目的本职对照"] for r in read_rows(HERE/"matched-books.csv")}

def lookup(db,who,estimand):
    own=db.execute("SELECT * FROM identity WHERE id=?",(who,)).fetchone()
    if not own:raise KeyError(who)
    comp=db.execute("SELECT * FROM comparator WHERE person=?",(who,)).fetchone()
    if estimand=="published":
        if comp is None:return own,None,None,None
        ordinary=comp["anchor"]
        matched=ordinary+" [已付款本职]" if ordinary in ("Bard","Fighter","Ranger","Rogue") else ordinary
        return own,matched,ordinary,comp["source"]
    if estimand!="subclass_only":raise ValueError(estimand)
    if own["identity"].startswith(("base:","build:")) or "/" not in own["identity"]:
        raise KeyError(("a base class or independent build has no measured subclass-only contrast",own["identity"]))
    if comp:
        return own,comp["control"],None,comp["source"]
    if own["method"]=="official":
        return own,own["base"],None,"official catalogue and same allowed source shelf"
    table=db.execute("SELECT 1 FROM sqlite_master WHERE name='all_book_parent'").fetchone()
    parent=db.execute("SELECT control,source FROM all_book_parent WHERE child=?",(own["calculation_key"],)).fetchone() if table else None
    if not parent:raise KeyError(("no matched-shelf comparator has been measured",own["calculation_key"]))
    return own,parent["control"],None,parent["source"]

def dependencies(db,who,level,estimand,environment):
    own,matched,anchor,proof=lookup(db,who,estimand)
    pairs=[("subject",own["calculation_key"]),("fixed_bard","Bard")]
    if matched:pairs.append(("matched_book_parent" if estimand=="subclass_only" else "paid_parent",matched))
    if anchor:pairs.append(("official_anchor",anchor))
    result=[]
    for role,key in pairs:
        identity,shelf=parse_name(key)
        result.append(dict(role=role,identity=identity,shelf=shelf,variant=shelf,level=level,environment=environment,
                           pedigree=proof if role in ("paid_parent","matched_book_parent","official_anchor") else own["method"]))
    return result+[{"role":"ordinary_replacement","identity":"Ref","shelf":"same","source":"damage-score-reference.json","level":level,
                    "environment":"standard","unit":"target HP proportion"}]

def import_map(db):
    from .imports import start,finish
    file=HERE/"matched-books.csv";source,done=start(db,file,"all-subclass-same-shelf-pairs")
    db.execute("CREATE TABLE IF NOT EXISTS all_book_parent(child TEXT PRIMARY KEY,control TEXT NOT NULL,source INTEGER NOT NULL) WITHOUT ROWID")
    if done:return
    db.executemany("INSERT OR REPLACE INTO all_book_parent VALUES(?,?,?)",((k,v,source) for k,v in book_map().items()))
    finish(db,"all-subclass-same-shelf-pairs",source)
