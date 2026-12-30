"""One continuous party from room 8 to the workshop. No prior scores enter play."""

import argparse
import base64
import gzip
import json
from pathlib import Path

from . import burden_sheets, escape_map, grid_policy
from . import coord_trials as sim
from . import escape_turn as exit_turn
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import ROOT, write
from .validation import digest, encode, verify_bundle

HERE = Path(__file__).parent
LAB = sim.LAB
SEATS = sim.trial.SEATS
STARTS = (45948001, 46771001)


def edition(parent):
    folder = exit_turn.child(parent)
    files = LAB.base.files(folder)
    cfg = json.loads(files["workshop.json"])
    for filename, root, n in [
        ("spells/spells-xphb.json", "spell", 86),
        ("spells/spells-xphb.json", "spell", 200),
        ("spells/spells-xphb.json", "spell", 380),
        ("items.json", "item", 1483),
        ("actions.json", "action", 23),
        ("actions.json", "action", 37),
        ("class/class-rogue.json", "classFeature", 29),
        ("items-base.json", "baseitem", 177),
        ("items.json", "item", 2397),
    ]:
        obj = burden_sheets.read(filename)[root][n]
        require(obj["source"] == "XPHB", "changed rules")
        cfg["rules"][obj["name"]] = {
            "ref": f"5etools-src/data/{filename}#/{root}/{n}",
            "row": obj,
            "sha256": digest(obj),
        }
    files["workshop.json"] = encode(cfg)
    install(
        files,
        "workshop.mjs",
        [
            (
                "export function openWorkshop(",
                "const freshKit=()=>({...binding,stock:structuredClone(binding.stock)});\nexport function openWorkshop(",
            ),
            ("  need(entry===", "  const binding=freshKit();\n  need(entry==="),
            ("openWorkshop({seed=1,", "openWorkshop({route11,seed=1,"),
            ("const exit=extend?.({stock:", "const exit=extend?.({route11,stock:"),
            (
                "  const armor=cast(",
                (HERE / "outpost_prior.js.inc").read_text() + "  const armor=cast(",
            ),
            ("adapters:[link,call,", "adapters:[...beforeDoors,link,call,"),
            (
                "return {contact:()=>structuredClone(links),",
                """return {waitOutside,kit:id=>structuredClone(binding.stock[id]),
      spendShots:n=>{
        need(phase==='prior'&&Number.isInteger(n)&&n>=0&&n<=20,'unknown quiver');
        const it=binding.stock.rogue.inventory.find(x=>x.name==='Arrows (20)');
        need(it.hundredths===100,'changed bundle');it.hundredths-=5*n;
      },contact:()=>structuredClone(links),""",
            ),
            (
                "const hears=(a,b)=>a!==b",
                "const hears=(a,b)=>a!==b&&(at(a)!=='retreat-safe'||((a==='rogue')===(b==='rogue')))",
            ),
        ],
    )
    install(
        files,
        "workshop_exit.mjs",
        [
            (
                "from,to,feet:20,sourceRef:project",
                "from,to,feet:r==='11c'?c.route11[Number(from!==r)]:20,sourceRef:project",
            ),
            ("x.to===SAFE&&e.at<deadline()?", "x.to===SAFE?"),
        ],
    )
    install(
        files,
        "aftermath_shop.mjs",
        [
            (
                "      at(id) === at(t) &&",
                "      at(id)===at(t) && (at(id)!==stop || (id==='rogue')===(t==='rogue')) &&",
            )
        ],
    )
    install(
        files,
        "life_guard.mjs",
        [
            (
                "const feet = (id,t) => c.at(id) === c.at(t) ?",
                "const feet = (id,t) => c.at(id)===c.at(t) && (c.at(id)!=='retreat-safe'||(id==='rogue')===(t==='rogue')) ?",
            )
        ],
    )
    files["outpost_gate.mjs"] = (HERE / "outpost_gate.mjs").read_bytes()
    install(
        files,
        "workshop.mjs",
        [
            (
                "import {travel}",
                "import {face as die} from './outpost_gate.mjs';\nconst rallyDie=(seed,id,t,j)=>die(seed,8,'after',id,t,j);\nimport {travel}",
            ),
            (
                "clock=()=>session?.now??0,at=id=>session?.position(id).at??'prior';",
                """clock=()=>session?.now??0,zone=id=>session?.position(id).at??'prior';
  const at=id=>phase!=='rally' && zone(id)==='11a'?'retreat-safe':zone(id);""",
            ),
            (
                "  const dagger=daggerAdapter(",
                (HERE / "outpost_join.js.inc").read_text()
                + "  const dagger=daggerAdapter(",
            ),
            (
                "adapters:[...beforeDoors,",
                "adapters:[gather,returnAlone,afterCare,...beforeDoors,",
            ),
            ("return {waitOutside,kit:", "return {where,followup,waitOutside,kit:"),
            (
                "phase==='prior'||phase==='segment'&&(exit?",
                "phase==='prior'||phase==='rally'||phase==='segment'&&(exit?",
            ),
            (
                "active=id;exit?.begin(id);",
                "active=id;if(phase!=='rally')exit?.begin(id);",
            ),
            (
                "pending||exit?.finished()?",
                "pending||phase!=='rally'&&exit?.finished()?",
            ),
            (
                "phase==='prior'||phase==='segment'&&(!exit",
                "phase==='prior'||phase==='rally'||phase==='segment'&&(!exit",
            ),
            (
                "exit?.afterAction(r);observe();",
                "if(phase!=='rally'){exit?.afterAction(r);observe();}",
            ),
            (
                "op=exit?exit.opportunity(q,true):",
                "op=phase==='rally'?null:exit?exit.opportunity(q,true):",
            ),
        ],
    )
    install(
        files,
        "workshop_exit.mjs",
        [
            ("[passages[i],SAFE]", "[passages[i],r==='11c'?'11a':SAFE]"),
            ("zones:[...passages,SAFE]", "zones:[...passages,SAFE,'11a']"),
            ("x.to===SAFE?x.ids", "([SAFE,'11a'].includes(x.to))?x.ids"),
            ("!(e.to===SAFE&&locked", "!([SAFE,'11a'].includes(e.to)&&locked"),
        ],
    )
    return LAB.base.seal(parent.parent, files)


