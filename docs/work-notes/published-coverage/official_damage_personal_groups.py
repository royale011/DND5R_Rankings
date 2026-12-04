"""Find the coarse pools which can keep an affordable single-target die job."""
from collections import defaultdict
from functools import cache
import hashlib
from pathlib import Path
from dpr.resource_matrix.model import Access
from dpr.resource_matrix.scoring import fits


@cache
def checked_scorer():
    from dpr.resource_matrix import engine
    root=Path(engine.__file__).parent
    files=("engine.py","attribution.py","opportunity.py","scoring.py","subclasses/deployment.py","subclasses/actor_origins.py")
    actual=hashlib.sha256(b"\0".join((root/name).read_bytes() for name in files)).hexdigest()
    return actual=="1484fe5a78b9fdeb952c8a50f6f3999a001a78cae7962c1642d232b26cdf5ca9"


def shape(turns):
    def event(e):
        return e["kind"],e.get("weapon"),e.get("bonus"),e.get("flat"),e.get("dc"),len(e.get("dice",()))
    return tuple((len(turn),event(turn[0]),event(turn[-1])) if turn else () for turn in turns)


def groups(routes,ranged=False):
    affordable=Access(spend=1)
    included={(r.access,r.deploy) for r in routes if fits(r.access,affordable) or r.name=="随身短弓"}
    physical=defaultdict(list);pending=[]
    def add(turns):
        tag=shape(turns);eligible=physical[tag]
        if turns not in eligible:
            eligible.append(turns)
            pending.append((tag,turns))
    for r in routes:
        if fits(r.access,affordable):add(r.turns)
    if ranged:
        # A retained near throw can force its long throw to survive. Work
        # backwards from every observable physical job through every possible
        # pair, including aliases in unaffordable pools. Taking the transitive
        # closure also covers a long-throw die job reused as another near throw.
        near=defaultdict(list);far=defaultdict(list)
        for r in routes:
            key=(r.name.replace("［长投］","［近投］"),r.access,r.loadout,r.deploy)
            if "［近投］" in r.name:near[key].append(r.turns)
            if "［长投］" in r.name:far[shape(r.turns)].append((key,r.turns))
        while pending:
            tag,turns=pending.pop()
            for key,candidate in far.get(tag,()):
                if candidate==turns:
                    for before in near.get(key,()):add(before)
    # A die job may enter the final set through an otherwise unaffordable
    # route with the same physical action. Include that complete resource
    # and deployment pool, including all its competitors and all duplicates.
    for r in routes:
        key=r.access,r.deploy
        if key not in included and any(r.turns==candidate for candidate in physical.get(shape(r.turns),())):
            included.add(key)
    return [r for r in routes if (r.access,r.deploy) in included]
