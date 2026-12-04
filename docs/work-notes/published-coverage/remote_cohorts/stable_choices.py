"""Index an already scored party table; preserve the original first-maximum selection."""
from contextlib import contextmanager
from functools import cache
import hashlib
import inspect
import json
import math
from pathlib import Path
import textwrap

GUARDS={
    "best":"6a29c5c4a952fd6fa9b332968a8429a54fcb985f735e57074bd70e8a03c60dde",
    "init":"edd0a64e8fa164fdfa4b3a04bc275b00762a9ab60bec1868911dd9456b100a28",
    "value":"baea1924c1fa9bea619311fe0a496f301abfa012f6109560c9dbcc5426619195",
    "fits":"809af4aad0445fc372917f3a26a6b8b1f0ffec344bc0d0de60cbe283547af316",
    "allowed":"dd08892dda28e437857e036b7c397a35554d7b142125811c28e751579171dae4",
    "required":"2484b18e4bff71e698ab47b78c94407decb2964dd73cf6edf7a89c10b6e9597d",
}


def lookup(owner, key, state, scope, fits, allowed):
    memo=getattr(owner,"_original_ordered_party_tables",None)
    if memo is None or memo[0] is not owner.tables:
        # paired_capture can shallow-copy the owner and give its counterfactual
        # a new tables dictionary. The two sets of winners stay independent.
        memo=owner._original_ordered_party_tables=(owner.tables,{})
    table=owner.tables[key]
    part=memo[1].get(key)
    if part is None or part[0] is not table:
        items=list(table.items())
        finite=all(math.isfinite(v[0]) for _,v in items)
        # Python's descending sort is stable. Equal scores retain the original
        # table's insertion order, exactly as max(key=...) did.
        ordered=sorted(items,key=lambda item:item[1][0],reverse=True) if finite else None
        part=memo[1][key]=(table,ordered,{})
    _,ordered,by_state=part
    if ordered is None:
        return max((v for (req,tag),v in table.items() if fits(req,state) and allowed(tag,scope)),
                   key=lambda v:v[0],default=(0.,0.))
    if state not in by_state:
        by_state[state]=[(tag,v) for (req,tag),v in ordered if fits(req,state)]
    for tag,value in by_state[state]:
        if allowed(tag,scope):
            return value
    return (0.,0.)


@cache
def source(fn):
    text=textwrap.dedent(inspect.getsource(fn))
    return text,hashlib.sha256(text.encode()).hexdigest()


@contextmanager
def indexed(*, require_match=False, only_levels=None):
    from dpr.resource_matrix.scoring import fits
    from dpr.resource_matrix.subclasses.deployment import allowed,required
    from dpr.resource_matrix.subclasses.party_model import PartyChoices
    original=PartyChoices.best
    methods={"best":original,"init":PartyChoices.__init__,"value":PartyChoices.value,
             "fits":fits,"allowed":allowed,"required":required}
    try:
        verified=all(source(fn)[1]==GUARDS[k] for k,fn in methods.items())
    except (TypeError,OSError):
        verified=False
    if not verified:
        if require_match:raise ValueError("original party ordering or eligibility code changed")
        yield False
        return
    text=source(original)[0]
    old='''        self.results[cache]=max((val for (req,tag),val in self.tables[key].items()
                                 if fits(req,state) and allowed(tag,scope)),
                                key=lambda x:x[0],default=(0.,0.))'''
    if text.count(old)!=1:
        raise ValueError("the certified selection site moved")
    namespace={}
    new="        self.results[cache]=_cohort_first_eligible(self,key,state,scope,fits,allowed)"
    exec(compile(text.replace(old,new),"<stable first maximum of the original party table>","exec"),
         {**original.__globals__,"_cohort_first_eligible":lookup},namespace)
    preferred=namespace["best"]
    if only_levels is not None:
        def by_level(self,*args,**kw):
            method=preferred if getattr(self,"level",None) in only_levels else original
            return method(self,*args,**kw)
        PartyChoices.best=by_level
    else:
        PartyChoices.best=preferred
    try:
        yield True
    finally:
        PartyChoices.best=original


@cache
def _allowed(path,changed_ns,size):
    proof=json.loads(path.read_bytes())
    here=Path(__file__).resolve()
    if (proof.get("implementation_sha256")!=hashlib.sha256(here.read_bytes()).hexdigest()
            or proof.get("guards")!=GUARDS or proof.get("exact_randomized_choices",0)<15000):
        return frozenset()
    tests=proof["controls"]
    if (len(tests)<8 or any(r["actual"]!=r["reference"] for r in tests)
            or not any(r["party_changed"] for r in tests)
            or not any(r["retained"] for r in tests)
            or not all(proof["boundaries"].get(k) is True for k in (
                "stable_tie","scope_filter","payment_and_baseline","separate_shadow","nonfinite_original"))):
        return frozenset()
    eligible=set()
    for cls,lv in proof["enabled"]:
        matches=[r for r in tests if r["cls"]==cls and r["lv"]==lv and r.get("old_cpu") and r.get("indexed_cpu")]
        if cls in ("Bard","Wizard","Sorcerer") and matches and sum(r["indexed_cpu"] for r in matches)<.88*sum(r["old_cpu"] for r in matches):
            eligible.add((cls,lv))
    return frozenset(eligible)


def qualified(proof_path=None):
    path=Path(proof_path) if proof_path is not None else Path(__file__).with_name("choice-order-controls.json")
    try:
        info=path.stat()
        return _allowed(path.resolve(),info.st_mtime_ns,info.st_size)
    except (OSError,KeyError,TypeError,ValueError):
        return frozenset()


@contextmanager
def verified(cls,lv=None,*,proof_path=None,require_match=False):
    """Use existing first-maximum results only for a measured profitable class and level.

    A caller that knows the class but not the level may omit lv. The original
    PartyChoices instance then supplies its actual level at the call site.
    """
    pairs=qualified(proof_path)
    levels=frozenset(level for who,level in pairs if who==cls)
    if not levels or lv is not None and lv not in levels:
        if require_match:raise ValueError("class or level has not qualified for indexed party selection")
        yield False
        return
    with indexed(require_match=require_match,only_levels=levels if lv is None else None) as ok:
        yield ok