def driver():
    files = exit_turn.driver()
    files["outpost_gate.mjs"] = (HERE / "outpost_gate.mjs").read_bytes()
    files["driver.mjs"] = (
        b"import {face,stealth,shoot,command} from './outpost_gate.mjs';\n"
        + files["driver.mjs"]
    )
    install(
        files,
        "driver.mjs",
        [
            (
                "    initiative:q.initiative,",
                "    route11:q.route11,initiative:q.initiative,",
            ),
            (
                "  const peers=()=>h.party.",
                (HERE / "outpost_walk.js.inc").read_text()
                + "  const peers=()=>h.party.",
            ),
            ("assert.equal(epoch,linkCost?12:6);", "assert.equal(epoch,prefix.at);"),
            (
                "const observation = {probed,sightings,",
                "const observation = {prefix,probed,sightings,",
            ),
            (
                "  const {epoch,preparation,",
                """  if(b.prefix.reason!=='entered'){
    console.log(JSON.stringify(gzipSync(JSON.stringify({q,rankEligible:false,...b})).toString('base64')));
    continue;
  }
  const {epoch,preparation,""",
            ),
            ("{q,linkCost:b.linkCost,", "{q,prefix:b.prefix,linkCost:b.linkCost,"),
        ],
    )
    install(
        files,
        "driver.mjs",
        [
            (
                "  return {observation,decisions};",
                """  observation.sites=h.where();
  observation.post=h.followup();
  observation.final=state(h);
  observation.afterPaid=h.result().payments.filter(e=>e.at>r.at).map(e=>[e.id,e.actor,e.at,e.cost.slotRank,e.cost.spell]);
  assert.deepEqual(h.result().faults,[]);
  return {observation,decisions};""",
            ),
            (
                "{q,prefix:b.prefix,linkCost:",
                "{q,post:b.post,final:b.final,afterPaid:b.afterPaid,sites:b.sites,prefix:b.prefix,linkCost:",
            ),
        ],
    )
    return files


