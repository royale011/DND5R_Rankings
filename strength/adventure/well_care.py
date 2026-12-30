"""Reunited adventurers can actually reach a fallen returning companion.

This is a conditional continuation of the two final rooms, not authorization
to borrow equipment elsewhere.
"""

import base64
import gzip
import json
import sys
import tempfile
from collections import Counter
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import grid_policy
from . import well_wait as slow
from .chain_catalog import require
from .chapter_trials import save
from .continuity_edition import install, opened, seal
from .live_pilot import sha
from .margin_review import LABELS
from .ritual_trials import load, record
from .validation import digest, verify_bundle

main = slow.main
panel = slow.sample
actors = slow.paired
runtime = slow.runtime
KINDS = ("personal", "shared")


def build(work, parent, kind):
    require(kind in KINDS, "unregistered care")
    work.mkdir(exist_ok=True)
    files = opened(parent)
    install(
        files,
        runtime.CHAPTER,
        [
            (
                "  const foot=()=>mobile().every",
                """  let treating=null;
  const allowShare="""
                + str(kind == "shared").lower()
                + """;
  const withinReach=(a,b)=>treating? treating.crew.includes(a)&&treating.crew.includes(b):npc.canAid(a,b);
  const foot=()=>mobile().every""",
            ),
            ("&&npc.canAid(o.actorId,k)", "&&withinReach(o.actorId,k)"),
            ("||!npc.canAid(i,target)", "||!withinReach(i,target)"),
            (
                "      if(belowParty.has(id))return false;",
                "      if(treating?!treating.crew.includes(id):belowParty.has(id))return false;",
            ),
            (
                "    const bottle=['red-a','red-b'].find(n=>held(n)===i);",
                """    if(treating){
      const target=treating.id;
      if(!withinReach(i,target)||actor(target).hp||actor(target).dead)return [];
      const bottle=['red-a','red-b'].find(n=>held(n)===i)??(allowShare&&['red-a','red-b'].find(n=>held(n)===target));
      return bottle?[{bottle,target,carrier:held(bottle)}]:[];
    }
    const bottle=['red-a','red-b'].find(n=>held(n)===i);""",
            ),
            (
                "    if(held(bottle)!==ctx.actorId||actor(target).dead",
                """    const carrier=ctx.attempt.carrier??ctx.actorId;
    if(carrier!==ctx.actorId&&(!treating||!allowShare||carrier!==target||!withinReach(ctx.actorId,target)))return no('no access');
    if(held(bottle)!==carrier||actor(target).dead""",
            ),
            (
                "custody(bottle,ctx.actorId,null,at(ctx.actorId))],{bottle,target,amount}",
                "custody(bottle,carrier,null,at(ctx.actorId))],{bottle,target,amount,...(treating&&{carrier,giver:ctx.actorId})}",
            ),
            (
                "      for(const id of order){\n        for(let n=0;;n++){",
                """      const downHere=new Set(belowParty);
      for(const id of order){
        for(let n=0;;n++){""",
            ),
            (
                "            if(belowParty.size&&direction==='down'&&!able(actor(id)))return false;",
                """            if(belowParty.size&&direction==='down'&&!able(actor(id))){
              const crew=[...downHere,id];
              if(!npc.cleared('h8')||actor(id).dead||!crew.some(v=>able(actor(v))))return false;
              // The failed descent explicitly ends on the rubbish at H3.
              // The first helper is within one square of the landing.
              treating={id,crew};
              const before=body(),atStart=s.now;
              record('floor-patient',{...treating,before,stock:stockpile.potions});
              const tryAid=(key)=>crew.some(who=>able(actor(who))&&step(who,key,d=>d.target===id));
              for(let attempts=0;attempts<6&&!able(actor(id))&&!actor(id).dead;attempts++){
                if(tryAid('drink-draught')||tryAid('heal'))continue;
                if(actor(id).stable)break;
                if(!tryAid('stabilize-pc'))break;
              }
              treating=null;
              record('floor-result',{id,after:body(),elapsed:s.now-atStart,stock:stockpile.potions});
              if(actor(id).dead)return false;
              if(!able(actor(id))&&!actor(id).stable)return false;
              break;
            }""",
            ),
            (
                "          break;\n        }\n      }\n      written.add(direction",
                """          break;
        }
        if(direction==='down')downHere.add(id);
      }
      written.add(direction""",
            ),
        ],
    )
    return seal(work, files)


