"""Replay the affected histories with real drops and a same-room item pickup."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import ritual_trials as study
from .chain_catalog import require
from .continuity_edition import install, opened, seal
from .validation import verify_bundle

HERE = Path(__file__).parent


def edition(root, p):
    files = opened(root / p)
    play = study.sides.PLAY
    scene = study.sides.SCENE
    npc = study.sides.NPC
    install(
        files,
        npc,
        [
            (
                "  function beginTurn(id,r){",
                """  let moved=0;
  function beginTurn(id,r){
    moved=0;""",
            ),
            ("let movement=a.p.speed;", "let movement=a.p.speed-moved;"),
            (
                "  return {tape:dice.record,",
                """  return {depth:at,walk:(id,d,cost)=>{
    if(turn!==id||cost<Math.abs(d-at(id))||cost>pc(id).p.speed||moved)throw Error('invalid collection');
    moved=cost;positions.set(id,d);
  },tape:dice.record,""",
            ),
        ],
    )
    install(
        files,
        scene,
        [
            (
                "  session=new AdventureSession(",
                (HERE / "ritual_pickup.js.inc").read_text() + "  session=new AdventureSession(",
            ),
            ("    cursor=audit.length;", "    cursor=audit.length;loseHeldObjects();"),
            ("const player=Object.freeze({ids:", "const player=Object.freeze({collect,ids:"),
        ],
    )
    install(
        files,
        play,
        [
            (
                "      const v=s.view(id);",
                """      if(id===rod)s.collect(id,'rod');
      s.collect(id,'chime');
      const v=s.view(id);""",
            )
        ],
    )
    install(
        files,
        "adventure/chime_base.mjs",
        [
            ("assert.equal(beat.actorId,r.chime.holder);", "assert.equal(beat.actorId,ch.id);"),
        ],
    )
    install(
        files,
        "adventure/chime_target.mjs",
        [
            (
                "    b.attention=",
                """    b.custody=seen.filter(e=>['dropped-item','picked-item'].includes(e.kind));
    b.attention=""",
            ),
        ],
    )
    return seal(root, files)


def affected(x):
    # A dropped chime only changes control when someone can act after
    # the knockout. Also replay every original holder who woke on a 20.
    fallen = set()
    for v in x["risk"]["events"]:
        if v["kind"] == "dropped-to-zero":
            fallen.add(v["id"])
        if v["kind"] == "death-save" and v["hp"] and v["id"] in ("Paladin", "Rogue"):
            return True
    return "Rogue" in fallen and bool(x.get("sleep"))


def run(work, n, keys=()):
    require(
        1 <= n <= 16 and not work.resolve().is_relative_to(ROOT.resolve()), "external work and physical cores"
    )
    root = work / "assembled"
    base = study.load(work, "manifest")
    dest = work / "pickup"
    dest.mkdir(exist_ok=True)
    batch = {}
    require(set(keys) <= study.PLANS.keys(), "unknown plan")
    for key in keys or study.PLANS:
        count = 0
        for arm in study.ARMS:
            before = study.load(work, arm + "-" + key)
            family = "count" if key == "change" else "finish"
            settled = {}
            for mode, label in zip(study.READINGS, ("rows", "controls"), strict=True):
                source = base[f"{arm}/{family}/{mode}"]
                if source not in batch:
                    batch[source] = edition(root, source)
                p = batch[source]
                indices = [i for i, x in enumerate(before[label]) if affected(x)]
                requests = [before[label][i]["q"] for i in indices]
                values = study.trial.execute(p, requests, n) if indices else []
                verify_bundle(p, p.name)
                count += len(indices)
                settled[label] = {"program": p.name, "indices": indices, "rows": values}
            a = settled["controls"]
            b = settled["rows"]
            require(a["indices"] == [i for i in b["indices"] if i < len(before["controls"])], "lost pair")
            checks = [
                {"i": i, "q": r["q"]}
                for j, (i, r) in enumerate(zip(a["indices"], a["rows"], strict=True))
                if r["won"] != b["rows"][j]["won"]
            ]
            settled["proof"] = (
                study.trial.jobs(
                    [
                        *study.trial.NODE,
                        str(study.trial.base.HERE / "chime_boundary.mjs"),
                        str(root / a["program"]),
                        str(root / b["program"]),
                    ],
                    checks,
                    n,
                    6,
                )
                if checks
                else []
            )
            study.record(dest, arm + "-" + key, settled)
        print(key, count, flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3:])
