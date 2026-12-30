"""Compare information and charge rules without choosing against observed dice."""

import json
from pathlib import Path

from strength.adventure import lily_rights, lily_roles
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

HERE = Path(__file__).parent
WITCH = "Warlock/Future You Patron/ValdaPlayerPack"
DIVINER = "Wizard/Diviner/XPHB"
BASES = ("normal", "alone", "whole", "eager", "careful", "priorOnly", "laterOnly")
FUTURE = ("once", "wholeOnce", "low", "high", "mirror")


def prepare(out):
    program, driver = lily_rights.prepare(out)
    patch = lily_rights.prior.sim.race.sim.patch
    patch(
        program,
        [
            (
                "  c.mind=conditions.mind;",
                "  c.forecast=conditions.forecast;c.mind=conditions.mind;",
            ),
            (
                "    opened = c.mind.test(c,who,'door',roll + (value ?? who.card.skill[index]),15) >= 15;",
                "    opened = c.mind.test(c,who,'door',roll + (value ?? who.card.skill[index]),15) >= 15;\n    if(!opened)c.forecast.failed('T13',who.id,c.now);",
            ),
        ],
    )
    patch(
        program.parent / "lily_recovery.mjs",
        [
            (
                "  roll(tag, who, sides, n = 1) {",
                """  roll(tag, who, sides, n = 1) {
    const declared=sides===20&&n===1?this.forecast?.read(this,tag,who):null;""",
            ),
            (
                "    this.counters.set(domain, count + 1);",
                """    this.counters.set(domain, count + 1);
    if(declared!=null)return declared;""",
            ),
            (
                "  reset(a, kind) {",
                "  reset(a, kind) {\n    if(a.id==='0')this.forecast?.rest(kind,this.now);",
            ),
        ],
    )
    patch(
        program.parent / "lily_panel.mjs",
        [
            (
                "  who.policy=site.policy;",
                "  who.forecast=site.forecast;who.policy=site.policy;",
            )
        ],
    )
    patch(
        program.parent / "lily_visit.mjs",
        [
            (
                "    reacts(who,a,hit);",
                "    who.forecast?.failed(tag,a.id,who.now);reacts(who,a,hit);",
            )
        ],
    )
    patch(
        program,
        [
            (
                "  const engineClock = tower(seed, mode);",
                """  const engineClock=tower(seed,mode)
  const originalAttack=engineClock.attack
  engineClock.attack=(e,r)=>{
     const dice=originalAttack(e,r)
     let moved=false,roll=0,cast=null
     const reset=dice.swing,die=dice.die
     dice.swing=j=>{moved=true;roll=0;reset(j);cast=null}
     dice.die=size=>{
        if(moved && size===20 && roll===0){
          const actor=day.party[0]
          const obscured=(e.parityHellDark&&e.parityStarts<=e.parityHellDark.until)||e.invisible
          cast=opening.forecast.declare({
            at:-1-(r*8+foes.indexOf(e)),tag:'claw',id:e.tag,
            ready:!!(actor.hp>0&&!actor.dead&&!actor.away),
            canSee:!!(e.hp>0&&!actor.blind&&!obscured)})
        }
        const idx=roll++
        // Advance the matched attack's independent die address even when
        // that die is replaced. The decision precedes access to its value.
        const normal=die(size)
        if(idx===0&&size===20&&cast!==null)return cast
        if(idx===1&&size===20&&cast!==null)return opening.forecast.secondAttack(cast,normal)
        return normal
     }
     return dice
  }""",
            ),
            (
                "    result.opener=opener;",
                "    opener.forecast=conditions.forecast;result.opener=opener;",
            ),
        ],
    )
    return program, driver


def run(people, volume, doses, out, n, *, reps=16, defense=False):
    require(
        type(n) is int
        and 1 <= n <= 16
        and reps in (1, 16)
        and not out.exists()
        and not any(
            q.resolve().is_relative_to(ROOT.resolve())
            for q in (people, volume, doses, out)
        ),
        "use external paths",
    )
    manifest, _ = lily_rights.grants(people, volume)
    contract = doses / "contracts"
    require(
        digest(json.loads(contract.read_bytes()))
        == json.loads(
            (
                lily_roles.sim.race.sim.contact.previous.old.PUBLIC / "evidence.json"
            ).read_bytes()
        )["assignments"],
        "changed spells",
    )
    game, driver = prepare(out)
    (out / "grants").write_bytes(encode(manifest))
    people_ = lily_roles.identities()[0]
    jobs = []
    for mode in lily_roles.policy.MODES:
        for id, kind, arms in (
            (WITCH, "warlock", BASES + FUTURE),
            (DIVINER, "wizard", BASES),
        ):
            i = next(i for i, q in enumerate(people_) if q["identity"] == id)
            if defense:
                arms = (
                    "normal",
                    "guard",
                    "guardOnly",
                    "guardWhole",
                    "guardOpen",
                    "guardTight",
                )
                if kind == "warlock":
                    arms += ("guardLow", "guardHigh", "guardOne", "guardMirror")
            for j in range(0, len(arms), 2):
                label = mode + kind + str(j)
                jobs.append(
                    Job(
                        label,
                        [
                            "node",
                            str(HERE / "lily_forecast.mjs"),
                            str(volume),
                            str(people / "party.json"),
                            str(game),
                            str(driver),
                            str(contract),
                            str(i),
                            mode,
                            kind,
                            json.dumps(arms[j : j + 2]),
                            str(reps),
                            str(out / (label + ".part")),
                        ],
                        timeout=480,
                    )
                )
    for task in run_jobs(jobs, n):
        require(
            task.exitcode == 0 and not task.error and not task.timed_out,
            task.key + " " + task.stderr.decode()[-896:],
        )
