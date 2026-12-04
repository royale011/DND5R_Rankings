"""Match the original delivery, its same-publication comparator and the official anchor on the same task."""
import gzip
import json
from collections import defaultdict
from math import fsum
from .store import HERE,ROOT,PREVIEW,CN,add_source,digest,file_sha,parse_name,read_rows

def import_matched(db):
    tables="""
    CREATE TABLE IF NOT EXISTS comparator(person INTEGER NOT NULL REFERENCES identity,control TEXT NOT NULL,anchor TEXT NOT NULL,source INTEGER NOT NULL,
        PRIMARY KEY(person)) WITHOUT ROWID;
    CREATE TABLE IF NOT EXISTS control_lane(who TEXT NOT NULL,level INTEGER NOT NULL,lane TEXT NOT NULL,n REAL NOT NULL,own REAL NOT NULL,
        n_self REAL,n_unit REAL,own_self REAL,own_unit REAL,source INTEGER NOT NULL,proof TEXT NOT NULL,PRIMARY KEY(who,level,lane)) WITHOUT ROWID;
    CREATE TABLE IF NOT EXISTS control_local(who TEXT NOT NULL,level INTEGER NOT NULL,region TEXT NOT NULL,ordinal INTEGER NOT NULL,
        mixed REAL NOT NULL,bard REAL NOT NULL,source INTEGER NOT NULL,PRIMARY KEY(who,level,region,ordinal)) WITHOUT ROWID;
    """
    db.executescript(tables)
    from .imports import start,finish
    maps=HERE/"matched-books.csv"
    ev,done=start(db,maps,"book-parent-map")
    if not done:
        aset={r["calculation_key"]:r for r in db.execute("SELECT * FROM identity")}
        official=set(("Artificer","Barbarian","Bard","Cleric","Druid","Fighter","Monk","Paladin","Ranger","Rogue","Sorcerer","Warlock","Wizard"))
        for r in read_rows(maps):
            child=aset.get(r["受评身份与真实书架"])
            if child is None or child["method"]!="branch-pair" or child["base"] not in official:continue
            db.execute("INSERT OR REPLACE INTO comparator VALUES(?,?,?,?)",
                       (child["id"],r["使用同书目的本职对照"],child["base"],ev))
        finish(db,"book-parent-map",ev)
    donors=HERE/"book-parent-measured-damage.csv.gz"
    ev,done=start(db,donors,"book-parent-damage-confirmations")
    if not done:
        keys={r[0] for r in db.execute("SELECT control FROM comparator")}
        combined=defaultdict(dict)
        for r in read_rows(donors):
            if r["身份"] not in keys:continue
            key=(r["身份"],int(r["等级"]),CN[r["分项"]]);seed=int(r["种子"])
            if seed in combined[key]:raise ValueError(("duplicate comparator confirmation",key,seed))
            combined[key][seed]=tuple(float(r[col]) for col in ("N实际模拟削血%","own实际模拟削血%","N本人%","N部署%","own本人%","own部署%"))
        for key,entries in combined.items():
            if len(entries)!=2:raise ValueError(("two comparator confirmations required",key,entries.keys()))
            cols=[fsum(x[i] for x in entries.values())/2 for i in range(6)]
            db.execute("INSERT OR REPLACE INTO control_lane VALUES(?,?,?,?,?,?,?,?,?,?,?)",(*key,*cols,ev,digest(entries)))
        finish(db,"book-parent-damage-confirmations",ev)
    from .regions import source
    path=source()
    ev,done=start(db,path,"book-parent-regional-windows")
    if not done:
        controls={r[0] for r in db.execute("SELECT DISTINCT control FROM comparator")}
        for r in read_rows(path):
            if r["身份"] in controls:
                db.execute("INSERT OR REPLACE INTO control_local VALUES(?,?,?,?,?,?,?)",(r["身份"],int(r["等级"]),r["环境"],int(r["窗口"]),
                           float(r["设定混合净增pp"])-float(r["通用混合净增pp"]),float(r["设定诗人净增pp"])-float(r["通用诗人净增pp"]),ev))
        finish(db,"book-parent-regional-windows",ev)


