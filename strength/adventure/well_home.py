"""During the return, only the people who reached H3 may help at H3."""

import base64
import gzip
import json
import sys
import tempfile
from collections import Counter
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import grid_policy, well_grid
from . import well_geometry as geo
from .chain_catalog import require
from .chapter_trials import save
from .continuity_edition import install, opened, seal
from .live_pilot import sha
from .margin_review import LABELS
from .ritual_trials import load, record
from .validation import digest, verify_bundle

main = geo.main
HERE = Path(__file__).parent


def build(work, parent):
    work.mkdir(exist_ok=True)
    files = opened(parent)
    scene = well_grid.source.CHAPTER
    raw = files[scene].decode()
    left = raw.index("            if(belowParty.size&&direction==='down'&&!able(actor(id))){")
    right = raw.index("            if(!rescue(direction==='down')", left)
    care = raw[
        raw.index("              treating={id,crew};", left) : raw.index(
            "              if(actor(id).dead)return false;", left
        )
    ]
    install(
        files,
        scene,
        [
            (
                raw[left:right],
                """            // The H3 exception brings even an unconscious traveler to
            // the base. The rest of the party is still above until paid.
            if(direction==='down')break;
""",
            ),
            (
                "      const downHere=new Set(belowParty);",
                """      const downHere=new Set(belowParty);
      function fieldAid(id){
        const crew=[...downHere];
        if(!crew.some(v=>able(actor(v))))return;
"""
                + care
                + """      }
""",
            ),
            (
                "        if(direction==='down')downHere.add(id);",
                """        if(direction==='down'){
          downHere.add(id);
          record('foot-arrival',{id,there:[...downHere],group:body()});
          for(const patient of downHere){
            const b=actor(patient);
            if(!b.dead&&!b.hp&&!b.stable)fieldAid(patient);
          }
          if(able(actor(id))&&npc.prone.has(id)){
            pause(3);npc.prone.delete(id);record('stand-up',{id,cost:3});
          }
        }""",
            ),
            (
                "      if(belowParty.size){\n        record('joined-base'",
                """      if(!conscious().length)return end('no-returner');
      if(belowParty.size||!foot()){
        record('joined-base'""",
            ),
            (
                "  localTask('show-proof','h6'",
                """  let recoverable=null;
  localTask('recover-bag','h8',i=>recoverable!==null&&npc.cleared('h8')&&
       at(i)==='h8'&&at(recoverable)==='h8'&&actor(recoverable).dead&&
       itemNames.slice(0,5).every(n=>held(n)===recoverable)&&roomFor(i)>=52,
    ctx=>apply(itemNames.slice(0,5).map(n=>custody(n,recoverable,ctx.actorId,'h8'))),
    ctx=>{record('recovered-bag',{holder:ctx.actorId,from:recoverable,room:roomFor(ctx.actorId),light});
       recoverable=null;},60,'exclusive');
  localTask('show-proof','h6'""",
            ),
            (
                "      if(!march('h8','h6'))return end('descent-open');",
                """      const carrier=held('evidence');
      if(!carrier)return end('evidence-open');
      if(!mobile().includes(carrier)){
        if(!log.some(v=>v.type==='foot-arrival'&&v.id===carrier)||!foot())return end('evidence-open');
        if(!spellLight())return end('light-open');
        recoverable=carrier;
        record('retrieve-bag',{from:carrier});
        if(!someone('recover-bag'))return end('evidence-open');
      }
      const cargo=['evidence','coin1','coin2','coin3','jade'];
      if(!cargo.every(v=>mobile().includes(held(v))))return end('evidence-open');
      if(!march('h8','h6'))return end('descent-open');""",
            ),
        ],
    )
    return seal(work, files)


def fallen(x):
    return any(e["type"] == "shaft" and e["direction"] == "down" and e["damage"] for e in x["log"])


def wanted(home):
    # Full matched programs have a distinct copy only for eligible arm/side pairs.
    # Unchanged continuations are keyed by the exact question they actually used.
    per = {side: {} for side in main.SIDES}
    for tag, side in product(geo.ARMS, main.SIDES):
        for t in load(home, side + "-" + tag):
            if fallen(t):
                per[side][digest(t["q"])] = t["q"]
    return per