def build(root):
    originals, _ = sim.build(root)
    return {k: edition(v) for k, v in originals.items()}, LAB.base.seal(
        root, driver()
    ) / "driver.mjs"


def route(mode):
    path, total, doors = escape_map.search(mode, (1, -3), -4, "11a")
    require(path[2] == (-1, -4) and doors == 3, "different secret passage")
    return [10, total - 10]


def queries(who="Cleric", mode="square", order="late", arm="normal", n=1, plan="clock"):
    options = {
        "alarm": False,
        "payer": "warlock",
        "guard": "block",
        "cover": 0,
        "history": "tapestry",
        "windows": 100,
    }
    options.update(
        {
            "normal": {},
            "wizard": {"payer": "wizard"},
            "web": {"guard": "adapt"},
            "evasive": {"guard": "dodge"},
            "narrow": {"cover": 2},
            "name": {"history": "name"},
            "brief": {"windows": 1},
            "noise": {"alarm": True},
            "blind": {"guard": "withdraw"},
        }[arm]
    )
    return [
        {
            **sim.query(who, order, plan, "51b", 1)[0],
            **options,
            "memory": "51b" if options["history"] == "tapestry" else "name",
            "grid": mode,
            "arm": arm,
            "seed": base + j,
            "route11": route(mode),
            "approach": [["9a", 80], ["10a", 140], ["10b", 60], ["11a", 65]],
            "stair": 30,
            "deploy": 110,
        }
        for base in STARTS
        for j in range(n)
    ]


N = 32


def schedule():
    for who in ("Cleric", "Ref", "Paladin", "Wizard", "Fighter", "Barbarian"):
        for arm in ("normal", "wizard", "web", "narrow"):
            yield who, "late", arm, "clock"
        if who in ("Cleric", "Ref"):
            yield who, "late", "normal", "direct"
            for order in ("early", "between"):
                yield who, order, "normal", "posted"
            for alt in ("name", "brief", "evasive", "noise", "blind"):
                yield who, "late", alt, "clock"


def sample(key, grid):
    who, order, arm, plan = key
    return queries(who, grid, order, arm, N, plan)


def execute(entry, actor, qs, workers):
    output = LAB.stone_days.jobs(
        [*LAB.stone_days.NODE, str(entry), str(actor)], qs, workers, 4
    )
    rows = [
        json.loads(gzip.decompress(base64.b64decode(line, validate=True)))
        for line in output
    ]
    require(
        [r["q"] for r in rows] == qs and not any(r["rankEligible"] for r in rows),
        "incorrect paired execution",
    )
    return rows


def run(root, workers):
    require(
        not root.exists() and not root.resolve().is_relative_to(ROOT),
        "new external directory",
    )
    actors, entry = build(root)
    spec = {
        "rankEligible": False,
        "versions": {w: v.name for w, v in actors.items()},
        "driver": entry.parent.name,
        "starts": STARTS,
        "n": N,
        "study": list(schedule()),
    }
    write(root / "design.json", encode(spec))
    records = []
    for key in schedule():
        actor = actors[key[0]]
        qs = [r for grid in grid_policy.MODES for r in sample(key, grid)]
        values = execute(entry, actor, qs, workers)
        verify_bundle(actor, actor.name)
        name = "-".join(key)
        write(root / (name + ".jsonl"), LAB.stone_days.lines(values))
        records.append([name, digest(values)])
        print(name, len(values), sum("post" in b for b in values), flush=True)
    write(root / "complete.json", encode({"spec": digest(spec), "records": records}))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("root", type=Path)
    cli.add_argument("--workers", type=int, default=1)
    args = cli.parse_args()
    run(args.root.resolve(), args.workers)
