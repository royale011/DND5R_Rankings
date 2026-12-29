"""Isolated 1E paired policy runs. Preserve the spell ledger, order and actual streams."""

from pathlib import Path
from time import perf_counter_ns as now
from concurrent.futures import ThreadPoolExecutor
import gzip, os, json, sys, subprocess

from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.validation import encode, digest
from strength.physical_workers import physical_cpus
from cast_ledger import make, book
from gate_turns import swap
from gate_pool import accepted, key
from pair_plan import INPUT, RUNNER, sha
from priority import panels, priority, STRATEGIES
from stage_opening import SUB
from twins import archive
from totals import load

HERE = Path(__file__).parent
FOCUS = {429: "alternating", 328: "square", 336: "square"}
ROLES = ("Ref", "Cleric", SUB[1])


def assemble(edition, orders, folder):
    require(
        edition.name == book()["edition"] and sha(orders / "run.mjs") == RUNNER,
        "different source",
    )
    require(
        folder.resolve().is_relative_to("/tmp") and not folder.exists(),
        "isolated version",
    )
    files = opened(edition)
    name = "adventure/mountain_turns.mjs"
    src = files[name].decode()
    src = swap(
        src,
        "const choice=awakened?intercept(proposed,v,'assist'):proposed;",
        """let choice=awakened?intercept(proposed,v,'assist'):proposed;
    let offered=null;
    if(choice.bonus?.name==='Healing Word'){
      const patients=v.allies.filter(m=>m.down&&m.visible&&m.distance<=60).map(m=>m.id);
      if(patients.length>1){
        need(patients[0]===choice.bonus.target,'unrecognized controller');
        offered=globalThis.doorTie.tie('word',v,patients);
        choice={...choice,bonus:{...choice.bonus,target:offered.pick}};
      }
    }""",
    )
    # Equal distribution with one spare point only if both legal targets
    # can absorb the larger share. Preserve the native application order.
    src = swap(
        src,
        "const pool=15,before=a.channel--;let left=pool;",
        """const pool=15,before=a.channel--;let left=pool;
          const extra=candidates.length===2&&candidates.every(j=>Math.floor(day.party[j].p.hp/2)-day.party[j].hp>=8)
            ?globalThis.doorTie.tie('life',v,candidates.map(j=>ids[j])):null;""",
    )
    src = swap(
        src,
        "const paid=Math.min(limit,Math.ceil(left/(candidates.length-k)));",
        """const paid=extra?(ids[j]===extra.pick?8:7):Math.min(limit,Math.ceil(left/(candidates.length-k)));
            if(extra&&paid===8)globalThis.doorTie.committed(extra,ids[j],paid);""",
    )
    src = swap(
        src,
        "heal(j,day.rd[i].sum(2*rank,4)+a.p.prime+(a.p.short==='Life'?rank+2:0));",
        """const points=day.rd[i].sum(2*rank,4)+a.p.prime+(a.p.short==='Life'?rank+2:0);
          heal(j,points);globalThis.doorTie.committed(offered,ids[j],points);""",
    )
    # This installed strategy checks a visible, downed companion within
    # 30 feet. Do not infer opportunities on branches it never considers.
    src = swap(
        src,
        "if(candidates.length&&(candidates.length>1||!v.spells.includes('Healing Word'))){",
        """if(candidates.length)globalThis.doorTie.channel(i,v.at,a.channel);
      if(candidates.length&&(candidates.length>1||!v.spells.includes('Healing Word'))){""",
    )
    files[name] = src.encode()
    folder.mkdir()
    changed = seal(folder, files)
    require(make(changed) == dict(book(), edition=changed.name), "changed authority")
    body = (orders / "run.mjs").read_text().split("const tasks=JSON.parse")[0]
    body = swap(
        body,
        "assert.equal(resolve(base).split('/').at(-1),issued.edition);",
        f"const localAddress='{changed.name}';assert.equal(resolve(base).split(String.fromCharCode(92)).join('/').split('/').at(-1),localAddress);",
    )
    body = swap(
        body, "payment.sourceRef===issued.edition+", "payment.sourceRef===localAddress+"
    )
    # Preserve the derivative receipt. A separate compatibility hash only
    # normalizes the source path for comparison to the db380251 archive.
    body = swap(
        body,
        "return digest([steps,contents]);",
        """trial.priorProof=createHash('sha256')
        .update(JSON.stringify([steps,contents]).replaceAll(localAddress,issued.edition)).digest('hex');
      return digest([steps,contents]);""",
    )
    body = swap(
        body,
        "const history=t.history;",
        """const history=t.history;
    if(spot)trial.heals=history.filter(e=>e.action==='hp-restored'||e.action==='Preserve Life').map(e=>
      [e.at,e.actorId,e.action,e.spell,e.points,e.grants,e.before,e.after]);""",
    )
    body = swap(
        body,
        "  const begin=h.day.party.map",
        "  trial.finish=recordFormation(h.day,logOrder,trial.dice);\n  const begin=h.day.party.map",
    )
    (folder / "runner.mjs").write_text(
        body
        + (HERE / "actual_dice.inc").read_text()
        + (HERE / "choice_trial.inc").read_text()
    )
    (folder / "address").write_text(changed.name)
    print(changed.name)


