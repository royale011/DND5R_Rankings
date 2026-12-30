"""Actual hold above a still-intact ledge while the lower party helps a swept ally."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import return_records as rec
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import digest, verify_bundle


def patch(files):
    f = rec.follow.f
    f.change(
        files,
        "adventure/ambush.mjs",
        [
            (
                "    if(!w.debris&&w.passed.length)return 'pending';\n    const members=mobile().map(id=>{",
                """    const staying=!w.debris&&w.passed.length?w.passed.slice():[];
    if(staying.length&&(!w.surge||!staying.every(i=>able(actor(i)))||mobile().length!==4))return 'pending';
    const nearBank=mobile().filter(i=>!staying.includes(i));
    if(staying.length&&!nearBank.some(i=>able(actor(i))))return 'pending';
    const members=nearBank.map(id=>{""",
            ),
            (
                "    const crew=mobile().concat(porters()",
                "    const crew=nearBank.concat(porters()",
            ),
            (
                "    const m=linkPlan={...plan,members,by,crew,",
                "    const m=linkPlan={...plan,staying,members,by,crew,",
            ),
            ("leave:members.length<4,backCost", "leave:mobile().length<4,backCost"),
            (
                "aliveIn('trail-camp')&&foot()",
                "linkPlan.crew.every(k=>at(k)==='trail-camp')&&linkPlan.staying.every(k=>at(k)==='threshold')&&foot()",
            ),
            (
                "    linkLog.push(m);",
                """    linkLog.push(m);
    if(staying.length){
      // No projection of the priest's light across the rock. A visible
      // retreat beside the stream needs an actual light at this end.
      m.fromLower=by;
      perform(by,'ignite');
      m.torch=s.now;
      need(held(by+'-torch')===by&&light===s.now+H,'missing light');
    }""",
            ),
            (
                "(permissions.accepted||driver==='cleric'&&at(i)==='threshold'&&i==='warlock')",
                "(permissions.accepted||linkPlan?.fromLower===i&&at(i)==='threshold'||driver==='cleric'&&at(i)==='threshold'&&i==='warlock')",
            ),
            (
                "    perform(by,'escort-back');",
                """    perform(by,'escort-back');
    if(staying.length){
      // The ramp restarts after waiting. The lower pair can carry another
      // light from the rescued member if the first torch has expired.
      if(light<s.now+300){
        const other=nearBank.find(k=>k!==by&&able(actor(k))&&held(k+'-torch')===k);
        if(!other)return 'pending';
        m.fromLower=other;perform(other,'ignite');m.litAgain=s.now;
      }
      m.lowerLight=light;
    }""",
            ),
            (
                "    for(const key of ['light','ignite']){",
                """    if(linkPlan?.staying?.length&&linkPlan.lowerLight<s.now+300)return false;
    for(const key of ['light','ignite']){""",
            ),
        ],
    )
    f.change(
        files,
        "adventure/ambush_turns.mjs",
        [
            (
                "    const head=pcOrder[0];",
                """    const staying=earlier?.surge&&!earlier.debris?earlier.passed.slice():[];
    if(staying.length){
      need(quietRoad&&staying.every(id=>able(day.party[ids.indexOf(id)])),'lost upper queue');
      for(const id of staying)pcOrder.push(...pcOrder.splice(pcOrder.indexOf(ids.indexOf(id)),1));
    }
    const head=pcOrder[0];""",
            ),
            (
                "for(const [j,i] of pcOrder.entries())pc[i]=spots[j].slice();",
                "for(const [j,i] of pcOrder.entries())pc[i]=(staying.includes(ids[i])?far:spots[j]).slice();",
            ),
            (
                "    if(quietRoad)incoming.returnOrder=",
                """    incoming.waiting=staying;
    // Carry forward old crossing receipts explicitly. These are not new moves.
    for(const id of staying){
      const old=earlier.log.find(e=>e.kind==='cross'&&e.id===id);
      need(old&&old.at<now,'unpaid ledge');
      incoming.passed.push(id);
      incoming.log.push({...old,test:null,position:incoming.passed.length,carriedForward:true});
    }
    if(quietRoad)incoming.returnOrder=""",
            ),
        ],
    )


def eligible(x):
    w = x.get("west")
    return bool(
        w
        and rec.day.outcome(x) == "west-open"
        and w.get("surge")
        and not w["debris"]
        and w["passed"]
    )


def rerun(work, west, guard, n, meta=None, outputs=None):
    from . import return_edges as edge

    out = work / "bank-wait"
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external")
    dest = out / "programs"
    dest.mkdir(exist_ok=True, parents=True)
    codes = {}
    result = []
    targets = {}
    if outputs:
        data, spell_rows, _ = outputs
        targets = {t["receipt"]: t for t in data + spell_rows}

    def apply(folder, name, tag, code, variants, probes=None):
        if not variants:
            return
        base = folder / "programs" / code
        verify_bundle(base, code)
        files = opened(base)
        patch(files)
        codes[name] = seal(dest, files).name

        def execute(key, qs):
            if meta is None:
                return rec.ridge.control.launch(out, out, key, codes[name], qs, n)
            games = rec.inspect(out, out, "flood/" + key, codes[name], qs, meta)
            rec.geometry(meta, "flood/" + key, out, codes[name], games)
            return games

        games = execute(name, [x["q"] for x in variants])
        for x, y in zip(variants, games, strict=True):
            verify(x, y)
            result.append(summary(x, y, tag, code, codes[name]) | {"batch": name})
            if outputs:
                target = targets[digest(x)]
                row = rec.facts(y, tag, target["source"], target["method"], None, None)
                if probes is None:
                    require(target["method"] == "west", "unbound flood outside west")
                    row.update({k: target[k] for k in ("parent", "origin", "oldFace")})
                else:
                    from . import return_spells as spell

                    row.update(spell.first(y, probes[spell.address(y["q"])]))
                target.update(row)
        if probes is not None:
            return
        pairs = [(y, rule, q) for y in games for rule, q in edge.calls(y)]
        if not pairs:
            return
        alt = execute("edge-" + name, [q for _, _, q in pairs])
        for (before, rule, _), y in zip(pairs, alt, strict=True):
            edge.verify(before, y)
            rec.check.audit(y, y)
            if outputs:
                outputs[2].append(
                    rec.facts(y, tag, "fresh", rule, None, digest(before))
                )

    roots = rec.follow.branches(work, west, guard)
    for source, folder in roots.items():
        for label, tag, rows in rec.follow.parts(folder):
            variants = [x for x in rows if eligible(x)]
            if variants:
                require(
                    label.startswith("fresh-") and source == "west", "unexpected flood"
                )
                apply(
                    folder,
                    source + "-" + label,
                    tag,
                    load(folder, "links")[tag],
                    variants,
                )
    from . import return_spells as spell

    for key in ("reserve", "adaptive"):
        folder = work / key
        programs = load(folder, "links")
        probes = {spell.address(x["q"]): x for x in load(folder, "road")}
        for step in ("day", "first", "next"):
            if not (folder / (step + ".gz")).exists():
                continue
            variants = [x for x in load(folder, step) if eligible(x)]
            apply(
                folder, key + "-" + step, "aid-main", programs[step], variants, probes
            )
    if not (out / "links.gz").exists():
        record(out, "links", codes)
    require(codes == load(out, "links"), "wrong flooded branch")
    return result


def verify(x, y):
    rec.check.audit(y, x)
    require(
        y["firstWest"] and all(y["firstWest"][k] == v for k, v in x["west"].items()),
        "changed flood",
    )
    visits = y["westHistory"] + [y["west"]]
    first, second = visits[:2]
    m = y["crossingCare"][0]
    require(
        first["passed"] == second["waiting"] == m["staying"]
        and not set(m["crew"]) & set(m["staying"])
        and m["fromLower"] in m["crew"]
        and m["at"]
        < m["torch"]
        < m["clearAt"]
        <= m["awake"]
        < m["rejoined"]
        < second["at"]
        and m["lowerLight"] >= second["at"] + 180
        and second["earlier"]
        and not second.get("surge"),
        "misplaced torch",
    )
    for k in first["passed"]:
        e = next(q for q in first["log"] if q["kind"] == "cross" and q["id"] == k)
        f = next(q for q in second["log"] if q["kind"] == "cross" and q["id"] == k)
        require(
            f == dict(e, carriedForward=True, test=None)
            and second["starting"][rec.day.PEOPLE.index(k)] == [6, 5],
            "free crossing",
        )
    rec.check.west(y["q"]["grid"], y)


def summary(x, y, tag, code, child):
    m = y["crossingCare"][0]
    return {
        "level": x["q"]["level"],
        "grid": x["q"]["grid"],
        "seed": x["q"]["seed"],
        "side": "full" if tag.endswith("main") else "ref",
        "upper": "+".join(m["staying"]),
        "carrier": m["pairs"][0]["by"],
        "patient": m["pairs"][0]["patient"],
        "seconds": m["rejoined"] - m["at"],
        "prior": rec.day.status(x),
        "life": rec.day.status(y),
        "beforeCargo": int(bool(x["cargo"])),
        "cargo": int(bool(y["cargo"])),
        "guide": int(y["delivered"]),
        "westClear": int(bool(y["west"]["done"])),
        "stop": rec.day.outcome(y),
        "base": code,
        "program": child,
        "parent": digest(x),
        "receipt": digest(y),
    }


if __name__ == "__main__":
    print(len(rerun(Path(sys.argv[1]), sys.argv[2], sys.argv[3], int(sys.argv[4]))))