def adjust(db,rows,who,level,team,reference,pair,subject,local_fraction,region,estimand,overlay=None):
    which=int(team=="bard")
    from .comparison_keys import lookup
    own,control_key,anchor_key,source=lookup(db,who,estimand)
    if not control_key:return rows
    comp={"control":control_key,"anchor":anchor_key,"source":source}
    query="""SELECT c.lane,p.* FROM personal p JOIN cell c ON c.id=p.cell
             JOIN identity i ON i.id=c.who WHERE i.calculation_key=? AND c.level=?"""
    anchored={r["lane"]:r for r in db.execute(query,(comp["anchor"],level))}
    bard={r["lane"]:r for r in db.execute(query,("Bard",level))}
    measured={r["lane"]:r for r in db.execute("SELECT * FROM control_lane WHERE who=? AND level=?",(control_key,level))}
    # A published, source-matched regular parent can share the very same current
    # signed figure. Preserve that cell and its proof, including before subclass choice.
    regular={r["lane"]:r for r in db.execute(query,(control_key,level))}
    if overlay:
        by_name=lambda k:db.execute("SELECT id FROM identity WHERE calculation_key=?",(k,)).fetchone()
        anchored=overlay.person(by_name(comp["anchor"])[0],level) if anchor_key else {}
        bard=overlay.person(by_name("Bard")[0],level)
        control_person=by_name(control_key)
        if control_person:regular=overlay.person(control_person[0],level)
    if regular:measured=regular
    matched_choices={}
    if estimand=="subclass_only" and regular:
        from .choice_decomposition import reprice
        used=db.execute("SELECT id FROM identity WHERE calculation_key=?",(control_key,)).fetchone()
        if used is not None:matched_choices=reprice(db,who,used[0],level,overlay)
    if len(measured)!=6 or (anchor_key and len(anchored)!=6):raise KeyError(("missing same-shelf damage comparator",comp["control"],level))
    for r in rows:
        lane=r["lane"];view=r["view"].lower()
        child=r["raw_seat_pp"];a=anchored.get(lane);p=measured[lane];b=bard[lane]
        other=float(b[view])/100;ref=reference(level,lane)
        anchor=pair(float(a[view])/100,ref,other)[which] if a else 0.
        population_control=pair(float(p[view])/100,ref,other)[which]
        matched=matched_choices.get(lane)
        control=pair(float(matched[view])/100,ref,other)[which] if matched else population_control
        window=r["evidence"].get("window")
        if estimand=="subclass_only" and local_fraction and window is not None:
            # Both raw physical endpoints are tested in the shared generic scenario.
            # Their independent setting bridge, where available, has the child's scenario mix.
            col="bard" if which else "mixed"
            lc=db.execute("SELECT "+col+" FROM control_local WHERE who=? AND level=? AND region=? AND ordinal=?",
                          (control_key,level,region,window)).fetchone()
            anchor_where=db.execute("""SELECT l.local_"""+col+" - l.generic_"+col+""" FROM local_window l
                JOIN identity i ON i.id=l.who WHERE i.calculation_key=? AND l.level=? AND l.environment=? AND l.ordinal=?""",
                (comp["anchor"],level,region,window)).fetchone()
            if lc is None:
                # A source with a setting comparison needs the actual child's local
                # counterfactual; an unavailable paired control cannot be replaced by zero.
                raise KeyError(("missing regional same-book parent",comp["control"],level,region,window))
            control+=local_fraction*lc[0]
        if estimand=="subclass_only":
            r["portfolio_selection_pp"]=control-population_control
            r["population_contrast_pp"]=child-population_control
            r["matched_configurations"]=matched["terms"] if matched else None
            r["within_career_confirmed"]=bool(matched) or control_key.startswith("base:@shelf/")
        r["uncalibrated_seat_pp"]=child
        r["raw_seat_pp"]=child-control+anchor
        r["evidence"]["calibration"]={"identity":subject,"child_pp":child,"estimand":estimand,"control":control_key,"same_shelf_control":comp["control"],"control_pp":control,
                                      "anchor":comp["anchor"],"anchor_pp":anchor,"control_receipt":p["proof"],"anchor_receipt":a["proof"] if a else None,
                                      "source":comp["source"]}
    return rows