def branch_rows(first, second, matched, delays, folder):
    earlier = {
        r["witness"]
        for r in main.lane_results.initial.old.read(folder / "event-cases.csv.gz")
        if r["reason"] == "descent-open"
    }
    changed = {(k, digest(t["q"])): t for k in load(delays, "links") for t in load(delays, k)}
    for key, source in (("initial", first), ("repeat", second)):
        for arm in actors.ARMS:
            src, _ = slow.inputs(key, source, matched, arm)
            whole = {}
            for side, rows in src.items():
                for a in rows:
                    q = a["q"]
                    uid = "main" if side == "full" else str(q["level"])
                    x = changed.get((uid, digest(q)), a)
                    whole[side, *panel.address(q)] = (uid, x)
            eligible = {
                (l, s)
                for (_, l, s, _), (uid, x) in whole.items()
                if any(e["type"] == "separate-base" for e in x["log"])
                and any(e["type"] == "shaft" and e["direction"] == "down" and e["damage"] for e in x["log"])
            }
            for (side, l, s, m), (uid, x) in whole.items():
                if (l, s) in eligible:
                    earlier.discard(digest(x))
                    yield key, arm, side, uid, x
    require(not earlier, "missed failed descent")


def run(first, second, matched, delays, folder, work, n):
    require(not work.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16, "external")
    slow.public(folder)
    work.mkdir()
    grouped = {}
    for _, _, _, uid, x in branch_rows(first, second, matched, delays, folder):
        grouped.setdefault(uid, {})[digest(x["q"])] = x["q"]
    versions = {}
    parents = load(first, "links")
    for kind, uid in product(KINDS, grouped):
        parent = slow.build(work / "parents", first / "programs" / parents[uid])
        branch = build(work / "programs", parent, kind)
        qs = list(grouped[uid].values())
        data = runtime.stone_days.jobs(
            [*runtime.stone_days.NODE, str(branch / runtime.HARNESS), str(branch), "event"], qs, n, 2
        )
        rows = [json.loads(gzip.decompress(base64.b64decode(v, validate=True))) for v in data]
        require([v["q"] for v in rows] == qs, "changed descent")
        key = kind + "-" + uid
        versions[key] = branch.name
        record(work, key, rows)
        print(key, len(rows), digest(rows), flush=True)
    record(work, "links", versions)


def check(a, b, kind):
    patients = [(i, t) for i, t in enumerate(b["log"]) if t["type"] == "floor-patient"]
    if not patients:
        require(a == b, "effect before floor care")
        return None
    actors.study.check_draws(b, "event")
    first = patients[0][0]
    require(
        a["reason"] == "descent-open" and a["log"][:first] == b["log"][:first], "different action before care"
    )
    elapsed = 0
    used = set()
    borrowed = 0
    medicines = 0
    helped = []
    rosters = []
    for i, patient in patients:
        actor = patient["id"]
        event = b["log"][i - 1]
        require(
            event["type"] == "shaft"
            and event["who"] == actor
            and event["damage"] > 0
            and event["direction"] == "down",
            "not a failed descent",
        )
        loc = set()
        for line in b["log"][:i]:
            if line["type"] == "separate-base":
                loc.update(line["below"])
            if line["type"] == "shaft" and line["direction"] == "down":
                loc.add(line["who"])
        require(set(patient["crew"]) == loc, "unreachable companion")
        after = next(t for t in b["log"][i:] if t["type"] == "floor-result")
        care = b["log"][i + 1 : b["log"].index(after)]
        doses = 0
        for e in care:
            if e["type"] == "drink":
                doses += 1
                require(
                    e["giver"] in loc
                    and e["carrier"] in loc
                    and e["target"] == actor
                    and e["giver"] != actor
                    and (e["carrier"] == e["giver"] or (kind == "shared" and e["carrier"] == actor)),
                    "foreign potion",
                )
                require(
                    e["bottle"] not in used
                    and sum(m[3:] == [e["bottle"], e["carrier"], None] for m in b["moves"]) == 1,
                    "missing or repeated dose",
                )
                require(
                    any(m[3:] == [e["bottle"], None, e["carrier"]] and m[0] <= e["time"] for m in b["moves"]),
                    "missing chest",
                )
                borrowed += int(e["giver"] != e["carrier"])
                used.add(e["bottle"])
                helped.append(e["giver"])
            if e["type"] == "aid":
                require(e["id"] in loc and e["id"] != actor and e["target"] == actor, "remote help")
                medicines += 1
                helped.append(e["id"])
        require(
            after["id"] == actor
            and patient["stock"] - after["stock"] == doses
            and after["time"] - patient["time"] == after["elapsed"] >= 12 * doses,
            "charge error",
        )
        rosters.append("/".join(sorted(loc)))
        elapsed += after["elapsed"]
    return {
        "patient": "/".join(p["id"] for _, p in patients),
        "who": "|".join(rosters),
        "helper": "/".join(helped),
        "elapsed": elapsed,
        "potions": len(used),
        "medicine": medicines,
        "borrowed": borrowed,
        "result": b["reason"],
        "dead": sum(t[2] for t in b["remaining"]),
        "delivered": int(b["delivered"]),
        "witness": digest(b),
    }


