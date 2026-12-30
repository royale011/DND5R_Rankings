"""Adjudicate only the two VEoR chapter goals. Compare cost up to the same action."""

import gzip
import json
import sys
from collections import Counter
from pathlib import Path

from strength.storage import ROOT

from . import chime_audit as audit
from . import chime_report as history
from . import veor_targets as targets
from . import veor_trials as trial
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import sha
from .sortie_results import rows
from .validation import digest, encode, verify_bundle

PUBLIC = ROOT / "docs/work-notes/veor-20261220"
SCOPE = {"book": "VEoR", "card": "4E", "chapter": 11, "level": 20, "target": "Vecna", "event": "51f"}
ROSTER = audit.ORDER
STATS = [
    "entered",
    "main",
    "strict",
    "used",
    "early",
    "stopped",
    "knocked",
    "body",
    "spent",
    "empty",
    "casts",
    "counter",
    "high",
    "blocked",
    "injured",
    "losses",
    "dead",
    "deaths",
    "wiped",
    "fall",
    "bearer",
    "caster",
    "whole",
    "harm",
    "seconds",
    "attempts",
    "afflicted",
    "ticks",
    "active",
    "fate",
    "signal",
    "compromised",
    "intactStrict",
    "noAction",
]
PAIRS = {
    "change": "plain",
    "probe": "knock",
    "three": "knock",
    "five": "knock",
    "warn": "five",
    "parallel": "five",
    "prepared": "five",
    "sight": "knock",
    "wait": "knock",
    "cover": "sight",
    "rays": "knock",
    "guarded": "cover",
}


def location(exiled, heard):
    # 4E, chapter 10 only. A resisted attempt may still precede a disclosure.
    require(type(exiled) is bool and type(heard) is bool and not (exiled and heard), "repeat location")
    return exiled or heard


def validate(x, mode):
    if x["q"].get("cap") is not None and x.get("sleep"):
        # Earlier challenges were against an awake target. Check the
        # knockout and the live saves separately using their actual tapes.
        require(all(op["at"] <= x["sleep"]["at"] for op in x["ops"]), "pressure after the fall")
        audit.verify_turns({**x, "ops": []})
        audit.vecna({**x, "sleep": None}, mode)
        if x["ch"]:
            require(x["ch"]["hp"] == 1 and x["ch"]["at"] > x["sleep"]["at"], "invalid knockout timing")
    else:
        audit.vecna(x, mode)
    require(sum(p[2] == "chime" for p in x["pay"]) == int(bool(x["ch"])), "missing item payment")


def goal(scope, strict, chapter, proof):
    require(
        scope == SCOPE and trial.MAIN == "chapter" and trial.CONTROL == "strict", "not the chapter 11 ending"
    )
    for mode, x in [(trial.CONTROL, strict), (trial.MAIN, chapter)]:
        validate(x, mode)
    audit.partner(strict, chapter, proof)
    require(strict.get("risk") == chapter.get("risk"), "costs from after the branch")
    event = chapter["ch"]
    if not event or event["hp"] > 50:
        require(not chapter["won"] and not strict["won"], "early target")
        return False
    require(
        chapter["won"] and 1 <= event["hp"] <= 50 and chapter["uses"] == 0 and event["id"] == "Rogue",
        "missing paid trigger",
    )
    return True