def validate(q, groups, old, mode):
    require(groups[0]["strategies"][0] == "original", "control")
    reference = groups[0]["r"]
    prior = {k: v for k, v in reference.items() if k != "casting"}
    prior["payments"] = groups[0]["priorProof"]
    require(digest(prior) == old[key(q)], "changed original")
    meta = panels()[q["index"]]

    def actor(unit):
        require(unit in ("seat0", "seat1", "seat2", "seat3"), "invalid identity")
        return meta["actors"][int(unit[-1])]

    arms = STRATEGIES if mode == "all" else (*STRATEGIES, "rev", "mix")
    seen = []
    for row in groups:
        answer = row["r"]
        accepted(q, answer)
        require(
            answer["starts"] == reference["starts"]
            and len(row["stream"]) == 64
            and row["stream"] != digest([])
            and row["draws"] >= row["initiative"] > 0,
            "start",
        )
        charges = [
            (e[1], e[2])
            for e in answer["casting"]["entries"]
            if e[3] == "Healing Word" and e[-1]
        ]
        for t in row["hits"]:
            require(actor(t["id"]) == t["owner"], "different healer")
            if t["paid"] is not None:
                if t["site"] == "word":
                    charges.remove((t["id"], t["pick"]))
                else:
                    require(t["site"] == "life" and t["paid"] == 8, "unexpected split")
            for strategy in row["strategies"]:
                if strategy in STRATEGIES:
                    require(
                        priority(
                            strategy,
                            meta,
                            t["site"],
                            t["owner"],
                            [actor(u) for u in t["raw"]],
                        )[0]
                        == actor(t["pick"]),
                        "unreplayable policy",
                    )
        seen.extend(row["strategies"])
    require(sorted(seen) == sorted(arms), "incomplete coverage")


def run(root, bundle, label, mode):
    out = root / (label + "-data")
    require(
        mode in ("witness", "all") and out.resolve().is_relative_to("/tmp"), "sandbox"
    )
    data = load(root / "v2/all.json")
    require(digest(data) == INPUT, "new schedule")
    edition = bundle / (bundle / "address").read_text().strip()
    opened(edition)
    program = bundle / "runner.mjs"
    proof = digest(
        [
            edition.name,
            sha(program),
            INPUT,
            STRATEGIES,
            mode,
            sha(Path(__file__)),
            sha(HERE / "priority.py"),
        ]
    )
    out.mkdir(exist_ok=True)
    plan = out / "plan"
    if plan.exists():
        require(plan.read_text() == proof, "stale output")
    else:
        require(not any(out.iterdir()), "unknown outputs")
        plan.write_text(proof)
    cases = []
    for q in data:
        if q["role"] not in ROLES:
            continue
        if mode == "witness" and FOCUS.get(q["index"]) != q["ruler"]:
            continue
        frame = panels()[q["index"]]
        team = tuple(
            "@candidate" if j == q["hero"] else card.split(":")[0]
            for j, card in enumerate(q["picks"])
        )
        require(frame["actors"] == team, "slot alignment")
        cases.append((q, frame))
    require(len(cases) == (15 if mode == "witness" else 5720), "dropped profile")
    old = archive()
    cores = physical_cpus()
    require(1 <= len(cores) <= 4, "workers")
    positions = list(range(0, len(cases), 20))

    def worker(n):
        os.sched_setaffinity(0, {cores[n]})
        for start in positions[n :: len(cores)]:
            unit = cases[start : start + 20]
            target = out / f"{start}.gz"
            if target.is_file():
                record = json.loads(gzip.decompress(target.read_bytes()))
                require(
                    record["proof"] == digest([proof, start, record["rows"]]),
                    "stale result",
                )
                outputs = record["rows"]
            else:
                before = now()
                stem = out / f"{start}.{os.getpid()}"
                orders = Path(str(stem) + ".in")
                answers = Path(str(stem) + ".out")
                require(
                    not orders.exists() and not answers.exists(), "existing work file"
                )
                orders.write_bytes(encode(dict(arms=STRATEGIES, mode=mode, tasks=unit)))
                subprocess.run(
                    ["node", "--v8-pool-size=1", program, edition, orders, answers],
                    check=True,
                )
                outputs = load(answers)
            for (query, _), (q, groups) in zip(unit, outputs, strict=True):
                require(query == q, "order")
                validate(q, groups, old, mode)
            if not target.exists():
                payload = encode(
                    dict(
                        rows=outputs,
                        ns=now() - before,
                        proof=digest([proof, start, outputs]),
                    )
                )
                work = Path(str(stem) + ".part")
                with work.open("xb") as f:
                    f.write(gzip.compress(payload, 1, mtime=0))
                    f.flush()
                    os.fsync(f.fileno())
                require(gzip.decompress(work.read_bytes()) == payload, "durability")
                work.rename(target)
                answers.unlink()
                orders.unlink()

    with ThreadPoolExecutor(len(cores)) as pool:
        list(pool.map(worker, range(len(cores))))
    require(all((out / f"{i}.gz").is_file() for i in positions), "missing packets")
    print(mode, len(cases), proof)


if __name__ == "__main__":
    if sys.argv[1] == "assemble":
        assemble(*map(Path, sys.argv[2:5]))
    else:
        run(*map(Path, sys.argv[1:3]), *sys.argv[3:5])
