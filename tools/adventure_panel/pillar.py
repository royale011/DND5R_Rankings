"""4D object attacks in the old workshop only. This never edits an installed combat program."""

import hashlib
import json
import sys
from pathlib import Path

import fixed
import paired
from maneuver import ARM
from milestones import replace

from strength.adventure import companion_days as cc
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

MODES = ("same", "damageDiagnostic", "free", "paid", "reserve")


def rewrite(text, mode):
    require(mode in MODES, "unknown test")
    if mode == "same":
        return text
    if mode == "damageDiagnostic":
        # Reintroduce just the prior unsupported damage rider to identify
        # an error, never as an alternative permitted by the rulebook.
        anchor = "if(first&&!rod&&m.type!=='object'){"
        return replace(
            text,
            anchor,
            """if(first&&!rod&&m.type==='object'&&s==='Battle Master'&&a.maneuver>0){
        a.maneuver--;raw+=d.sum(h,l>=18?12:l>=10?10:8);
        a.w.sceneCount?.('unsupportedDamage');
      }
      """
            + anchor,
        )
    anchor = "if(!result&&actor)parity.kindred.failedTest(actor);return result;"
    code = """if(!result&&actor?.p.short==='Battle Master'&&actor.day===18&&target?.m.type==='object'){
    actor.w.sceneCount?.('objectMiss');
    if(n===1){actor.w.sceneCount?.('naturalOne');}
    else{
      const turn=actor.careerTurn;
      if(!turn)throw Error('no actual turn');
      const prior=actor.maneuver;
      let size=0;
      if(PLAN==='paid'&&prior>0){actor.maneuver--;size=actor.p.level>=18?12:10;}
      else if(PLAN!=='free'||!turn.freeDie)size=career.maneuver(actor);
      if(size){
        const day=actor.sccDay;
        if(!day||!Number.isInteger(day.envSeed))throw Error('unbound actor');
        const count=turn.observedObjectMiss=(turn.observedObjectMiss??0)+1;
        const extra=new PrecisionDice(precisionMix(day.envSeed^Math.imul(day.at+1,714413)^Math.imul(count,104729)^0x5d014293));
        actor.w.sceneCount?.(prior===actor.maneuver?'free':'spent');
        if(n+bonus+extra.die(size)>=ac){
          actor.w.sceneCount?.('converted');
          return 1;
        }
      }
    }
  }
  """
    # Decision uses only the announced miss, remaining dice and the current
    # turn. The AC comparison is made after payment. No extra damage rider.
    return (
        "import {Dice as PrecisionDice,mix as precisionMix} from './actors.mjs';\n"
        + replace(text, anchor, code.replace("PLAN", json.dumps(mode)) + anchor)
    )


def program(src, where, mode):
    fixed.validate(src)
    files = {
        p.relative_to(src).as_posix(): p.read_bytes()
        for p in src.rglob("*")
        if p.is_file() and p.name != "adventure-engine.json"
    }
    key = "tier-adventure-days/trial/combat.mjs"
    files[key] = rewrite(files[key].decode(), mode).encode()
    hashes = {k: hashlib.sha256(v).hexdigest() for k, v in files.items()}
    out = where / digest(hashes)
    for name, value in files.items():
        f = out / name
        f.parent.mkdir(exist_ok=True, parents=True)
        if not f.exists():
            f.write_bytes(value)
        require(f.read_bytes() == value, "stale evidence")
    (out / "paired-input.json").write_bytes(encode(hashes))
    return fixed.bind(out, where / "observers")


def run(root, output):
    fp = json.loads((ROOT / "5etools-src/data/optionalfeatures.json").read_bytes())[
        "optionalfeature"
    ][159]
    require(fp["name"] == "Precision Attack" and fp["source"] == "XPHB", "recheck rule")
    where = root / "pillar"
    where.mkdir(exist_ok=True)
    jobs = []
    info = {}
    for arm in ("base", "paid"):
        folder = root / arm
        for level in range(17, 21):
            path = folder / "packets" / f"06-{level}.gz"
            actor = paired.read(path)
            require(actor["name"] == ARM, "unverified attacker")
            src, q = fixed.kit(folder, actor, "after")
            spec = {**q, "jobs": [j for j in q["jobs"] if j["task"] == 18]}
            require(len(spec["jobs"]) == 4, "missing team")
            token = arm + str(level)
            task = where / (token + ".json")
            task.write_bytes(encode(spec))
            for mode in MODES:
                home = program(src, where, mode)
                title = token + mode
                info[title] = [arm, level, mode, home.name, task]
                jobs.append(
                    Job(
                        title,
                        [
                            sys.executable,
                            "-B",
                            __file__,
                            "worker",
                            str(task),
                            str(home),
                            title,
                        ],
                        timeout=500,
                    )
                )
    rows = []
    for r in run_jobs(jobs, 8):
        require(
            not r.error and not r.exitcode and not r.timed_out,
            r.stderr.decode(errors="replace")[-730:],
        )
        arm, lv, mode, addr, task = info[r.key]
        name = f"06-{lv}"
        spec = json.loads(task.read_bytes())
        data = paired.read(root / arm / "data" / f"{name}-after.gz")
        check = {(t, s): v["candidate"] for d, t, s, v in data["results"] if d == 18}
        for job, answer in zip(
            spec["jobs"],
            json.loads((where / (r.key + ".out")).read_bytes()),
            strict=True,
        ):
            obs = fixed.extract(job, answer)["candidate"]
            obs["values"] = answer["seats"]["candidate"]["values"]
            old = check[job["team"], job["seed"]]
            if mode == "same":
                require(old == obs, "baseline changed")
            pay = obs["costs"]
            require(
                pay.get("converted", 0)
                <= pay.get("spent", 0) + pay.get("free", 0)
                <= pay.get("objectMiss", 0) - pay.get("naturalOne", 0),
                "false payment",
            )
            a, b = obs["metrics"], old["metrics"]
            rows.append(
                {
                    "arm": arm,
                    "level": lv,
                    "mode": mode,
                    "program": addr,
                    "team": job["team"],
                    "seed": job["seed"],
                    "netChange": 100 * (a[0] - b[0]),
                    "metrics": a[:6],
                    "policy": obs["policy"],
                    "counts": pay,
                    "proof": digest(obs["values"]),
                }
            )
    require(len(rows) == 160, "missing observation")
    output.write_bytes(
        encode(
            {
                "rule": digest(fp),
                "rankEligible": False,
                "rows": sorted(
                    rows,
                    key=lambda r: (
                        r["arm"],
                        r["level"],
                        r["mode"],
                        r["team"],
                        r["seed"],
                    ),
                ),
            }
        )
    )
    for mode in MODES:
        group = [v for v in rows if v["mode"] == mode]
        print(
            mode,
            round(
                sum(v["netChange"] * (7 if v["arm"] == "base" else 1) for v in group)
                / 128,
                5,
            ),
            sum(v["counts"].get("converted", 0) for v in group),
        )


if __name__ == "__main__":
    if sys.argv[1] == "worker":
        task = Path(sys.argv[2])
        output = cc.invoke(Path(sys.argv[3]), json.loads(task.read_bytes()))
        (task.parent / (sys.argv[4] + ".out")).write_bytes(encode(output))
    else:
        run(*map(Path, sys.argv[1:]))