def health(x):
    r = x["risk"]
    current = {id_: list(z) for id_, z in zip(ROSTER, r["from"], strict=True)}
    require(all(a > 0 and not dead for a, dead in current.values()), "missing opening")
    if x["ch"]:
        require(r["end"][-1][0] > 0 and not r["end"][-1][1], "absent bearer")
    if x["won"] or not x["ch"]:
        require(r["end"] == [v[:2] for v in x["occupants"]], "wrong terminal state")
    locked = set()
    blocked = None
    hits = []
    losses = []
    drops = []
    last = r["start"]
    for v in r["events"]:
        k, t = v["kind"], v["at"]
        require(last <= t <= x["at"], "unsorted cost event")
        last = t
        if k == "injury":
            who = v["id"]
            hp, dead = current[who]
            require(
                not dead and hp == v["before"] and max(0, hp - v["amount"]) == v["hp"], "unexplained HP loss"
            )
            current[who] = [v["hp"], v["dead"]]
            hits.append((t - r["start"], hp - v["hp"]))
            if hp > 0 and not v["hp"]:
                losses.append((t, who))
        if k == "dropped-to-zero":
            drops.append((t, v["id"]))
        if k == "afterthought" and v["hit"]:
            locked.add(v["target"])
        if k == "afterthought-ongoing":
            require(v["id"] in locked and v["dc"] == 20, "unearned ongoing damage")
            if v["result"] >= v["dc"]:
                locked.remove(v["id"])
        if k == "recovery-blocked":
            require(blocked is None and v["id"] in locked, "unproved healing lock")
            blocked = v["id"]
        if k == "death-save":
            who = v["id"]
            require(current[who] == [0, False] and 1 <= v["face"] <= 20, "invalid death save")
            denied = v["face"] == 20 and who in locked
            require(
                blocked == (who if denied else None) and v["hp"] == int(v["face"] == 20 and not denied),
                "wrong recovery under Afterthought",
            )
            current[who] = [v["hp"], v["dead"]]
            blocked = None
    require(
        blocked is None
        and list(current.values()) == r["end"]
        and losses == drops
        and r["locked"] == [i for i in ROSTER if i in locked],
        "uncounted party change",
    )
    signal = r["signals"]
    require(len(signal) <= 1 and (not signal or x["q"].get("warn")), "warning unavailable")
    if signal:
        s = signal[0]
        require(
            1 <= s["round"] <= 5
            and 0 < s["hp"] <= [162, 203, 164, 163][ROSTER.index(s["id"])] / 2
            and all(v["at"] <= s["at"] for v in x["ops"]),
            "late pressure",
        )
    return hits, drops


def read_pair(name, a, b, proof):
    done = goal(SCOPE, a, b, proof)
    q = b["q"]
    seed = q["seed"]
    row = {
        "plan": name,
        "part": next(part for part, seeds in trial.SEEDS.items() if seed in seeds),
        "enemy": q["npcPolicy"],
        "seed": seed,
        "route": "".join(map(str, q["order"])),
        **dict.fromkeys(STATS, 0),
        "first": "",
        "firstDeath": "",
        "situation": b["stop"] or "ritual-ended",
        "payment": (b["ch"] or {}).get("outcome", ""),
        "strictPayment": (a["ch"] or {}).get("outcome", ""),
        "strictTrace": a["witness"],
        "mainTrace": b["witness"],
        "receipt": proof["tx"] if proof else "",
        "after": int(bool(proof and proof["changed"])),
    }
    if not b["entered"]:
        require(not done and not b["ch"] and "risk" not in b, "missing chamber")
        return row, []
    cost, drops = health(b)
    r = b["risk"]
    ops = b["ops"]
    used = sum(v.get("spend", False) for v in ops)
    if q.get("cap") is not None:
        require(
            used <= (q["cap"] or 3) and all(1 <= v["round"] <= q["pressure"] for v in ops), "late pressure"
        )
        if q["parallel"]:
            require(all(v["id"] != "Paladin" for v in ops), "wielder used two actions")
    alive = sum(not d for _, d in r["end"])
    missing = {who for _, who in drops}
    kinds = Counter(v["kind"] for v in r["events"])
    row.update(
        entered=1,
        main=int(done),
        strict=int(a["won"]),
        used=int(bool(b["ch"])),
        early=int(bool(b["ch"]) and not done),
        stopped=int(done and not a["won"]),
        knocked=int(bool(b.get("sleep"))),
        body=int(b["alive"] == 0),
        spent=used,
        empty=int(used == 5),
        casts=len(ops),
        counter=sum(z["denied"] for z in ops),
        high=sum(tag in ("cast", "forecast") and level >= 6 for _, _, tag, level, *_ in b["pay"]),
        blocked=kinds["recovery-blocked"],
        injured=int(bool(drops)),
        losses=len(missing),
        dead=int(alive < 4),
        deaths=4 - alive,
        wiped=int(not alive),
        fall=len(drops),
        bearer=int("Rogue" in missing),
        caster=int("Wizard" in missing),
        whole=int(done and alive == 4),
        intactStrict=int(a["won"] and alive == 4),
        harm=sum(y for _, y in cost),
        seconds=b["at"] - r["start"],
        attempts=kinds["afterthought"],
        afflicted=sum(v["kind"] == "afterthought" and v["hit"] for v in r["events"]),
        ticks=kinds["afterthought-ongoing"],
        active=len(r["locked"]),
        fate=kinds["rotten-fate"],
        signal=int(bool(r["signals"])),
        compromised=int(r["from"][1][0] * 2 <= 203),
        first=drops[0][1] if drops else "",
        noAction=int(b["stop"] == "no-acting-party"),
    )
    if alive < 4:
        row["firstDeath"] = next(e["at"] - r["start"] for e in r["events"] if e.get("dead"))
    return row, cost


