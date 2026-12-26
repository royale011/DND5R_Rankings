"""Keep the 4A and 4D objective, cast, rank, and initiative priority. Resolve only remaining ties."""

import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import aftermath_edition as origin
from . import aftermath_trials as ice
from . import daystart_trials as shop
from . import stone_days as jobs
from .chain_catalog import require
from .continuity_edition import install, opened, seal
from .ritual_trials import record
from .validation import digest, verify_bundle

HERE = Path(__file__).parent


def shared(files, prefix):
    for module in ("lane_rules.mjs", "lane_target.mjs", "outpost_gate.mjs"):
        key = prefix + module
        raw = (HERE / module).read_bytes()
        require(key not in files or files[key] == raw, "primitive mismatch")
        files[key] = raw


def shop_parent(day):
    pins = json.loads((HERE / "daystart_sources.json").read_bytes())
    base = day / "fresh/bases/workshop_exit"
    return day / "main" / pins["driver"], {k: base / v for k, v in pins["versions"].items()}


def workshop(out, base):
    files = opened(base)
    shared(files, "")
    install(
        files,
        "driver.mjs",
        [
            (
                "for(const q of JSON.parse(jobs)) {",
                """import {begin as beginTies,receipts as tieReceipts,matched} from './lane_target.mjs';
for(const q of JSON.parse(jobs)) {
  beginTies(q.seed);""",
            ),
            ("h.gm.advance(other??normal);", "h.gm.advance(other??matched(t,normal));"),
            ("{q,rankEligible:false,...b}", "{q,rankEligible:false,claims:tieReceipts(),...b}"),
            ("{q,air:b.air,watch:b.watch", "{q,claims:tieReceipts(),air:b.air,watch:b.watch"),
        ],
    )
    return seal(out, files)


def f2(out, base):
    files = opened(base)
    shared(files, "adventure/")
    name = "adventure/icecrown_finish_policy.mjs"
    files[name] = b"import {best} from './lane_target.mjs';\n" + files[name]
    install(
        files,
        name,
        [
            (
                "const rows=initial.map(id=>[id,...[D,...ids].filter(f=>f!==id&&!unit(f).dead&&dist(id,f)<=30).slice(0,3)]);",
                """const rows=[];
    for(const first of initial){
      const choices=[D,...ids].filter(x=>x!==first&&!unit(x).dead&&visible(e.id,x,180)&&dist(first,x)<=30);
      for(let mask=0;mask<2**choices.length;mask++){
        const others=choices.filter((v,i)=>mask&(1<<i));
        if(others.length===Math.min(3,choices.length))rows.push([first,...others]);
      }
    }""",
            ),
            (
                "const [targets]=rows;e.chain--;",
                """const targets=best(e.id,'chain',rows,a=>a.slice().sort().join('/'),
         a=>[Number(!a.includes(D)),-a.length]);e.chain--;""",
            ),
            (
                "const row=rows[0],vote=",
                """const row=best(id,'surge',rows,a=>a.targets.slice().sort().join('/'),
         a=>[Number(!a.targets.includes(D)),-a.targets.length]),vote=""",
            ),
            (
                "const p=pcTargets(e.id,120).sort((a,b)=>dist(e.id,a)-dist(e.id,b))[0];",
                "const p=best(e.id,'burst',pcTargets(e.id,120),x=>x,x=>[dist(e.id,x)]);",
            ),
            (
                "const target=pcTargets(id,120).sort((a,b)=>dist(id,a)-dist(id,b))[0];",
                "const target=best(id,'approach',pcTargets(id,120),x=>x,x=>[dist(id,x)]);",
            ),
            (
                "const p=pcTargets(id,120).sort((a,b)=>dist(id,a)-dist(id,b))[0];",
                "const p=best(id,'cleaver',pcTargets(id,120),x=>x,x=>[dist(id,x)]);",
            ),
            ("const p=pcTargets(id,120)[0]??", "const p=best(id,'sister',pcTargets(id,120))??"),
        ],
    )
    group = "adventure/aftermath_crown.mjs"
    files[group] = b"import {best} from './lane_target.mjs';\n" + files[group]
    install(
        files,
        group,
        [
            (
                "const target = seen[0],",
                "const target = best(id,'heal',seen,x=>x,x=>[space.distance(id,x)]),",
            ),
            (
                "const target = seen.find((t) => !prior.has(t));",
                "const target = best(id,'care',seen.filter(t=>!prior.has(t)),x=>x,x=>[space.distance(id,x)]);",
            ),
        ],
    )
    files["aftermath_crown_probe.mjs"] = (HERE / "aftermath_crown_probe.mjs").read_bytes()
    files["trial.mjs"] = (HERE / "aftermath_probe.mjs").read_bytes()
    install(
        files,
        "trial.mjs",
        [
            (
                "  const observation = await run(input);",
                """  const ties=await load('adventure/lane_target');
  ties.begin(input.seed);const observation=await run(input);observation.claims=ties.receipts();""",
            )
        ],
    )
    return seal(out, files)


def choices():
    return [q for q in ice.plans("4A", False) if q["opening"] == "mass" and q["plan"] == "care"]


def frozen(archive):
    plan = json.loads((archive / "4A/plan.json").read_bytes())
    require(
        plan["plan"] == digest(list(ice.plans("4A", False))) and plan["parent"] == origin.BASES["4A"][1],
        "different ice chamber",
    )
    return {
        (m, c): archive / "bases/icecrown_finish" / key for (m, p, c), key in plan["programs"] if p == "care"
    }


def run(work, day, archive, n, short=False):
    require(1 <= n <= 16 and not work.resolve().is_relative_to(ROOT.resolve()), "external")
    work.mkdir(exist_ok=True)
    root = work / "versions"
    root.mkdir(exist_ok=True)
    base, actors = shop_parent(day)
    driver = workshop(root, base)
    for who, p in actors.items():
        verify_bundle(p, p.name)
        qs = shop.prepare(who, "march")
        data = shop.old.trial.execute(driver / "driver.mjs", p, qs[:6] if short else qs, n)
        record(work, "shop-" + who, {"driver": driver.name, "actor": p.name, "rows": data})
        print("shop", who, len(data), sum(bool(t["claims"]) for t in data), flush=True)
    for (mode, control), parent in frozen(archive).items():
        name = f"ice-{mode}-{int(control)}"
        program = f2(root, parent)
        qs = [q for q in choices() if (q["mode"], q["control"]) == (mode, control)]
        if short:
            qs = qs[:4]
        jobs_list = [dict(q, where=str(work / (digest(q) + ".gz"))) for q in qs]
        output = jobs.jobs([*jobs.NODE, str(program / "trial.mjs"), str(program), "4A"], jobs_list, n, 1)
        data = [ice.load(work / (digest(q) + ".gz")) for q in qs]
        require(
            all(
                t["input"] == q and t["edition"] == program.name and not t["rankEligible"]
                for q, t in zip(qs, data, strict=True)
            )
            and len(data) == len(output),
            "foreign encounter",
        )
        record(work, name, {"version": program.name, "rows": data})
        print(name, len(data), sum(bool(t["observation"]["claims"]) for t in data), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), int(sys.argv[4]), bool(sys.argv[5:]))
