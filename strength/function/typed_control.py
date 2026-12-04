"""Apply one paid source or a joint set to every legal actor in the independent task deck."""
from contextlib import contextmanager, redirect_stdout
from contextvars import ContextVar
from functools import cache
import io
import json
import subprocess
import sys
from .core import PUB,ROOT,packed
from .store import ReplayRequired

SKILL_ABILITY={"Athletics":"str","Stealth":"dex","Tools":"dex","Investigation":"int","Arcana":"int","Perception":"wis","Survival":"wis",
               "Insight":"wis","Persuasion":"cha","Deception":"cha","Intimidation":"cha","Nature":"int","Medicine":"wis"}


def calculate(request):
    sys.path.insert(0,str(PUB));import legacy_checks
    import task_permissions
    from actor import Subject
    from cards import Card
    from characters import PublishedCard
    from barbs_control import withstand
    from mechanics import R
    from parity_probe_cards import install
    from .control_worker import run
    install(request["mode"])
    reach=float(request["range"])
    def reaction(c,ready,original):
        if request["mode"]!="on":return original
        vals=[withstand(c,ready,original,distance=0,visible=True) if d<=reach else original for d in (30,90)]
        return R((vals[0].p+vals[1].p)/2,"30尺与90尺分别检查真实射程和反应竞争")
    task_permissions.reaction_defense=reaction
    depth=ContextVar("before_grant",default=False)
    @contextmanager
    def previous():
        tok=depth.set(True)
        try:yield
        finally:depth.reset(tok)
    def applications(c):
        existing={s for s in SKILL_ABILITY if c.trained(s)}
        skills=set(existing);saves={};blocked=[]
        for d in request["custom"]:
            if c.cls not in d["eligible_classes"] or c.lv<int(d.get("min_level",1)):continue
            gates=d.get("eligibility",{})
            if gates.get("required_prepared") and gates["required_prepared"] not in c.known:continue
            if gates.get("requires_item") and gates["requires_item"] not in c.gear:continue
            if gates.get("requires_feature"):
                ok=any(x.get("name")==gates["requires_feature"] for x in getattr(c,"effects",()))
                if not ok:continue
            pay=d.get("payment",{});kind=d["type"]
            if kind=="trained_skill" and d["skill"] in skills:continue
            if pay.get("type")=="replace_skill":
                old=pay["skill"]
                if old not in skills or c.mod(old,SKILL_ABILITY[old])!=c.stat(SKILL_ABILITY[old])+c.prof:continue
                skills.remove(old)
            elif not d.get("independent_grant"):
                blocked.append((d["resource_id"],pay));continue
            if kind=="trained_skill":skills.add(d["skill"])
            elif kind=="save_bonus":
                attribute=d.get("ability",d.get("attribute"))
                value=d.get("amount",d.get("bonus"))
                if attribute not in ("str","dex","con","int","wis","cha") or type(value) is not int:
                    blocked.append((d["resource_id"],"needs an integer ability-save bonus"));continue
                saves[attribute]=saves.get(attribute,0)+value
            else:blocked.append((d["resource_id"],"needs a granted-spell capacity and school adapter"))
        if blocked:raise ReplayRequired({"unsupported_payments_or_grants":blocked})
        return existing,skills,saves
    @cache
    def paid(c):
        with previous():return applications(c)
    previous_methods={(c,s):getattr(c,s) for c in (Card,Subject,PublishedCard) for s in ("trained","mod","save_mod")}
    def changed(c,s):
        original=previous_methods[c,s]
        def method(card,what,*args):
            if depth.get():return original(card,what,*args)
            with previous():base=original(card,what,*args)
            former,current,saves=paid(card)
            if s=="trained":return (what in current) if what in SKILL_ABILITY else base
            if s=="mod":return base+card.prof*(int(what in current)-int(what in former))
            return base+saves.get(what,0)
        return method
    for (cls,name) in previous_methods:setattr(cls,name,changed(cls,name))
    try:return run(request)
    finally:
        for (cls,name),old in previous_methods.items():setattr(cls,name,old)


def measure(co,who,lv,opt,arm):
    q={"cohort":co,"identity":who,"level":lv,"mode":opt["scc"] if arm=="after" else "on",
       "range":opt["range"] if arm=="after" else 60,"custom":opt["custom"] if arm=="after" else [],
       "flags":sorted(opt["flags"] if arm=="after" else opt["before_flags"])}
    p=subprocess.run([sys.executable,"-B","-m","strength.function.typed_control"],input=packed(q).encode(),stdout=subprocess.PIPE,stderr=subprocess.PIPE,cwd=ROOT)
    if p.returncode:raise ReplayRequired({"identity":who,"level":lv,"missing":"independent task or payment adapter","cause":p.stderr.decode(errors="replace")[-1200:]})
    return json.loads(p.stdout)


if __name__=="__main__":
    q=json.loads(sys.stdin.buffer.read())
    with redirect_stdout(io.StringIO()):value=calculate(q)
    sys.stdout.buffer.write(packed(value).encode())