def compare(name, old, new):
    (a, h), (b, j) = old, new
    require(
        all(a[k] == b[k] for k in ("part", "enemy", "seed", "route", "entered")) and a["entered"],
        "mismatched conditions",
    )
    limit = min(a["seconds"], b["seconds"])
    h1, h2 = (sum(loss for t, loss in stream if t < limit) for stream in (h, j))
    values = {
        "pairs": 1,
        "until": limit,
        "sharedOld": h1,
        "sharedNew": h2,
        "deathsOld": int(a["firstDeath"] != "" and a["firstDeath"] < limit),
        "deathsNew": int(b["firstDeath"] != "" and b["firstDeath"] < limit),
        "oldLoss": a["harm"],
        "newLoss": b["harm"],
        "more": int(h2 > h1),
        "less": int(h2 < h1),
        "later": int(b["seconds"] > a["seconds"]),
    }
    for k in ("main", "strict", "dead", "injured", "wiped"):
        values[k + "Added"] = int(b[k] > a[k])
        values[k + "Lost"] = int(b[k] < a[k])
    return {
        "plan": name,
        "baseline": a["plan"],
        "enemy": a["enemy"],
        "part": a["part"],
        "seed": a["seed"],
        **values,
    }


def total(data, labels, keys):
    groups = {}
    for row in data:
        for tag in ("all", row["part"]):
            k = (*[row[l] for l in labels], tag)
            group = groups.setdefault(k, Counter())
            group["n"] += 1
            group.update({f: row[f] for f in keys})
    return [{**dict(zip((*labels, "part"), k, strict=True)), **dict(c)} for k, c in groups.items()]


def recheck(runs):
    old = {
        (x["plan"], x["rule"], x["enemy"], int(x["seed"])): x
        for x in rows(history.PUBLIC / "outcomes.csv.gz")
        if x["test"] == "confirm" and x["plan"] in ("plain", "change") and x["mode"] == "blind"
    }
    requests = [
        (name, q)
        for name in ("plain", "change")
        for q in trial.old.questions(name)
        if q["tableMode"] == "blind"
    ]
    out = []
    for (key, q), a, b in zip(requests, *runs, strict=True):
        require(a["q"] == b["q"] == q and a.get("risk") == b.get("risk"), "altered earlier input")
        if b["entered"]:
            health(b)
        record = {
            "plan": key,
            "seed": q["seed"],
            "enemy": q["npcPolicy"],
            "entered": int(b["entered"]),
            "blocked": sum(e["kind"] == "recovery-blocked" for e in b.get("risk", {}).get("events", [])),
        }
        for mode, v in [(trial.CONTROL, a), (trial.MAIN, b)]:
            audit.vecna(v, mode)
            x = old.pop((key, mode, q["npcPolicy"], q["seed"]))
            require(int(x["entered"]) == v["entered"], "changed approach")
            current = history.stage("confirm", key, mode, v)
            if not record["blocked"]:
                require(
                    all(str(current[k]) == x[k] for k in x if k != "witness"),
                    "change outside corrected turns",
                )
            record["old" + mode.title()] = int(x["won"])
            record[mode] = int(v["won"])
        out.append(record)
    require(not old, "missing historical coverage")
    return out


