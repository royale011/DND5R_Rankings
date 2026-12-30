"""2D. Reuse audited opening cohorts, source actors, carrier movement and recovery."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import draw_cove as draw
from . import draw_cove_report as old
from .chain_catalog import require
from .continuity_edition import install, opened, seal
from .ritual_trials import record
from .validation import digest

HERE = Path(__file__).parent
ROUNDS = "contest_rounds.mjs"
DAY = "contest_day.mjs"
VARIANTS = ("fixed", "ties", "spread")


def supplied():
    for name, b, control, continued, jobs in draw.variants():
        if continued:
            continue
        subset = [q for q in jobs if q["world"]["situation"]["strategy"] == "clear"]
        require(
            len(subset) == 128 and all(q["world"]["situation"]["formation"] == "team" for q in subset),
            "not replication",
        )
        yield name, b, control, subset


def stage(work, inputs, b, control, variant):
    require(variant in VARIANTS and not work.resolve().is_relative_to(ROOT.resolve()), "external job")
    work.mkdir(exist_ok=True, parents=True)
    original = draw.child(inputs, work, b, control, False)
    require(original.name == old.programs(b, control, False), "incoming program")
    if variant == "fixed":
        return original
    files = opened(original)
    for name in ["outpost_gate.mjs", "lane_rules.mjs"]:
        files[name] = (HERE / name).read_bytes()
    files[ROUNDS] = b"import {chooseCell,threatens} from './lane_rules.mjs';\n" + files[ROUNDS]
    script = (HERE / "lane_cove.js.inc").read_text()
    install(
        files,
        ROUNDS,
        [
            (
                "import { space, footprint, PAD, mount, ceiling }",
                "import { space, footprint, PAD, mount, ceiling, close }",
            ),
            (
                "  function nearest(u, choices) {",
                "  const offsets="
                + ("true" if variant == "spread" else "false")
                + ";\n"
                + script
                + "  function nearest(u, choices) {",
            ),
            (
                "return sortBy(choices, (v) => distance(u, v))[0];",
                "return select(u,'nearest',choices,v=>v.id,v=>[distance(u,v)]);",
            ),
            (
                "return sortBy(inReach, (u) => Number(!u.revealed) * 100 + distance(boss, u))[0];",
                "return select(boss,'caster',inReach,v=>v.id,v=>[Number(!v.revealed),distance(boss,v)]);",
            ),
            (
                "if (targets.includes(target) && targets.every((u) => u.pc)) rays.push({ ray, targets });",
                """const visible=targets.filter(t=>eyes(boss,t));
      if (visible.includes(target) && visible.every(u=>u.pc))
        rays.push({ray,targets,known:visible.map(t=>t.id).sort()});""",
            ),
            (
                "const { ray, targets } = rays[0];",
                """const {ray,targets}=select(boss,'breath',rays,v=>v.known.join('/'),v=>[-v.known.length]);
      for(const u of alive())if(eyes(u,boss))witnessed.add(u.id);""",
            ),
            ("    owner = u.id;", "    owner = u.id;decision=0;u.ready=true;"),
            ("    geometry,\n    record,", "    geometry,stepOffer,stepCommit,shifted,\n    record,"),
        ],
    )
    install(
        files,
        DAY,
        [
            (
                "  function player(s, u) {",
                """  let returning=null;
  const sidestep=h.action('b13-sidestep',ref,o=>{
    const id=o.actorId;
    if(!battle||!able(id)||!here(id)||strategy!=='clear'||(acting!==id&&returning!==id))return [];
    const u=battle.by(id);
    const move=battle.stepOffer(u,leaseFor(id),returning===id);
    return move?[{channel:'movement',move}]:[];
  },ctx=>({ok:true,apply:true}),ctx=>{
    const id=ctx.actorId;
    battle.stepCommit(battle.by(id),leaseFor(id),ctx.attempt.move);
  });
  function backToPad(s){
    for(const id of [...battle.shifted]){
      if(!able(id))return false;
      returning=id;
      const ok=step(s,id,v=>v.attempts.find(t=>t.adapterId===sidestep.id));
      returning=null;
      if(!ok||battle.shifted.has(id))return false;
    }
    return true;
  }
  function player(s, u) {""",
            ),
            (
                "      if (wants() && (id === pilot || id === extra))",
                """      if(!u.hp)return null;
      const sidetrack=v.attempts.find(t=>t.adapterId===sidestep.id);
      if(sidetrack)return sidetrack;
      if (wants() && (id === pilot || id === extra))""",
            ),
            (
                "        if (!collect(s))",
                """        if(!backToPad(s))return failed('cannot retrace occupied landing');
        if (!collect(s))""",
            ),
            (
                "[succession, turnEvent, tactical, rejoin,",
                "[succession, turnEvent, tactical, sidestep, rejoin,",
            ),
            (
                "const price = a.can(name, 0, { offTurn: true,",
                "const price = a.can(name, 0, { offTurn: id!==acting,",
            ),
            ("a.slotTurn = prior;", "a.slotTurn = id===acting?true:prior;"),
        ],
    )
    return seal(work, files)


def run(work, source, n, count, keys):
    require(
        count in (4, 16, 32, 64, 128)
        and 1 <= n <= 16
        and not work.resolve().is_relative_to(ROOT.resolve())
        and not work.resolve().is_relative_to(source.resolve()),
        "external run",
    )
    for name, b, control, jobs in supplied():
        for mode in keys or VARIANTS:
            label = name + "-" + mode
            program = stage(work / "arena", source, b, control, mode)
            result = draw.engine.jobs(
                [*draw.engine.NODE, str(program / "contest_observer.mjs")], jobs[:count], n, 1
            )
            require(
                len(result) == count
                and [r["seed"] for r in result] == [q["world"]["seed"] for q in jobs[:count]],
                "missing execution",
            )
            record(work, label, {"program": program.name, "queries": digest(jobs[:count]), "rows": result})
            print(label, count, sum(bool(r["vane"]) for r in result), digest(result), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), sys.argv[5:])
