"""Validate the realized conditional opportunities, including subclass-specific Cleave weapon shares."""
from contextlib import contextmanager
from unittest.mock import patch
from .store import digest,packed,unpack

def shape(tables):
    from dpr.resource_matrix.subclasses.deployment import scope_name
    return {v:{scope_name(s):p for s,p in states.items()} for v,states in tables.items()}

def measured(value):
    from dpr.resource_matrix.subclasses.deployment import VARIANTS
    d=value.get("deployments",{})
    return {v:{k:r["weights"][v] for k,r in d.items()} if d else {"ordinary":1.} for v in VARIANTS}

def target_tags(db,menu,card,lane,*,persist=True):
    from dpr.resource_matrix import engine
    from dpr.resource_matrix.opportunity import requirement,independent_owner
    q=db.execute("SELECT payload FROM conditional_receipt WHERE menu=? AND kind='actual scope tags'",(menu,)).fetchone()
    if q is not None:return set(unpack(q[0]))
    old=db.execute("SELECT payload FROM conditional_receipt WHERE menu=? AND kind='confirmed joint offers'",(menu,)).fetchone()
    if not old:raise ValueError(("unverified final choices in a physical menu",menu))
    keys={r[0] for r in unpack(old[0])};tags=set();keys=sorted(keys)
    for i in range(0,len(keys),400):
        some=keys[i:i+400]
        tags.update(r[0] for r in db.execute("SELECT DISTINCT deployment FROM candidate WHERE id IN ("+",".join("?" for _ in some)+")",some))
    if lane.endswith("aoe"):
        compare=engine.alternatives("Fighter" if card.cls=="EldritchKnight" else card.cls,card.lv,lane,
                                    [r for r in card.ports[lane.replace("aoe","burst")] if independent_owner(r)])
        tags.update(requirement(r) for r,_ in compare)
    if persist:
        db.execute("INSERT OR IGNORE INTO conditional_receipt VALUES(?,?,?,?)",(menu,"*","actual scope tags",packed(sorted(tags))))
        db.commit()
    return tags

def match(db,menu,card,lane,value,*,persist=True):
    from dpr.area_conditions import CONDITIONS,PreparedScopes
    from dpr.resource_matrix.subclasses.deployment import relevant_scopes,required
    if not isinstance(card.scopes,PreparedScopes):return True,None
    # Actual long preparations are part of the original menu key. Only the
    # derived terrain, geometry and weapon choices can differ with equal raw arrays.
    tags=target_tags(db,menu,card,lane,persist=persist)
    if not any(CONDITIONS&required(x) for x in tags):return True,None
    wanted=shape(relevant_scopes(card.scopes,tags,lane))
    row=db.execute("SELECT payload FROM conditional_receipt WHERE menu=? AND kind='actual scope weights'",(menu,)).fetchone()
    got=unpack(row[0]) if row is not None else measured(value)
    return wanted==got,digest(wanted)

@contextmanager
def actual_tags(card,lane):
    from dpr.resource_matrix.subclasses import deployment
    current=deployment.relevant_scopes;captured={}
    def receipt(distributions,tags,lane=None):
        answer=current(distributions,tags,lane=lane)
        if distributions is card.scopes and lane==expected:captured.update(tags=sorted(tags),shape=shape(answer))
        return answer
    expected=lane
    with patch.object(deployment,"relevant_scopes",receipt):yield captured
