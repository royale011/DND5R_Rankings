"""Return to the actual fork. Four named party members share one ledger."""

import sys
from functools import lru_cache
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import approach_runs as earlier
from . import responder_exact as engine
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import digest, verify_bundle

HERE = Path(__file__).parent
MODES = ("square", "alternating")
SIDES = ("full", "ref")
APPROACH = ("scout", "wade")
ROUTES = ("split", "together", "wait", "local", "team")
PEOPLE = earlier.I.PEOPLE
change = engine.west.run.k.p.I.trial.ed.change


def patch(files):
    scene = "adventure/ambush.mjs"
    turns = "adventure/ambush_turns.mjs"
    files["adventure/well_practice.mjs"] = (HERE / "fork_day.mjs").read_bytes()
    change(
        files,
        "adventure/responder_paths.mjs",
        [
            ("assert.equal(b.count,23);", "assert.ok(b.count===23||b.count===24);"),
            (
                "if(b.index>=19)return Math.max(0,old-1);\n    return old++;",
                """const step=b.index>=19?Math.max(0,old-1):old++;
    return Math.floor(step*6/(b.count-17));""",
            ),
        ],
    )
    change(files, "adventure/picket_policy.mjs", [("&&ready===3&&wounded<=1", "&&ready>=3&&wounded<=1")])
    change(
        files,
        turns,
        [
            ("crew.length===3&&crew.every", "crew.length===(detached()?3:4)&&crew.every"),
            ("[[10,12],[9,12],[9,13]];", "[[10,12],[9,12],[9,13],[8,13]];"),
            ("up().length===3&&strong>=2", "up().length===crew.length&&strong>=2"),
            ("continuing=ableCount===3", "continuing=ableCount===crew.length"),
            ("up().length!==2)return false;", "up().length<2)return false;"),
            (
                "const second=others[0],attending=who=>dist(spot(who),point)<=5;",
                """const attending=who=>dist(spot(who),point)<=5;
      const second=others.find(attending)??others[0];""",
            ),
        ],
    )
    change(
        files,
        scene,
        [
            (
                "  function depart(){",
                """  const joinFirst=deal.route==='wait';
  function mark(label){
    (trip.marks??=[]).push({label,at:s.now,people:ids.map(id=>[id,at(id)]),body:body(),stock:{...stock},marchTime});
  }
  function depart(){
    mark('before-choice');""",
            ),
            (
                "  function meet(){",
                """  function waitAtFork(){
    if(joinFirst){
      trip.verdict={decision:'meet'};
      meet();
    }
    if(deal.route==='unled')overnight('junction');
  }
  function meet(){""",
            ),
            ("const cutter=()=>driver==='rogue'", "const cutter=()=>(driver??deal.driver)==='rogue'"),
            (
                "    if(!p.processCaptive('depart'))return stop('no-tool');",
                "    if(!p.processCaptive('depart'))return stop('no-tool');\n    p.waitAtFork();",
            ),
            (
                "o=>yes(!!driver&&together('threshold')&&!trip.look",
                "o=>yes(together('threshold')&&!trip.look",
            ),
            (
                "    need(driver&&trip.split&&together('threshold'),'lost trail');",
                "    need((!driver||trip.split)&&together('threshold'),'lost trail');",
            ),
            (
                "    need(trip.meeting&&atWork().length===4&&light>s.now",
                "    need(!driver&&atWork().length===4&&light>s.now",
            ),
            ("together('threshold')&&trip.meeting&&light>s.now", "together('threshold')&&light>s.now"),
            ("if(!trip.meeting&&wild&&legs.has(z)", "if((!trip.meeting||joinFirst)&&wild&&legs.has(z)"),
            ("if(trip.meeting&&to==='junction'", "if(trip.meeting&&!joinFirst&&to==='junction'"),
            ("    p.prepareTrail('junction');\n    if(p.order==='deliver'){", "    if(p.order==='deliver'){"),
            ("      p.readyBody();\n    }", "      p.readyBody();\n    }\n    p.prepareTrail('junction');"),
            (
                "    if(p.checkMouth()==='stop')return stop('response');",
                """    p.mark('bank');
    const status=p.checkMouth();
    p.mark('post');
    if(status==='stop')return stop('response');""",
            ),
            (
                "    {\n      if(!go('junction'))return stop('cannot-withdraw');",
                "    if(p.ids.length===3){\n      if(!go('junction'))return stop('cannot-withdraw');",
            ),
            (
                "    // The party takes the western ascent; the stream is not the H5 bridge.",
                "    // The party takes the western ascent; the stream is not the H5 bridge.\n    p.mark('west');",
            ),
            ("    p.beforeDen();", "    p.mark('den');p.beforeDen();"),
            (
                "{processCaptive,wild,order:plan.order",
                "{processCaptive,wild,mark,waitAtFork,order:plan.order",
            ),
        ],
    )


