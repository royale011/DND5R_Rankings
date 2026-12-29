"""Matched foursomes; reseat and prepare each actor before entering the guard zone."""

from pathlib import Path
from fractions import Fraction as F
import sys, json
from strength.adventure import volunteer_confirm, rotation_scoring
from strength.adventure.validation import encode, digest
from strength.adventure.chain_catalog import require

HERE = Path(__file__).resolve().parent


def runner(root):
    s = (root / "entry.mjs").read_text()
    front = s[: s.index("for (const { choice, seed, policy, plan, detail = false }")]
    script = s[
        s.index("  assert.ok(['ordinary'") : s.index("  const events = log.filter")
    ]
    script = script.replace(
        "    seed,\n    policy,", "    seed,picks,ruler,\n    policy,"
    )
    script = script.replace(
        "  const front = playMountain",
        "  const begin=h.day.party.map(a=>[a.hp,a.p.ac,a.wind,a.surge,[...a.slots],a.pact??0,a.successes,a.failures]);\n  const front = playMountain",
    )
    requires = '  // Detect the common failure in which the slot exists and a legal spell\n  // is prepared but a base-only payment registry silently hides its use.\n  for (const [i,m] of h.party.actors.entries()){\n    const a=m.actor;\n    if (!["Cleric","Wizard"].includes(a.p.cls))continue;\n    for(const spell of (a.p.cls==="Wizard"?["Magic Missile"]:["Healing Word","Cure Wounds"])){\n      const routes=m.sourceInventory.filter(g=>g.resource===spell && g.families?.includes("slot"));\n      const permitted=routes.some(g=>m.io.enumerate({actorId:m.id,claim:{spell,route:"slot",grantId:g.grantId}},m.io.snapshot()).length>0);\n      const available=a.prepared.has(spell)&&!!a.can(spell,0,{adventureFamily:"slot"})&&h.referee.gear.free(m.id)>0;\n      assert.equal(permitted,available,m.id+"/"+picks[i]+"/"+spell);\n    }\n  }\n'
    require(script.count("  const front = playMountain") == 1, "preflight")
    script = script.replace(
        "  const front = playMountain",
        requires + "  const settle=trackCasts(h,picks);\n  const front = playMountain",
    )
    from cast_ledger import book, BOOK_SHA

    charges = (
        (HERE / "door_commit.inc")
        .read_text()
        .replace("__RIGHTS__", encode(book()).decode())
        .replace("__RIGHTS_SHA__", BOOK_SHA)
    )
    return (
        front
        + charges
        + (HERE / "journal.inc").read_text()
        + """
async function play(query){
  const {seed,picks,ruler,hero}=query;
  const choice='ordinary',policy='observe',plan='wake';
"""
        + script
        + (HERE / "door_probe.inc").read_text()
        + """
}
const {readFileSync,writeFileSync}=await import("node:fs");
const tasks=JSON.parse(readFileSync(raw));
const answers=[];
for(const job of tasks){
  try {answers.push([job,await play(job)]);}
  catch(e){ console.error(JSON.stringify(job),e.stack);throw e; }
}
writeFileSync(process.argv[4],JSON.stringify(answers),{flag:'wx'});
"""
    )


def hands(src):
    records = json.loads((src / "choices.json").read_bytes())
    return records["hands"]


def choose(values, point):
    acc = F(0)
    require(sum(F(q["probability"]) for q in values) == 1, "predeclared mass")
    for q in values:
        acc += F(q["probability"])
        if point <= acc * 10**12:
            return q["pick"]
    raise ValueError("lost teammate")


def openings(src, targets=("Fighter/Champion/XPHB", "Fighter", "Ref")):
    choices = hands(src)
    roster = volunteer_confirm.fresh()
    fixed = tuple(rotation_scoring.Start(*c) for c in roster)
    rotation_scoring.Rotation((fixed[:286], fixed[286:]))
    for j, (seed, seats, trio) in enumerate(roster):
        hero = seats.index(0)
        rng = volunteer_confirm.base.timing.base.Stream(seed)
        draws = [rng.number(f"opening/{i}", 10**12) for i in range(4)]
        picks = [
            choose(choices[trio[n - 1]], draws[i]) if n else None
            for i, n in enumerate(seats)
        ]
        for target in targets:
            for row in choices[target]:
                team = picks.copy()
                team[hero] = row["pick"]
                for ruler in ("square", "alternating"):
                    yield dict(
                        index=j,
                        seed=seed,
                        picks=team,
                        hero=hero,
                        role=target,
                        ruler=ruler,
                        weight=row["probability"],
                    )


def make(root, deck, work):
    work.mkdir()
    (work / "run.mjs").write_text(runner(root))
    jobs = list(
        openings(
            deck,
            (
                "Fighter/Champion/XPHB",
                "Fighter",
                "Ref",
                "Cleric",
                "Cleric/Life Domain/XPHB",
                "Wizard",
                "Wizard/Evoker/XPHB",
            ),
        )
    )
    require(len(jobs) == 572 * 11 * 2, "wrong scope")
    (work / "all.json").write_bytes(encode(jobs))
    (work / "small.json").write_bytes(encode(jobs[:110]))
    print(len(jobs), digest(jobs))


if __name__ == "__main__":
    make(*map(Path, sys.argv[1:4]))
