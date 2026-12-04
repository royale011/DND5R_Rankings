"""Joint AU Arcana-domain tests using a single actual spell target and Channel Arcana."""
import argparse
from dataclasses import dataclass, fields
from functools import cached_property
import gzip
from pathlib import Path
import sys
from unittest.mock import patch
from .arcana import THEURGY
from .core import PUB,LINKED,packed
from .current_control import file
from .store import FunctionStore
from strength.storage import atomic_bytes


def verify_level(stage,lv,*,scc="on",panel_only=False):
    sys.path.insert(0,str(PUB))
    import legacy_checks as deck
    from parity_probe_cards import install
    from characters import PublishedCard
    from .control_worker import _published
    install(scc)

    @dataclass(frozen=True)
    class ArcanaCard(PublishedCard):
        @cached_property
        def rules(self):
            out={k:list(v) for k,v in super().rules.items()}
            for k in ("guard","case"):
                out[k]=[(n,x) for n,x in out.get(k,[]) if n not in ("Tenacious Spell","Fortifying Spell")]
            # This trial hands the protected body to the caster. A spell that
            # only targets the caster cannot pay for protecting the companion.
            eligible_beneficial=("Mage Armor","Longstrider","Invisibility","Fly","Haste","Polymorph","Greater Invisibility","Cure Wounds",
                                 "Healing Word","Heal","Protection from Energy","Protection from Evil and Good","Freedom of Movement","Aid")
            if any(self.base_access(n) for n in eligible_beneficial):out["guard"].append(("Fortifying Spell","2d8+level"))
            out["case"].append(("Tenacious Spell","tenacious"))
            return {k:tuple(v) for k,v in out.items()}

    original=deck.counterfactual
    def convert(key,lv,linked):
        for p,c in original(key,lv,linked):
            if c.key!=THEURGY or lv<3:yield p,c;continue
            yield p,ArcanaCard(**{f.name:getattr(c,f.name) for f in fields(PublishedCard)})
    if panel_only:
        with patch.object(deck,"counterfactual",convert):return _published(THEURGY,lv,False,())
    path=file(THEURGY,lv)
    if path.is_file():return
    with FunctionStore(stage) as store:
        _,_,old=store._data(1,THEURGY,lv,"standard",0)
        off,t0=_published(THEURGY,lv,False,())
        with patch.object(deck,"counterfactual",convert):
            on,t1=_published(THEURGY,lv,False,())
        mismatches=[(i,j,off[i][j],old["panel"][i][j]) for i in range(11) for j in range(4) if abs(off[i][j]-old["panel"][i][j])>2e-8]
        m2=[(j,t0[j],old["civil"][2+j]) for j in range(4) if abs(t0[j]-old["civil"][2+j])>2e-8]
        payload={"identity":THEURGY,"level":lv,"before":off,"after":on,"transport_before":t0,"transport_after":t1,
                 "mismatch":[*mismatches,*m2],"cost":"one shared short-rest Channel Arcana. Each independent question starts with its own fixed budget."}
        dest=path if not payload["mismatch"] else path.with_suffix(".mismatch.gz")
        dest.parent.mkdir(parents=True,exist_ok=True)
        atomic_bytes(dest,gzip.compress(packed(payload).encode(),compresslevel=5,mtime=0))
        if payload["mismatch"]:raise ValueError(payload["mismatch"][:4])
    print("Arcana controlled",lv,flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("root",type=Path);p.add_argument("levels",nargs="+",type=int)
    p.add_argument("--panel",choices=("on","off"))
    args=p.parse_args()
    for lv in args.levels:
        if args.panel:print(packed(verify_level(args.root,lv,scc=args.panel,panel_only=True)))
        else:verify_level(args.root,lv)