def target_checks(work):
    all_rows = []
    pins = {}
    programs = {}
    for name in targets.SAMPLE:
        source, regular = targets.public_rows(name, work)
        payload = json.loads(gzip.decompress((work / "sensitivity" / (name + ".gz")).read_bytes()))
        pins[name] = digest(payload)
        require(payload["pairedWith"] == digest(regular), "changed earlier observations")
        other = payload["program"]
        require(other != source and programs.setdefault(source, other) == other, "wrong order control")
        verify_bundle(work / "assembled" / other, other)
        for orig, mirror in zip(regular, payload["rows"], strict=True):
            x = orig["risk"]
            y = mirror["risk"]
            require(
                orig["q"] == mirror["q"] and x["start"] == y["start"] and x["from"] == y["from"],
                "different party at ruby",
            )
            validate(mirror, trial.MAIN)
            health(mirror)
            ties = y["ties"]
            require(
                all(
                    t["formerly"] == "Wizard"
                    and t["now"] == "Bard"
                    and t["feet"] >= 5
                    and x["start"] <= t["at"] <= mirror["at"]
                    for t in ties
                ),
                "impossible tie",
            )
            if not ties:
                require(
                    orig["prior"] == mirror["prior"]
                    and orig["won"] == mirror["won"]
                    and {k: v for k, v in y.items() if k != "ties"} == x,
                    "outcome changed without tie",
                )
            q = orig["q"]
            for tag, row in (("original", orig), ("swap", mirror)):
                risk = row["risk"]
                fallen = {v["id"] for v in risk["events"] if v["kind"] == "dropped-to-zero"}
                dead = sum(int(d) for _, d in risk["end"])
                line = {
                    "plan": name,
                    "enemy": q["npcPolicy"],
                    "order": tag,
                    "part": next(k for k, seeds in trial.SEEDS.items() if q["seed"] in seeds),
                    "tied": int(bool(ties)),
                    "main": int(row["won"]),
                    "gained": int(mirror["won"] and not orig["won"]),
                    "lost": int(orig["won"] and not mirror["won"]),
                    "dead": int(dead > 0),
                    "deaths": dead,
                }
                for actor, (_, d) in zip(ROSTER, risk["end"], strict=True):
                    line[actor + "Dead"] = int(d)
                    line[actor + "Down"] = int(actor in fallen)
                    line[actor + "Fate"] = sum(
                        e["kind"] == "rotten-fate" and e["target"] == actor for e in risk["events"]
                    )
                all_rows.append(line)
    return total(all_rows, ["plan", "enemy", "order"], list(all_rows[0])[4:]), pins


def origin():
    checked = history.public()
    require(
        all(g == {"primary": "square", "quarantined": {}} for g in checked["grid"]), "check distance fallback"
    )
    return {
        "previous": digest(checked),
        "goal": SCOPE,
        "main": trial.MAIN,
        "control": trial.CONTROL,
        "rankEligible": False,
        "code": {
            p.name: sha(p.read_bytes())
            for p in (
                Path(__file__),
                Path(trial.__file__),
                Path(targets.__file__),
                trial.HERE / "veor_choices.js.inc",
                trial.HERE / "veor_costs.js.inc",
            )
        },
    }