def bind(root, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external only")
    dest = out / "programs"
    dest.mkdir(exist_ok=True, parents=True)
    base = root / "reserve"
    parent = load(base, "links")
    codes = {}
    for key, hash1 in parent.items():
        verify_bundle(base / "programs" / hash1, hash1)
        files = opened(base / "programs" / hash1)
        patch(files)
        codes[key] = seal(dest, files).name
    if not (out / "links.gz").is_file():
        record(out, "links", codes)
    require(load(out, "links") == codes, "different experiment")
    return codes


@lru_cache(None)
def roads():
    return {
        (r["side"], int(r["level"]), int(r["seed"]), r["grid"]): r
        for r in earlier.report.read(earlier.report.PUBLIC / "decisions.csv.gz")
        if any(0 <= int(r["seed"]) - a < 16 for a in earlier.I.BLOCKS[r["source"]])
    }


@lru_cache(None)
def inputs(side, name):
    if name == "unled":
        return {
            k: dict(q, captive=dict(q["captive"], path="unguided")) for k, q in inputs(side, "pursue").items()
        }
    return {
        (r["level"], r["seed"], r["grid"]): r
        for r in (*earlier.I.j.run.cases(side, name, None), *earlier.I.a.runs.questions(side, name))
    }


def request(r, arm, c):
    driver = r["regular"]
    order = driver if arm == "local" else arm
    if arm == "team":
        if driver not in PEOPLE:
            return
        order = r["noSplit"]
        require(order in ("pursue", "regroup"), "unknown decision")
    if order in ("split", "wait"):
        if driver not in PEOPLE:
            return
        order = driver
    name = (
        "deliver"
        if order in ("together", "deliver", "lost")
        else "unled"
        if arm == "wait" or order == "regroup"
        else "pursue"
    )
    key = int(r["level"]), int(r["seed"]), r["grid"]
    q = inputs(r["side"], name)[key]
    return dict(
        q,
        driver=driver if order in PEOPLE else None,
        window=None,
        posture=c,
        response="aid",
        picket="straight",
        hook="far",
        shaded="covered",
        forethought="ordinary",
        entry="answer",
        kennel="ordinary",
        replacement="local",
        behavior="join",
        relay="reserve",
        route="wait" if arm == "wait" else "split" if order in PEOPLE else name,
    )


def groups():
    yield from product(ROUTES, APPROACH, SIDES, (1, 2))


def requests(arm, c, side, l):
    return [
        q
        for (who, lv, _, _), r in sorted(roads().items())
        if who == side
        and lv == l
        and (arm != "local" or r["regular"] not in PEOPLE and r["regular"] not in ("lost", "deliver"))
        and (q := request(r, arm, c))
    ]


def play(root, out, n, arms, limit=0):
    require(set(arms) <= set(ROUTES) and 1 <= n <= 16, "batch")
    codes = bind(root, out)
    for arm, c, s, l in groups():
        if arms and arm not in arms:
            continue
        if limit and c == "wade":
            continue
        data = requests(arm, c, s, l)
        tag = f"{arm}-{c}-{s}-{l}"
        code = codes["aid-" + ("main" if s == "full" else str(l))]
        folder = out / "programs" / code
        if limit:
            data = data[:limit]
        pieces = []
        for i in range(0, len(data), 60):
            sub = f"{tag}-block{i}"
            qs = data[i : i + 60]
            if not (out / (sub + ".gz")).exists():
                record(out, sub, engine.run_block(folder, qs, n))
            parts = load(out, sub)
            require([x["q"] for x in parts] == qs, "mismatched block")
            pieces += parts
        if not (out / (tag + ".gz")).exists():
            record(out, tag, pieces)
        rows = load(out, tag)
        require([u["q"] for u in rows] == data, "missing day")
        print(
            tag,
            len(rows),
            sum(bool(u["cargo"]) for u in rows),
            sum(u["delivered"] for u in rows),
            digest(rows),
            flush=True,
        )
        verify_bundle(folder, code)


if __name__ == "__main__":
    play(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), sys.argv[5:], int(sys.argv[4]))