def run(home, out, n):
    require(1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external")
    out.mkdir()
    parents = load(home, "links")
    codes = {k: build(out / "programs", home / "programs" / p).name for k, p in parents.items()}
    record(out, "links", codes)
    for side, group in wanted(home).items():
        result = {}
        for level in (0,) if side == "full" else (1, 2):
            qs = [v for v in group.values() if not level or v["level"] == level]
            if not qs:
                continue
            p = out / "programs" / codes[str(level or "main")]
            verify_bundle(p, p.name)
            engine = well_grid.source
            packets = engine.stone_days.jobs(
                [*engine.stone_days.NODE, str(p / engine.HARNESS), str(p), "event"], qs, n, 2
            )
            for v in packets:
                x = json.loads(gzip.decompress(base64.b64decode(v, validate=True)))
                key = digest(x["q"])
                require(key not in result, "repeated query")
                result[key] = x
            verify_bundle(p, p.name)
        require(group.keys() == result.keys(), "missing approach")
        rows = [result[k] for k in group]
        record(out, side, rows)
        print(side, len(rows), digest(rows), flush=True)


def audit(x, y):
    first = next(j for j, r in enumerate(x["log"]) if r["type"] == "shaft" and r["direction"] == "down")
    trim = lambda t: [v for v in t["log"] if v["type"] != "foot-arrival"]
    require(
        x["q"] == y["q"] and x["log"][: first + 1] == trim(y)[: first + 1] and x["front"] == y["front"],
        "premature divergence",
    )
    clocked = set()
    medicines = potions = 0
    used = set()
    alive = []
    for t in y["log"]:
        if t["type"] == "separate-base":
            clocked.update(t["below"])
        if t["type"] == "foot-arrival":
            require(t["id"] not in clocked, "duplicate descent")
            clocked.add(t["id"])
            require(set(t["there"]) == clocked, "teleport")
        if t["type"] == "floor-patient":
            require(set(t["crew"]) == clocked and t["id"] in clocked, "early treatment")
        if t["type"] == "drink" and "giver" in t:
            require(
                t["giver"] in clocked
                and t["target"] in clocked
                and t["carrier"] in (t["target"], t["giver"])
                and t["bottle"] not in used,
                "unowned or inaccessible bottle",
            )
            require(
                sum(z[3:] == [t["bottle"], t["carrier"], None] for z in y["moves"]) == 1, "missing receipt"
            )
            used.add(t["bottle"])
            potions += 1
        if t["type"] == "aid" and t["target"] in clocked:
            require(t["id"] in clocked, "unreachable first aid")
            medicines += 1
        if t["type"] == "recovered-bag":
            request = next(r for r in y["log"] if r["type"] == "retrieve-bag")
            require(
                request["time"] + 60 <= t["time"] < t["light"]
                and t["room"] >= 52
                and {t["from"], t["holder"]} <= clocked,
                "impossible transfer",
            )
            for item in ("evidence", "coin1", "coin2", "coin3", "jade"):
                require(
                    sum(m[0] == t["time"] and m[3:] == [item, t["from"], t["holder"]] for m in y["moves"])
                    == 1,
                    "missing carried evidence",
                )
        if t["type"] == "presented":
            alive = [i for i, hp, dead, *_ in y["remaining"] if not dead]
            require(t["who"] in clocked, "evidence carrier did not descend")
    if y["delivered"]:
        require(alive and set(alive) <= clocked, "solo delivery without a survivor")
    return medicines, potions


def basis(out):
    return {
        "well_home.py": sha(Path(__file__).read_bytes()),
        "clearance.json": sha((out / "clearance.json").read_bytes()),
    }


def report(home, work, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external evidence")
    old = geo.public(out)
    codes = load(work, "links")
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        for k, p in old["programs"].items():
            verify_bundle(work / "programs" / codes[k], codes[k])
            require(build(Path(tmp), home / "programs" / p).name == codes[k], "different return program")
    rawhash = {}
    changes = []
    final = []
    audits = {}
    planned = wanted(home)
    by = {}
    for side in main.SIDES:
        rows = load(work, side)
        require([r["q"] for r in rows] == list(planned[side].values()), "lost fall")
        rawhash[side] = digest(rows)
        by[side] = {digest(v["q"]): v for v in rows}
    for tag in geo.ARMS:
        checks = {m: {} for m in grid_policy.MODES}
        for side in main.SIDES:
            idx = side + "-" + tag
            source = load(home, idx)
            require(old["raw"][idx] == [len(source), digest(source)], "different start")
            turns = {geo.address(x["q"]): x for x in source}
            for t in load(home, side + "-exit"):
                l, s, m = geo.address(t["q"])
                x = turns.get((l, s, m), t)
                y = by[side].get(digest(x["q"]), x)
                group = "initial" if main.panel(s) in ("a", "b") else "repeat"
                if y is not x:
                    med, potions = audit(x, y)
                    geo.paired.study.check_draws(y, "event")
                    changes.append(
                        {
                            "panel": group,
                            "side": side,
                            "arm": tag,
                            "level": l,
                            "grid": m,
                            "seed": s,
                            "before": x["reason"],
                            "after": y["reason"],
                            "medicines": med,
                            "potions": potions,
                            "bag": int(any(v["type"] == "recovered-bag" for v in y["log"])),
                            "priorDead": sum(z[2] for z in x["remaining"]),
                            "dead": sum(z[2] for z in y["remaining"]),
                            "proof": digest(y),
                        }
                    )
                else:
                    require(not fallen(x), "skipped fall")
                checks[m][side, l, s] = y
                row, _ = geo.audit.inspect(y, side, tag)
                final.append({"panel": group, **row})
        audits[tag] = grid_policy.choose(checks, geo.geometry)
        print(tag, flush=True)
    teams, margin, effects = geo.paired.plans(final)
    mode = (
        "alternating"
        if old["primary"] == "alternating" or any(t["primary"] == "alternating" for t in audits.values())
        else "square"
    )
    hist = main.lane_results.initial.old.read(out / "directions-current.csv")
    for reg, column in product(main.SETS, ("direction", "withOpen")):
        group = Counter(r[column] for r in effects if r["panel"] == reg and r["part"] == "all")
        hist.append(
            dict(scope="home-" + reg + "-" + column, n=sum(group.values()), **{k: group[k] for k in LABELS})
        )
    info = {
        "basis": basis(out),
        "geometry": audits,
        "primary": mode,
        "rankEligible": False,
        "programs": codes,
        "hashes": rawhash,
        "trials": sum(len(v) for v in planned.values()),
        "files": [
            save(out, "home", changes, compress=True),
            save(out, "routes", final, compress=True),
            save(out, "current", teams),
            save(out, "paired-current", margin),
            save(out, "effects-current", effects),
            save(out, "history-current", hist),
        ],
    }
    (out / "home.json").write_text(json.dumps(info, indent=2, sort_keys=True) + "\n")
    public(out)


def public(folder=main.PUBLIC):
    parent = geo.public(folder)
    meta = json.loads((folder / "home.json").read_bytes())
    mode = (
        "alternating"
        if parent["primary"] == "alternating"
        or any(t["primary"] == "alternating" for t in meta["geometry"].values())
        else "square"
    )
    require(
        not meta["rankEligible"]
        and meta["primary"] == mode
        and meta["basis"] == basis(folder)
        and set(meta["geometry"]) == set(geo.ARMS)
        and {k for k, n, h in meta["files"]}
        == {
            "home.csv.gz",
            "routes.csv.gz",
            "current.csv",
            "paired-current.csv",
            "effects-current.csv",
            "history-current.csv",
        },
        "check home",
    )
    for f, n, h in meta["files"]:
        p = folder / f
        require(sha(p.read_bytes()) == h and len(main.lane_results.initial.old.read(p)) == n, "damaged " + f)
    return meta


if __name__ == "__main__":
    if sys.argv[1] == "report":
        report(*(Path(t) for t in sys.argv[2:]))
    else:
        run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