def public(folder=PUBLIC):
    meta = json.loads((folder / "audit.json").read_bytes())
    require(meta["basis"] == origin(), "outdated rule or program")
    tables = {"outcomes.csv.gz", "summary.csv", "paired.csv", "history.csv", "targets.csv"}
    for name, n, h in meta["tables"]:
        require(name in tables and n > 0 and sha((folder / name).read_bytes()) == h, "invalid evidence")
        tables.remove(name)
    require(
        not tables
        and set(meta["order"]) == set(targets.SAMPLE)
        and set(meta["runs"]) == set(trial.PLANS) | {"recheck"},
        "incomplete evidence",
    )
    return meta


def build(work, dest):
    require(all(not p.resolve().is_relative_to(ROOT.resolve()) for p in (work, dest)), "use outside cache")
    history.sources()
    meta = {"basis": origin(), "runs": {}, "programs": {}}
    kas = rows(history.PUBLIC / "carriers.csv.gz")
    for k in kas:
        require(
            int(k["known"]) == location(bool(int(k["exiled"])), bool(int(k["heard"])))
            and int(k["exiled"]) <= int(k["used"]),
            "unproved chapter 10 result",
        )
    meta["chapter10"] = len(kas)
    results = []
    paired = []
    cache = {}
    openings = {}
    programs = set()
    for name in trial.PLANS:
        payload = json.loads(gzip.decompress((work / (name + ".gz")).read_bytes()))
        meta["runs"][name] = digest(payload)
        for p in payload["programs"]:
            if p not in programs:
                verify_bundle(work / "assembled" / p, p)
                programs.add(p)
        family = trial.PLANS[name][0]
        require(
            meta["programs"].setdefault(family, payload["programs"]) == payload["programs"]
            and len(set(payload["programs"])) == 2,
            "unpaired programs",
        )
        proofs = {p["i"]: p for p in payload["proof"]}
        require(len(proofs) == len(payload["proof"]) and len(payload["runs"]) == 2, "duplicate evidence")
        for i, (q, a, b) in enumerate(zip(trial.questions(name), *payload["runs"], strict=True)):
            require(q == a["q"] == b["q"], "different question")
            row, cost = read_pair(name, a, b, proofs.pop(i, None))
            if not row["entered"]:
                require(b["stop"] == "neverwinter-party-incapacitated", "changed approach outcome")
            results.append(row)
            initial = [
                q["order"],
                b["entered"],
                b.get("risk", {}).get("from"),
                [
                    v
                    for v in b["pay"]
                    if v[2] not in ("chime", "forecast") and v[4] in ("", "Hypnotic Pattern")
                ],
            ]
            require(openings.setdefault(q["seed"], initial) == initial, "different entry or expenditure")
            if row["entered"]:
                if name in PAIRS:
                    paired.append(compare(name, cache[PAIRS[name], i], (row, cost)))
                if name in PAIRS.values():
                    cache[name, i] = row, cost
        require(not proofs, "unmatched divergence")
    summary = total(results, ["plan", "enemy"], STATS)
    contrast = total(paired, ["plan", "baseline", "enemy"], list(paired[0])[5:])
    require(all(x["n"] == x["pairs"] for x in contrast), "incorrect denominator")
    earlier = json.loads(gzip.decompress((work / "recheck.gz").read_bytes()))
    meta["runs"]["recheck"] = digest(earlier)
    repeats = recheck(earlier)
    meta["openings"] = len(openings)
    meta["reached"] = sum(x[1] for x in openings.values())
    meta["pairs"] = len(results)
    meta["changed"] = sum(r["stopped"] for r in results)
    meta["followingTurn"] = sum(r["after"] for r in results)
    role, meta["order"] = target_checks(work)
    dest.mkdir()
    meta["tables"] = [
        save(dest, "outcomes", results, compress=True),
        save(dest, "summary", summary),
        save(dest, "paired", contrast),
        save(dest, "history", repeats),
        save(dest, "targets", role),
    ]
    (dest / "audit.json").write_bytes(encode(meta) + b"\n")
    require(public(dest) == meta, "failed readback")
    print(
        meta["openings"], meta["reached"], meta["pairs"], meta["changed"], meta["followingTurn"], digest(meta)
    )


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]))
