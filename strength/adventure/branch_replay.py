"""Start a full suffix at a visible first encounter. Replay the exact prefix."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import branch_roads as roads
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import verify_bundle

f, c = roads.f, roads.c


def patch(files):
    files["adventure/branch_random.mjs"] = (f.HERE / "branch_random.mjs").read_bytes()

    def change(name, preamble, changes):
        path = "adventure/" + name + ".mjs"
        files[path] = (preamble + "\n").encode() + files[path]
        f.change(files, path, changes)

    change(
        "well_practice",
        "import {resetTrial,receipt as forkReceipt} from './branch_random.mjs';",
        [
            (
                "  begin(seed,mode);",
                "  resetTrial(seed,q.trialNode,q.trialCopy);begin(seed,mode);",
            ),
            (
                "  return {q,firstWest:",
                "  return {q,repeatAudit:forkReceipt(),firstWest:",
            ),
        ],
    )
    change(
        "outpost_gate",
        "import {scopeRoll} from './branch_random.mjs';",
        [
            (
                "  const cap=Math.floor(4294967296/size)*size;",
                "  address=scopeRoll(seed,size,address);\n  const cap=Math.floor(4294967296/size)*size;",
            )
        ],
    )
    change(
        "well_dice",
        "import {originalDraw,watchNative} from './branch_random.mjs';",
        [
            (
                "  current.streams.set(day.r,'shared');",
                "  watchNative(day.r,'shared');current.streams.set(day.r,'shared');",
            ),
            (
                "current.streams.set(die,ids[i]);",
                "    watchNative(die,ids[i]);current.streams.set(die,ids[i]);",
            ),
            (
                "    const prior=source.die(sides);",
                "    const prior=originalDraw(()=>source.die(sides));",
            ),
        ],
    )
    change(
        "ambush",
        "import {arrive} from './branch_random.mjs';",
        [
            (
                "  function checkMouth(){",
                """  function splitBefore(node){
    arrive(node,()=>({at:s.now,body:body(),positions:ids.map(k=>[k,at(k)]),
      inventory:stock,trip,light,clock:marchTime,log:s.audit(),observed:journal(),
      enemies:npc.status(),camp:lastDawn,interior:npc.interior(),prone:[...npc.prone],
      spells:ids.map(id=>[...actor(id).prepared]),known:ids.map(id=>[...actor(id).used])}));
  }
  function checkMouth(){""",
            ),
            (
                "    need(s.startNative({zone:'threshold',npcOperationId:'h2'})",
                "    splitBefore('post');\n    need(s.startNative({zone:'threshold',npcOperationId:'h2'})",
            ),
            (
                "    need(s.startNative({zone:'threshold',npcOperationId:'h4'})",
                "    splitBefore('west');\n    need(s.startNative({zone:'threshold',npcOperationId:'h4'})",
            ),
            (
                "      need(s.startNative({zone:room,npcOperationId:room})",
                "      if(room==='h8')splitBefore('den');\n      need(s.startNative({zone:room,npcOperationId:room})",
            ),
        ],
    )


def bind(root, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "outside checkout")
    dest = out / "programs"
    dest.mkdir(exist_ok=True, parents=True)
    codes = {}
    for key, h in roads.anchor(root).items():
        folder = root / "pool" / "programs" / h
        files = opened(folder)
        patch(files)
        codes[key] = seal(dest, files).name
    if not (out / "links.gz").is_file():
        record(out, "links", codes)
    require(codes == load(out, "links"), "different continuation engine")
    return codes


def hit(x, node):
    if node == "post":
        return bool(x["contact"])
    if node == "west":
        return bool(x["west"])
    if node == "den":
        return any(
            t.get("room") == "h8" and t["action"] == "inner-entry"
            for _, t in x["roomLog"]
        )
    raise ValueError(node)


def streams(home, folder, start, stop):
    data = roads.inputs()
    for k in roads.pool.KEYS:
        for phase in ("aid", "faces"):
            tag = phase + "-" + k
            pools = []
            if start < roads.DEVELOP:
                pools += load(home / "pool", tag)
            if stop > roads.DEVELOP:
                pools += load(folder / "roads", tag)
            approved = set(roads.seeds(start, stop))
            group = []
            for x in pools:
                q = x["q"]
                if q["seed"] not in approved or q["posture"] != "scout":
                    continue
                side = "full" if k == "main" else "ref"
                want = data[side, q["level"], q["grid"], q["seed"]]
                if "d4" in q:
                    want = dict(want, d4=q["d4"])
                if want == q:
                    group.append(x)
            yield tag, group


def requests(rows, node, copies):
    return [
        dict(x["q"], trialNode=node, trialCopy=j)
        for x in rows
        if hit(x, node) and not (node == "post" and "d4" in x["q"])
        for j in range(copies)
    ]


def launch(out, tag, code, qs, n):
    # Bounded process batches. One immutable session per request. Never
    # promote a partial block or silently substitute another seed on failure.
    if not qs:
        return []
    folder = out / "programs" / code
    verify_bundle(folder, code)
    step = 120
    if not (out / (tag + ".gz")).exists():
        rows = []
        for i in range(0, len(qs), step):
            part = tag + "-part" + str(i)
            page = qs[i : i + step]
            if not (out / (part + ".gz")).is_file():
                records = f.engine.run_block(folder, page, n)
                require([x["q"] for x in records] == page, "incomplete slice")
                record(out, part, records)
            records = load(out, part)
            require([x["q"] for x in records] == page, "mixed slice")
            rows += records
            print(tag, i, len(page), flush=True)
        record(out, tag, rows)
    rows = load(out, tag)
    verify_bundle(folder, code)
    require([x["q"] for x in rows] == qs, "incomplete continuation")
    print(tag, "locked", len(rows), flush=True)
    return rows


def run(home, folder, n, probe, nodes):
    require(1 <= n <= 16 and set(nodes) <= set(roads.NODES), "limits")
    out = folder / ("example" if probe else "pilot")
    codes = bind(home, out)
    for tag, group in streams(home, folder, 0, roads.DEVELOP):
        for node in nodes or roads.NODES:
            qs = requests(group, node, 2 if probe else 8)
            if probe:
                qs = qs[:4]
            if not qs:
                continue
            code = codes[tag]
            verify_bundle(out / "programs" / code, code)
            batch = node + "-" + tag
            data = launch(out, batch, code, qs, n)
            if node == "post":
                alt = [q for x in data for q in roads.pool.complement(x)]
                if alt:
                    launch(
                        out,
                        batch + "-more",
                        codes[tag.replace("aid-", "faces-")],
                        alt,
                        n,
                    )


if __name__ == "__main__":
    run(
        Path(sys.argv[1]),
        Path(sys.argv[2]),
        int(sys.argv[3]),
        int(sys.argv[4]),
        sys.argv[5:],
    )
