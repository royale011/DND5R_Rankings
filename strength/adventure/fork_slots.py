"""Does using a recovered spell slot at the first chance explain the change?"""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import fork_lamps as light
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import verify_bundle

c, f = light.c, light.f
PLANS = ("keep", "threat")


def binding(parent, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external")
    root = out / "programs"
    root.mkdir(parents=True, exist_ok=True)
    codes = {}
    for key, h in load(parent, "links").items():
        if not key.endswith("-main"):
            continue
        folder = parent / "programs" / h
        verify_bundle(folder, h)
        for policy in PLANS:
            files = opened(folder)
            helper = """    // An available ranged cantrip and an actual alternative slot.
    // This actor knows the nearby party's condition. The room's hidden
    // future, the result of the next die and the referee's score are absent.
    function withhold(i,where,range,alarm){
      const a=day.party[i];
      if(i!==0||range>60||a.p.cls!=='Wizard'||a.slots.reduce((sum,k)=>sum+k,0)!==1||
          !a.can('Magic Missile',1,{adventureFamily:'slot'})||!a.can('Ray of Frost',0,{adventureFamily:'cantrip'}))return false;
      const wounded=day.party.filter(t=>!able(t)||2*t.hp<=t.p.hp).length;
      const hold='POLICY'==='keep'||(!alarm&&wounded===0);
      (observed.saving??=[]).push({at:frame.now,where,range,alarm,wounded,hold,slots:a.slots.slice()});
      return hold;
    }
""".replace("POLICY", policy)
            f.change(
                files,
                "adventure/ambush_turns.mjs",
                [
                    ("  function pcTurn(_,i){", helper + "  function pcTurn(_,i){"),
                    (
                        "    if(i===0&&range<=120){const rank=cast(i,'Magic Missile',1);",
                        "    if(i===0&&range<=120&&(current!=='h6'||!withhold(i,'h6',range,false))){const rank=cast(i,'Magic Missile',1);",
                    ),
                    (
                        "p.cls==='Wizard'&&range<=120&&cast(i,'Magic Missile',1);",
                        "p.cls==='Wizard'&&range<=120&&!withhold(i,'west',range,r===lookout)&&cast(i,'Magic Missile',1);",
                    ),
                ],
            )
            f.change(
                files,
                "adventure/well_practice.mjs",
                [("return {q,lamps,bend:", "return {q,saving:state.saving??[],lamps,bend:")],
            )
            codes[policy + "-" + key] = seal(root, files).name
    if not (out / "links.gz").exists():
        record(out, "links", codes)
    require(load(out, "links") == codes, "different policy")
    return codes


def tasks(home):
    for l in (1, 2):
        for typ in ("aid", "faces"):
            base = f"together-scout-full-{l}-{typ}"
            for policy in PLANS:
                yield (
                    base + "-" + policy,
                    "full",
                    l,
                    policy,
                    policy + "-" + typ + "-main",
                    load(home / "rest", base),
                )


def verify(before, x, plan):
    require(
        all(
            before[k] == x[k]
            for k in ("q", "bend", "contact", "meeting", "obstacles", "look", "exit", "cargo")
        ),
        "earlier change",
    )
    for event in x["saving"]:
        require(
            sum(event["slots"]) == 1
            and event["range"] <= 60
            and event["at"] > x["bend"]["finish"]
            and event["hold"] == (plan == "keep" or not event["alarm"] and not event["wounded"]),
            "different trigger",
        )
    if not any(y["hold"] for y in x["saving"]):
        light.inspect(before, {k: v for k, v in x.items() if k != "saving"})
    else:
        at = next(y["at"] for y in x["saving"] if y["hold"])
        require(
            [t for t in x["cost"] if t[0] < at] == [t for t in before["cost"] if t[0] < at]
            and any(t[0] == at and t[1] == "wizard" and t[2] == "Ray of Frost" for t in x["cost"])
            and any(t[0] == at and t[1] == "wizard" and t[2] == "Magic Missile" for t in before["cost"]),
            "missing alternative",
        )


def play(home, n):
    require(1 <= n <= 16, "physical")
    out = home / "last"
    codes = binding(home / "lamps", out)
    for label, s, l, policy, key, rows in tasks(home):
        data = c.launch(out, label, codes[key], [x["q"] for x in rows], n)
        for x, y in zip(rows, data, strict=True):
            verify(x, y, policy)


if __name__ == "__main__":
    play(Path(sys.argv[1]), int(sys.argv[2]))
