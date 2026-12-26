"""Run present, paid remedies only on actually reached nodes of the same trajectory."""

import json
import lzma
import sys
from pathlib import Path

from strength.adventure import refuge_margin, rejoin
from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.convoy_edition import change
from strength.adventure.validation import digest

if __package__:
    from . import bedside_day as day
else:
    import bedside_day as day

case = day.base.case


def edition(root):
    p = root / "vault" / day.CODE
    if not p.exists():
        p = day.resume.edition(root)
    require(p.name == day.CODE, "wrong base")
    f = opened(p)
    change(
        f,
        case.camp.DAY,
        [
            (
                "at(o.actorId)==='g31-rim'||at(o.actorId)==='area31'&&parts===4&&body(patient).hp<=1",
                "['g31-rim','g33-rim'].includes(at(o.actorId))||at(o.actorId)==='area31'&&parts===4&&body(patient).hp<body(patient).p.hp",
            ),
        ],
    )
    change(
        f,
        case.camp.POLICY,
        [
            (
                "  if(me().own.state.hp===1&&!select",
                """  if((me().own.state.hp===1||options.advanceHeal&&me().own.state.hp*2<me().own.state.maxHp)&&!select""",
            ),
            (
                "    if(!up(p,id))return 'healer down';",
                """    if(!up(p,id)){
      p.lastChance();
      options.check('court saves');
      if(!up(p,id))return 'healer down';
    }""",
            ),
            (
                "    if(!up(p,id)){options.check('unavailable');return 'bedside unresolved';}",
                """    if(!up(p,id)){
      options.check('unavailable');p.lastChance();options.check('bedside saves');
      if(!up(p,id))return 'bedside unresolved';
    }""",
            ),
        ],
    )
    return seal(root / "vault", f)


def driver():
    standard = refuge_margin.relay.driver()
    updated = refuge_margin.driver()
    anchor = " const beforeKey=p.view(W);"
    a, b = standard.split(anchor)
    require(updated.startswith(a) and updated.endswith(anchor + b), "different margin")
    pre = updated[len(a) : -len(anchor + b)]
    old = case.driver()
    require(
        old.count(anchor) == 1 and old.count("const settings={bed:") == 1,
        "different first turn",
    )
    return old.replace(anchor, pre + anchor).replace(
        "const settings={bed:",
        "const settings={advanceHeal:q.strategy==='advance',bed:",
    )


def paths(contacts, missions):
    with lzma.open(missions / day.TAPE) as after:
        for early in day.resume.initial(contacts):
            deep = day.resume.active(early)
            prior = json.loads(next(after)) if deep else early
            require(prior["q"] == early["q"], "changed declaration")
            q = prior["q"]
            # A second check at g33 only when the earlier visit warrants
            # it. A new charge in the lab must replay all of the later visits.
            if prior["stop"] in (
                "healer down",
                "bedside unresolved",
            ) or refuge_margin.applies(prior):
                yield q | {"strategy": "same"}, prior
            if deep and q["aid"] == "both":
                yield q | {"strategy": "advance"}, early
        require(not after.read(1), "extra version")


def label(d):
    return "respond" + d.name[:10] + digest(driver())[:6]


if __name__ == "__main__":
    root, contacts, missions = map(Path, sys.argv[1:4])
    d = edition(root)
    cases = [q for q, _ in paths(contacts, missions)]
    print(d.name, len(cases), flush=True)
    rejoin.execute(root, int(sys.argv[4]), d, driver(), label(d), cases)
