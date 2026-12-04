"""Restore only released cohorts with a positively identified, now-fixed interface/input fault."""
from collections import defaultdict
from contextlib import closing
import itertools
import json
import os
from pathlib import Path
import re
import time
from .store import LANES,connection,digest
from .source_revision import needed,rules

def pool(cls,lv):
    return "primary" if lv%2 else "elastic" if int(digest((cls,lv))[:16],16)%8==0 else "secondary"

def resolved(e):
    msg=e.get("error","");tr=e.get("traceback","")
    from .menu_leases import TRANSITION,take
    if TRANSITION in msg and callable(take):return TRANSITION
    if "No module named 'strength.damage.yield_seat'" in msg:
        from .yield_seat import ElasticYield,due
        return "yield_seat" if callable(due) else None
    if "cannot import name 'approved_current'" in msg:
        from .alias_checks import approved_current
        return "approved_current" if callable(approved_current) else None
    if "FileNotFoundError" in msg:
        match=re.search("FileNotFoundError: .+?: '([^']+)'",tr)
        if match and Path(match[1]).is_file():return "FileNotFoundError"
    if "could not get source code" in msg and "bonus_price.py" in tr:
        from .bonus_price import solver
        from .store import legacy_imports
        legacy_imports()
        from dpr.resource_matrix import engine
        from official_damage_barbs_actions import priced_solver
        if solver(priced_solver(engine.solve_class_level),engine.solve_class_level):return "could not get source code"
    if "two confirmation seeds for each of eight common statue windows" in msg and "lorehold.py" in tr:
        from .lorehold import scopes
        import inspect
        if "sheet.lv<3" in inspect.getsource(scopes) and any(f"', {lv}, 0)" in msg for lv in (1,2)):
            return "two confirmation seeds for each of eight common statue windows"
    if "PrintedBranch" in msg and "has no attribute 'legacy_feature_names'" in msg:
        from .published import branches
        import inspect
        if 'getattr(sheet,"legacy_feature_names"' in inspect.getsource(branches):return "legacy_feature_names"
    if "branch_sheet()" in msg and "unexpected keyword argument 'printed_path'" in msg:
        from .printed_choices import selected_sheet
        if callable(selected_sheet):return "printed_path"
    if "cannot import name 'selected_sheet'" in msg:
        from .printed_choices import selected_sheet
        if callable(selected_sheet):return "selected_sheet"
    return None

def write(q,request):
    t=q.with_name(q.name+"."+str(os.getpid())+".part");t.write_text(json.dumps(request,ensure_ascii=False),"utf8");os.replace(t,q)

def targets(root,bad):
    wanted={f.stem.split("source-rule-",1)[1] for f in bad if f.name.startswith("source-rule-")};answer={}
    if not wanted:return answer
    with closing(connection(root/"damage.sqlite3")) as db:
        for who in rules()[0]:
            for shelf,lv,cls in db.execute("""SELECT i.shelf,c.level,i.base FROM identity i JOIN cell c ON i.id=c.who WHERE i.identity=? GROUP BY i.id,c.level""",(who,)):
                current=needed(who,lv)
                if not current:continue
                old={x[0] for x in db.execute("""SELECT a.rule FROM active_source_lane a JOIN cell c ON c.id=a.cell JOIN identity i ON i.id=c.who
                    WHERE i.identity=? AND i.shelf=? AND c.level=?""",(who,shelf,lv))}
                for n in range(6,0,-1):
                    for lanes in itertools.combinations(sorted(LANES),n):
                        vals=sorted((who,shelf,lv,lane) for lane in lanes)
                        for h in [digest(vals),*(digest((version,vals)) for version in old|{current})]:
                            if h[:20] in wanted:
                                answer['source-rule-'+h[:20]+'.json']={"operation":"printed-source-revision","flow_pool":pool(cls,lv),"cases":vals}
                            if len(answer)==len(wanted):return answer
    return answer

def recover(root):
    root=Path(root);d=root/"damage-work";p=d/"priority";bad=list((p/"failed").glob("*.json"));requests=targets(root,bad)
    for f in d.glob("interface-repair-*.json"):
        for r in json.loads(f.read_text()):
            requests['retry-interface-'+digest(r)[:16]+'.json']=r
    disp=[]
    for f in d.glob("queue-*/dispatch-*.json"):
        for e in json.loads(f.read_text()).get("failed",()):
            needle=resolved(e)
            if not needle:continue
            if not e.get("identity"):
                if needle!="yield_seat" or not e.get("group"):continue
                who,level,number=e["group"]
                from .scope import included
                from .assignment import policy,slot_for
                with closing(connection(root/"damage.sqlite3")) as db:
                    cls=db.execute("SELECT base FROM identity WHERE identity=?",(who,)).fetchone()[0]
                    choices=[tuple(r) for r in db.execute("""SELECT i.identity,i.shelf FROM identity i JOIN cell c ON c.who=i.id
                              WHERE i.base=? AND c.level=? GROUP BY i.id ORDER BY i.identity,i.shelf""",(cls,level))
                             if included(root,r[0]) and slot_for(r[0],cls,level,r[1]) is None]
                    # Original cohort labels report the first identity, not its
                    # shelf. If that book has two setups, verify both possible
                    # spans. Already signed neighbors will not roll again.
                    ix=[i for i,pair in enumerate(choices) if pair[0]==who]
                    if not ix:raise ValueError(("reported FLOW cohort absent from printed source",who,level))
                    count=(number+5)//6
                    members=sorted({(n,s,level) for i in ix for n,s in choices[i:i+count]})
                record={"operation":"reclaim-failed-group","reported_group":e["group"],"dispatcher":f.relative_to(d).as_posix(),
                        "physical_key":needle,"members":members,"flow_pool":pool(cls,level),"reason":"frozen runner dependency, complete plausible shelf span"}
                name="retry-interface-"+digest(record)[:16]+".json";requests[name]=record
                if not any((p/s/name).exists() for s in ("pending","claimed","failed","complete")):
                    write(p/"pending"/name,record);disp.append(name)
                continue
            who,lv,shelf=e["identity"],e["level"],e["shelf"];cls=who.split("/")[0];case=[who,shelf,lv]
            r={"operation":"reclaim-failed-group","reported_group":[who,lv,len(e["lanes"])],"dispatcher":f.relative_to(d).as_posix(),
                    "physical_key":needle,"members":[case],"source_case":case,"flow_pool":pool(cls,lv)}
            label="retry-interface-"+digest(r)[:16]+".json";requests[label]=r
            if not any((p/state/label).exists() for state in ("pending","claimed","complete","failed")):
                write(p/"pending"/label,r);disp.append(label)
    restored=[];archive=p/"recovered-interface";archive.mkdir(exist_ok=True)
    for file in bad:
        r=json.loads(file.read_text());msg=resolved(r)
        if not msg:continue
        req=r.get("request") or requests.get(file.name)
        if not req:continue
        hist=archive/(file.stem+"-"+str(int(1000*r["time"]))+".json");os.replace(file,hist)
        if not any((p/v/file.name).exists() for v in ("pending","claimed","complete")):write(p/"pending"/file.name,req)
        restored.append(file.name)
    return {"restored_priority":restored,"new_dispatch_retries":disp,"unresolved":[f.name for f in (p/"failed").glob("*.json")]}
