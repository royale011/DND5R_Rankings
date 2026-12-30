"""Finite stocks on the returning column only. Reuse a tape until it would overdraw."""

import json
import sys
from pathlib import Path

from . import legion_edition as series
from . import legion_field as spell
from .chain_catalog import read, require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode

FIELD = "4713d6da42fd17b02ebae4546c078e93d30729814bd0aea536760583f56d3342"
RULE = (
    "book/book-mm.json",
    "/bookData/0/data/0/entries/5/entries/16/entries/3/entries/0",
)
THROWN = ("Thayan Warrior", "Orc", "Dread Warrior")
BOW = ("Wight", "Gnoll", "Skeleton")


def stock(q):
    result = {}
    for person in q["detail"]["people"]:
        name = person["type"]
        if name not in THROWN + BOW:
            continue
        faces = 4 if name in THROWN else 10
        rolls = []
        for i in (0, 1):
            base = ["2E/roam/stock/v1", q["level"], q["seed"], person["id"], i]
            for attempt in range(16):
                d = int(digest([*base, attempt])[:8], 16)
                if d < 2**32 - 2**32 % faces:
                    rolls.append(1 + d % faces)
                    break
        require(len(rolls) == 2, "failed to draw ammunition")
        result[person["id"]] = rolls
    return result


def shortages(v):
    remaining = {k: sum(x) for k, x in stock(v["q"]).items()}
    missing = {}
    # All affected parent attacks are ranged from the common arrival point.
    for at, x, n, hits in v["salvos"]:
        if x in remaining:
            remaining[x] -= len(hits)
            if remaining[x] < 0:
                missing.setdefault(x, at)
    return missing


def build(root):
    path = root / "vault" / FIELD
    if not path.exists():
        path = spell.build(root)
    require(path.name == FIELD, "changed column")
    text = read(*RULE)
    require(
        digest(text)
        == "df2acfd4abab151187e40e991f657777799e0b2ef2d19e4ac79dc4347761ba1a",
        "different MM",
    )
    f = opened(path)
    f["ammunition.json"] = encode({"source": RULE, "digest": digest(text)})
    change(
        f,
        "doomvault_approach.mjs",
        [
            (
                "  function weapon(id,target){",
                """  const loads=new Map(Object.entries(group.stock).map(([id,[a,b]])=>[id,a+b]));
  const empty=id=>loads.get(id)===0;
  const closeQuarters={
    Wight:[4,dicePart(1,8,2,'slashing'),5,5,2],Skeleton:[4,dicePart(1,6,2),5,5],
  };
  function weapon(id,target){
    if(empty(id))return dist(id,target)<=5?(closeQuarters[kind(id)]??attacks[kind(id)].melee):null;""",
            ),
            ("if(meleeOnly(id)&&(!inField", "if((meleeOnly(id)||empty(id))&&(!inField"),
            (
                "const [mod,part,short,,count=1]=weapon(id,target);",
                """const [mod,part,short,,number=1]=weapon(id,target);
      const limited=loads.has(id)&&weapon(id,target)===rangedProfile(id);
      const count=limited?Math.min(number,loads.get(id)):number;""",
            ),
            (
                "undead(id)?rangedProfile(id)[3]:5",
                "undead(id)&&!empty(id)?rangedProfile(id)[3]:5",
            ),
            (
                "{hits,u,target,steps},[...checks",
                "{hits,u,target,steps,limited},[...checks",
            ),
            (
                "payload:{hits,u,target,steps}})=>{",
                """payload:{hits,u,target,steps,limited}})=>{
      if(limited){
        const actor=ctx.actorId,before=loads.get(actor),after=before-steps.length;
        if(after<0)throw Error('empty quiver');
        loads.set(actor,after);
        note('ammunition',{actor,before,after,point:at(actor)});
      }""",
            ),
        ],
    )
    change(
        f,
        "doomvault_approach.mjs",
        [("returning:!!visit&&", "returning:!!group.tactic&&!!visit&&")],
    )
    return seal(root / "vault", f)


def driver():
    return spell.driver().replace(
        "return {q,field,remaining,",
        """const stocks=r.history.filter(e=>e.kind==='ammunition');
 return {q,stocks,field,remaining,""",
    )


def refill(q):
    return q | {"detail": q["detail"] | {"stock": stock(q)}}


def records(base):
    for k, e, group, dice, q in series.draw.cases(base):
        if q is not None:
            yield k, "outpost", "fixed", q
            if spell.possible(e, q):
                for t in spell.TESTS:
                    yield k, "field", t, spell.adapt(q, t)


def run(root, n):
    code = build(root)
    print(code.name, digest(driver()), flush=True)

    def candidates():
        for k, group, t, q in records(series.roving.sources()):
            v = json.loads((root / group / (digest(q) + ".json")).read_bytes())
            require(
                v["q"] == q
                and v["code"] == (FIELD if group == "field" else spell.PARENT)
                and v["driver"]
                == digest((spell if group == "field" else series).driver()),
                "joint source",
            )
            if shortages(v):
                yield refill(q)

    series.handoff_door.execute(root, n, code, driver(), "stocks", candidates())


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
