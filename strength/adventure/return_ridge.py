"""Continue H4 with equal activation, visible casualties and actual return receipts."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import branch_march as march
from . import branch_replay as old
from . import return_controls as control
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import verify_bundle

f = march.f
HERE = Path(__file__).parent
MODES = {
    "standard": ("slope", True, "recovering-last"),
    "alone": ("single", True, "recovering-last"),
    "wide": ("mouth", True, "recovering-last"),
    "file": ("slope", True, "march"),
    "no-link": ("slope", False, "recovering-last"),
}


def patch(files):
    turns = "adventure/ambush_turns.mjs"
    book = "adventure/ambush.mjs"
    files["adventure/return_map.mjs"] = (HERE / "return_map.mjs").read_bytes()
    for path in (turns, book):
        files[path] = b"import * as link from './return_map.mjs';\n" + files[path]
    src = files[turns].decode()
    start = src.index("          incoming.debris=true;const save=")
    end = src.index("        }\n      }\n      // Cross the threshold", start)
    roll = src[start:end]
    f.change(
        files,
        turns,
        [
            (
                "    pickups:(id,zone)=>",
                """    looseAt(id,point){
      return [...dropped].filter(([name,t])=>t.owner===id&&t.zone==='threshold'&&position(name)?.at==='threshold'&&
          position(name).holder===null&&t.point[0]===point[0]&&t.point[1]===point[1]).map(([name])=>name);
    },
    pickups:(id,zone)=>""",
            ),
            (
                "const priorWater=!!pressure.reporter?.water||!!earlier?.surge;",
                "const priorWater=!!pressure.reporter?.water||!!earlier?.surge||!!earlier?.earlier;",
            ),
            (roll, (HERE / "return_fall.js.inc").read_text()),
            (
                "      need(down.length===1,'different rescue');\n      pcOrder.push(...pcOrder.splice(pcOrder.indexOf(down[0]),1));",
                """      need(down.length>=1,'no recovery');
      for(const j of down)pcOrder.push(...pcOrder.splice(pcOrder.indexOf(j),1));""",
            ),
            (
                "      earlier:priorWater,crew:lower.map",
                "      visit:(earlier?.visit??0)+1,starting:pc.map(p=>p.slice(0,2)),earlier:priorWater,crew:lower.map",
            ),
            (
                "    const d=(size,...key)=>face(deal.seed,size,'west',...key);",
                """    const d=(size,...key)=>face(deal.seed,size,'west',...key);
    const assistance=(size,...key)=>incoming.visit===1?d(size,...key):d(size,'revisit',incoming.visit,...key);""",
            ),
            (
                "    const confirm=()=>incoming.passed.length===4&&!incoming.pending;",
                "    const confirm=()=>incoming.passed.length===4&&!incoming.pending&&!incoming.edgeHolder;",
            ),
            (
                "    function go(_,i,rd){",
                (HERE / "return_help.js.inc").read_text() + "    function go(_,i,rd){",
            ),
            (
                "      if(!able(a)||saved(id))return true;",
                "      if(!able(a))return true;\n      if(saved(id)){supportAtLedge(i,rd,movement);return true;}",
            ),
            (
                "      const patient=pcOrder.find(j=>!saved(ids[j])&&!day.party[j].dead&&!day.party[j].hp&&feet(pc[i],pc[j])<=60);",
                """      moveForAid(i,rd,speed);
      const patient=pcOrder.find(j=>!saved(ids[j])&&!day.party[j].dead&&!day.party[j].hp&&feet(pc[i],pc[j])<=60);""",
            ),
            (
                "d(4,'aid',rd,0)+d(4,'aid',rd,1)",
                "assistance(4,'aid',rd,0)+assistance(4,'aid',rd,1)",
                2,
            ),
            ("d(20,'medicine',rd,", "assistance(20,'medicine',rd,", 2),
            (
                "        test={face,mod:a.p.stat[1]};",
                """        const skill=a.p.mod.Acrobatics;
        need(Number.isInteger(skill)||!a.p.trained.has('Acrobatics'),'unbound proficiency');
        test={face,mod:skill??a.p.stat[1]};""",
            ),
        ],
    )
    f.change(
        files,
        book,
        [
            (
                "    if(z==='junction'&&plan.order==='deliver'&&!metShop",
                "    if(atFoot&&z==='junction')return [{to:'village'}];\n    if(z==='junction'&&plan.order==='deliver'&&!metShop",
            ),
            (
                "  function goWest(){",
                (HERE / "return_cover.js.inc").read_text() + "  function goWest(){",
            ),
            (
                "    if(trip.west)trip.firstWest=trip.west;",
                "    if(trip.west){(trip.westHistory??=[]).push(trip.west);trip.firstWest??=trip.west;}",
            ),
            (
                "checkMouth,meet,get ids()",
                "checkMouth,meet,linkWest,retire,tryLamp,get ids()",
            ),
            (
                """    if(!p.goWest()){
      if(!p.takeCover())return stop('west-open');
      if(!act('light'))return stop('no-light-after-cover');
      if(!p.goWest())return stop('second-west-open');
    }""",
                """    for(let visit=1;visit<=3;visit++){
      if(p.goWest())break;
      const response=p.linkWest();
      if(response==='withdraw')return stop(p.retire()?'returned-after-loss':'retirement-open');
      if(response==='pending'){
        if(visit!==1||!p.takeCover())return stop(visit===1?'west-open':'second-west-open');
      }
      if(visit===3)return stop('visit-limit');
      if(!p.tryLamp())return stop('no-light-after-cover');
    }""",
            ),
        ],
    )
    f.change(
        files,
        "adventure/well_practice.mjs",
        [
            (
                "  return {q,firstWest:",
                "  return {q,crossingCare:trip.crossingCare,westHistory:trip.westHistory??[],firstWest:",
            )
        ],
    )


def bind(prior, root):
    require(not root.resolve().is_relative_to(ROOT.resolve()), "external")
    path = root / "programs"
    path.mkdir(exist_ok=True, parents=True)
    base = root / "source"
    versions = march.bind(prior, base)
    codes = {}
    for k, h in versions.items():
        folder = base / "programs" / h
        verify_bundle(folder, h)
        files = opened(folder)
        patch(files)
        codes[k] = seal(path, files).name
    if not (root / "links.gz").exists():
        record(root, "links", codes)
    require(load(root, "links") == codes, "different edition")
    return codes


def groups(prior, earlier, work, source):
    if source == "old":
        yield from old.streams(prior, earlier, 0, old.roads.END)
    else:
        require(source == "fresh", "scope")
        for k in old.roads.pool.KEYS:
            for phase in ("aid", "faces"):
                tag = phase + "-" + k
                yield tag, load(work / "ordinary", tag)


def select(rows, probe):
    keep = [x for x in rows if x.get("west")]
    if not probe:
        return keep
    chosen = {}
    for x in keep:
        w = x["west"]
        k = (
            x["stop"],
            bool(w["passed"]),
            bool(x["firstWest"]),
            sum(t["dead"] for t in w["people"]),
            sum(t["stable"] for t in w["people"]),
        )
        chosen.setdefault(k, x)
    return list(chosen.values())


def ask(x, mode):
    edge, aid, formation = MODES[mode]
    return dict(x["q"], edgeRule=edge, extend=aid, walkBack=formation)


def run(prior, earlier, work, n, label, source, probe):
    root = work / label
    codes = bind(prior, root)
    for tag, orig in groups(prior, earlier, work, source):
        qs = [ask(x, "standard") for x in select(orig, probe)]
        if qs:
            control.launch(root, root, source + "-" + tag, codes[tag], qs, n)


if __name__ == "__main__":
    run(
        *(Path(i) for i in sys.argv[1:4]),
        int(sys.argv[4]),
        sys.argv[5],
        sys.argv[6],
        int(sys.argv[7]),
    )
