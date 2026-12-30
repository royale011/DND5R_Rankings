"""Single area-spell substitution during the registered Triboar encounter."""

import gzip
import json
import sys
from pathlib import Path

from strength.adventure import slot_trials
from strength.adventure import turn_town as previous
from strength.adventure.chain_catalog import read, require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.convoy_edition import change
from strength.adventure.live_pilot import sha
from strength.adventure.validation import digest
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

HERE = Path(__file__).parent
MODES = ("same", "fire", "pattern", "still", "team")


def binding(folder, root):
    files = opened(folder)
    area = "adventure/triboar_templates.mjs"
    files[area] = (HERE / "triboar_templates.mjs").read_bytes()
    ref = "5etools-src/data/spells/spells-xphb.json"
    spells = {
        read("spells/spells-xphb.json", "/spell/" + str(i))["name"]: [
            ref + "#/spell/" + str(i),
            sha((ROOT / ref).read_bytes()),
        ]
        for i in (143, 191)
    }
    p = "adventure/giants_turns.mjs"
    files[p] = (
        "import {covers as inArea,candidates as chooseArea} from './triboar_templates.mjs';\nimport {mode}from './aftermath_config.mjs';\nconst spellRef="
        + json.dumps(spells)
        + ";\n"
    ).encode() + files[p]
    change(
        files,
        p,
        [
            (
                " function pcAttack(i,name,id){",
                (HERE / "triboar_spell.js.inc").read_text()
                + "\n function pcAttack(i,name,id){",
            ),
            (
                "    need(mark&&mark.distance===distance,'unseen target');",
                "    need(mark&&mark.distance===distance,'unseen target');\n    if(areaAttack(i,observable,mark))return true;",
            ),
            (
                "   if(target.pc!==undefined)need(!a.con",
                "   if(target.pc!==undefined)need((!a.con||a===wizard&&a.con===hypnotic)",
            ),
            (
                "   if(a.hp===0){a.prone=true;target.dodging=false;",
                """   if(affected.has(target.id))awaken(target,'damage',cause);
   if(a===wizard&&affected.size){
      report('con-check',{amount:n,dc:Math.min(30,Math.max(10,Math.floor(n/2))),before:before.hp,hp:a.hp,maintained:a.con===hypnotic});
      keepFocus();
   }
   if(a.hp===0){a.prone=true;target.dodging=false;""",
            ),
            (
                "choice=aid.withdrawal(pc,v)??chooseGiantsAction(v);",
                "choice=aid.withdrawal(pc,v)??fieldChoice(v);",
            ),
            (
                "  r.react=true;r.bonus=true;r.publicAction=null;",
                """  if(affected.has(r.id)){
    for(const u of bodies())if(u!==r&&!u.actor.dead&&!u.departed&&visible(u,r))r.missedBy.add(u.id);
    r.react=false;r.bonus=false;
    report('miss',{id:r.id,seen:[...r.missedBy]});
    if(effect)note({action:'command-expired-on-inactive-turn',...effect});
    return true;
  }
  r.react=true;r.bonus=true;r.publicAction=null;""",
            ),
            (
                "  if(isGiant(r)){if(fragment.holder)withdrawOrder(r);giantTurn(r);return true;}",
                "  if(shake(r))return true;\n  if(isGiant(r)){if(fragment.holder)withdrawOrder(r);giantTurn(r);return true;}",
            ),
            (
                "     for(const r of bodies())if(!able(r.actor)||currentSpeed(r)<=0)",
                "     keepFocus();\n     for(const r of bodies())if(!able(r.actor)||currentSpeed(r)<=0)",
            ),
            (
                "     aid.check();trackLife();publicObserve();",
                "     keepFocus();aid.check();trackLife();publicObserve();",
            ),
            (
                "return Object.freeze({costs:()=>({...allocation.ledger(),excavation,offers}),",
                "return Object.freeze({area:()=>structuredClone(script),costs:()=>({...allocation.ledger(),excavation,offers}),",
            ),
        ],
    )
    (root / "programs").mkdir(exist_ok=True, parents=True)
    return seal(root / "programs", files)


def driver():
    src = previous.script().split("for(const {where,...input}of JSON.parse(raw))")[0]
    src = src.replace(
        "    turnLedger:diary.observe(h.day)",
        "    spells:h.referee.registry.area(),turnLedger:diary.observe(h.day)",
    )
    return (
        src
        + """
process.env.STREET_ORDER='regular';
process.env.HOLD_ONE='no';
for(const {where,input,policies}of JSON.parse(raw)){
 const choices={};
 for(const plan of policies){
  process.env.STREET_AREA=plan;
  choices[plan]=await town(input);
 }
 writeFileSync(where,gzipSync(JSON.stringify({input,choices,rankEligible:false}),{level:2}),{flag:'wx'});
}
"""
    )


def cases(source, root, pilot):
    target = root / "capture.mjs"
    root.mkdir(parents=True, exist_ok=True)
    require(
        (source / "capture.mjs").read_text() == previous.script(), "different input"
    )
    if not target.exists():
        target.write_text(driver())
    require(target.read_text() == driver(), "stale observer")
    seen = {}
    for q in slot_trials.queries("2A", pilot):
        old = slot_trials.readout(source, q)
        name = old["edition"]
        if name not in seen:
            seen[name] = binding(source / name, root)
        folder = seen[name]
        yield (
            q,
            folder,
            old["observations"]["regular"]["current"],
            root / "results" / folder.name / (digest(q) + ".gz"),
        )


def run(source, root, n, pilot=False, policies=MODES):
    require(
        not root.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16,
        "external workers",
    )
    jobs = []
    for q, folder, original, f in cases(source, root, pilot):
        if f.exists():
            data = json.loads(gzip.decompress(f.read_bytes()))
            require(
                data["input"] == q and data["choices"].keys() == set(policies),
                "unmatched sample",
            )
            continue
        f.parent.mkdir(parents=True, exist_ok=True)
        cmd = [
            "node",
            "--v8-pool-size=1",
            str(root / "capture.mjs"),
            str(folder),
            "2A",
            json.dumps([{"input": q, "where": str(f), "policies": policies}]),
        ]
        jobs.append(
            Job(
                f.stem,
                cmd,
                timeout=450,
                env={
                    "DRAW_RULE": "separate",
                    "DRAW_CHECK": "clean",
                    "UV_THREADPOOL_SIZE": "1",
                },
            )
        )
    print(len(jobs), "street observations", flush=True)
    failures = 0
    for i in range(0, len(jobs), 32):
        for v in run_jobs(jobs[i : i + 32], n):
            if v.error or v.timed_out or v.exitcode or v.stdout_truncated:
                if failures < 4:
                    print(v.key, v.stderr.decode(errors="replace")[:1320], flush=True)
                failures += 1
        print(min(i + 32, len(jobs)), failures, flush=True)
        require(failures < 6, "fix shared case")
    require(not failures, "missing cases")


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), "pilot" in sys.argv)