def basis(folder):
    return {
        "well_care.py": sha(Path(__file__).read_bytes()),
        "final.json": sha((folder / "final.json").read_bytes()),
    }


def report(first, second, matched, delays, folder, work):
    require(not folder.resolve().is_relative_to(ROOT.resolve()), "external only")
    prior = slow.public(folder)
    sources = load(first, "links")
    versions = load(work, "links")
    by = {}
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        for key, v in versions.items():
            kind, uid = key.split("-")
            p = slow.build(Path(tmp), first / "programs" / sources[uid])
            require(build(Path(tmp), p, kind).name == v, "changed care")
            verify_bundle(work / "programs" / v, v)
            for x in load(work, key):
                by[kind, uid, digest(x["q"])] = x
    details = main.lane_results.initial.old.read(folder / "event-cases.csv.gz")
    day = {(x["panel"], x["arm"], x["side"], int(x["level"]), int(x["seed"]), x["grid"]): x for x in details}
    for k in load(delays, "links"):
        for x in load(delays, k):
            if not slow.marker(x):
                continue
            q = x["q"]
            arm = next(
                v["arm"]
                for v in main.lane_results.initial.old.read(folder / "wait.csv")
                if v["proof"] == digest(x)
            )
            side = "full" if k == "main" else "ref"
            pid = "initial" if main.panel(q["seed"]) in ("a", "b") else "repeat"
            day[pid, arm, side, *panel.address(q)].update(actors.audit.inspect(x, side, arm)[0])
    audit = []
    grids = {k: {} for k in grid_policy.MODES}
    used = set()
    for key, arm, side, uid, a in branch_rows(first, second, matched, delays, folder):
        q = a["q"]
        lvl, seed, grid = panel.address(q)
        for kind in KINDS:
            tok = kind, uid, digest(q)
            used.add(tok)
            b = by[tok]
            info = check(a, b, kind)
            grids[grid][kind, key, arm, side, lvl, seed] = b
            if info:
                actors.study.check_draws(b, "event")
                row = actors.audit.inspect(b, side, arm)[0]
                audit.append(
                    dict(kind=kind, panel=key, arm=arm, side=side, level=lvl, seed=seed, grid=grid, **info)
                )
                if kind == "shared":
                    old = day[key, arm, side, lvl, seed, grid]
                    require(old["witness"] == digest(a), "missing wait control")
                    old.update(row)
    require(used == by.keys(), "missing controls")
    for r in details:
        for f in ("seed", "level", *actors.audit.FIELDS):
            r[f] = int(r[f])
    teams, net, effects = actors.plans(details)
    geom = grid_policy.choose(grids, actors.audit.surface)
    mode = "alternating" if "alternating" in (prior["primary"], geom["primary"]) else "square"
    history = main.lane_results.initial.old.read(folder / "directions.csv")
    for panel_name, stat in product(main.SETS, ("direction", "withOpen")):
        c = Counter(r[stat] for r in effects if r["panel"] == panel_name and r["part"] == "all")
        history.append(
            dict(scope="well-foot-" + panel_name + "-" + stat, n=sum(c.values()), **{k: c[k] for k in LABELS})
        )
    info = {
        "primary": mode,
        "rankEligible": False,
        "sources": basis(folder),
        "links": versions,
        "geometry": geom,
        "checked": len(used),
        "files": [
            save(folder, "care", audit),
            save(folder, "outcomes", teams),
            save(folder, "paired", net),
            save(folder, "policy", effects),
            save(folder, "ledger", history),
        ],
    }
    (folder / "care.json").write_text(json.dumps(info, sort_keys=True, indent=2) + "\n")
    public(folder)


def public(folder=main.PUBLIC):
    prior = slow.public(folder)
    m = json.loads((folder / "care.json").read_bytes())
    require(
        not m["rankEligible"]
        and m["sources"] == basis(folder)
        and m["primary"]
        == ("alternating" if "alternating" in (prior["primary"], m["geometry"]["primary"]) else "square")
        and {k for k, n, h in m["files"]}
        == {"care.csv", "outcomes.csv", "paired.csv", "policy.csv", "ledger.csv"},
        "invalid report",
    )
    for f, n, h in m["files"]:
        p = folder / f
        require(sha(p.read_bytes()) == h and len(main.lane_results.initial.old.read(p)) == n, "altered " + f)
    return m


if __name__ == "__main__":
    if sys.argv[1] == "report":
        report(*(Path(t) for t in sys.argv[2:]))
    else:
        run(*(Path(t) for t in sys.argv[1:7]), int(sys.argv[7]))
