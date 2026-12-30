"""A slow rescue descent can finish after combat. No second roll and no rest."""

import base64
import gzip
import json
import sys
import tempfile
from collections import Counter
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import grid_policy
from . import well_paired as paired
from .chain_catalog import require
from .chapter_trials import save
from .continuity_edition import install, opened, seal
from .live_pilot import sha
from .margin_review import LABELS
from .ritual_trials import load, record
from .validation import digest, verify_bundle

HERE = Path(__file__).parent
runtime = paired.runtime
sample = paired.panel
main = paired.main


def build(work, parent):
    files = opened(parent)
    work.mkdir(exist_ok=True)
    install(
        files,
        runtime.ROOM,
        [
            (
                """          if(!activeEnemies().length&&line.some(v=>rung(v).returning&&!onFloor(v))){
            roomState.separated=true;return true;
          }""",
                """          if(!activeEnemies().length&&line.some(v=>rung(v).returning&&!onFloor(v))){
            const pending=line.filter(v=>!onFloor(v));
            const [id]=pending,b=rung(id);
            // Nobody still fighting, bleeding out or blocking the path.
            // Require a secure upper crew and one already committed descent.
            if(pending.length===1&&b.returning&&b.due>=frame.now&&able(sheet(id))&&
               standing().length&&!roomState.runner&&!roomState.escaped&&!roomState.alertAt&&
               figure('Klarg').e.hp===0&&lightUntil()>b.due){
              roomState.returnDue={id,due:b.due,depth:b.depth,light:lightUntil(),above:standing().map(h=>h.id)};
              encounters[which].finished=true;return true;
            }
            roomState.separated=true;return true;
          }""",
            )
        ],
    )
    install(
        files,
        runtime.CHAPTER,
        [
            (
                "    for(const id of npc.interior().base??[])belowParty.add(id);",
                """    for(const id of npc.interior().base??[])belowParty.add(id);
    const later=npc.interior().returnDue;
    if(later){
      const {id,due}=later,clearedAt=s.now;
      if(due>=END||!npc.cleared('h8')||!npc.killed()||light<=due||
         !able(actor(id))||mobile().some(t=>!actor(t).hp&&!actor(t).stable))return end('base-delay-open');
      const before=body(),supply={...stock},rests=historySize();
      if(due>s.now)pause(due-s.now);
      need(able(actor(id))&&s.now>=due&&historySize()===rests,'unearned return');
      belowParty.add(id);
      record('base-delay',{...later,clearedAt,before,after:body(),supply,spent:s.now-clearedAt});
    }""",
            )
        ],
    )
    return seal(work, files)


def triggered(x):
    return any(v and v.get("action") == "slow-rescue" for *_, v, _ in x["steps"])


def frame(key, raw, matched, arm, side):
    return load(raw, side + "-event") if arm == "exit" else load(matched, paired.name(key, side, arm))


def inputs(key, raw, matched, arm):
    src = {s: frame(key, raw, matched, arm, s) for s in main.SIDES}
    chosen = {sample.address(x["q"])[:2] for rows in src.values() for x in rows if triggered(x)}
    return src, chosen


def prepare(first, second, matched, out, n):
    require(1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external")
    out.mkdir()
    queries = {}
    for key, home in (("initial", first), ("repeat", second)):
        for arm in paired.ARMS:
            src, chosen = inputs(key, home, matched, arm)
            for side, rows in src.items():
                for x in rows:
                    q = x["q"]
                    if sample.address(q)[:2] not in chosen:
                        continue
                    uid = "main" if side == "full" else str(q["level"])
                    queries.setdefault(uid, {})[digest(q)] = q
    parents = load(first, "links")
    require(parents == load(second, "links"), "different actors")
    versions = {}
    for uid, pool in queries.items():
        branch = build(out / "programs", first / "programs" / parents[uid])
        versions[uid] = branch.name
        qs = list(pool.values())
        data = runtime.stone_days.jobs(
            [*runtime.stone_days.NODE, str(branch / runtime.HARNESS), str(branch), "event"], qs, n, 2
        )
        rows = [json.loads(gzip.decompress(base64.b64decode(s, validate=True))) for s in data]
        require([v["q"] for v in rows] == qs, "incorrect wait cases")
        record(out, uid, rows)
        print(uid, len(rows), digest(rows), flush=True)
    record(out, "links", versions)


def marker(x):
    return next((r for r in x["log"] if r["type"] == "base-delay"), None)


def certify(a, b):
    require(a["q"] == b["q"], "different return")
    paired.study.check_draws(b, "event")
    step = marker(b)
    if not step:
        require(a == b, "unrelated encounter changed")
        return None
    trigger = next(
        (
            t
            for t, _, _, _, v, _ in a["steps"]
            if v and v.get("action") == "slow-rescue" and v["id"] == step["id"]
        ),
        None,
    )
    require(
        trigger is not None
        and step["due"] == trigger + 600
        and step["time"] == max(step["clearedAt"], step["due"]) < step["light"]
        and step["spent"] == step["time"] - step["clearedAt"]
        and step["above"],
        "incorrect delay",
    )
    old = next(r for r in a["log"] if r["type"] == "exchange")
    new = next(r for r in b["log"] if r["type"] == "exchange")
    require(
        old["group"] == new["group"] == step["before"]
        and old["time"] == new["time"] == step["clearedAt"]
        and old["stock"] == new["stock"] == step["supply"]
        and not new["interior"]["escaped"]
        and all(h[2:4] == k[2:4] for h, k in zip(step["before"], step["after"], strict=True)),
        "changed costs",
    )
    require(
        old["interior"]["separated"]
        and a["reason"] == "split-open"
        and a["steps"] == b["steps"][: len(a["steps"])]
        or (
            a["reason"] == "split-open"
            and [e for e in a["steps"] if e[0] <= step["clearedAt"]]
            == [e for e in b["steps"] if e[0] <= step["clearedAt"]]
        ),
        "early divergence",
    )
    if b["delivered"]:
        order = [r["type"] for r in b["log"]]
        require(
            order.index("base-delay") < order.index("joined-base") < order.index("presented"),
            "missing reunion",
        )
    return step


def evidence(folder):
    return {
        "well_wait.py": sha(Path(__file__).read_bytes()),
        "scope.json": sha((folder / "scope.json").read_bytes()),
    }


def report(first, second, matched, work, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external")
    previous = paired.public(out)
    raw = main.lane_results.initial.old.read(out / "event-cases.csv.gz")
    results = {(r["panel"], r["arm"], r["side"], int(r["level"]), int(r["seed"]), r["grid"]): r for r in raw}
    tapes = {}
    original = load(first, "links")
    branches = load(work, "links")
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        for uid, code in branches.items():
            branch = build(Path(tmp), first / "programs" / original[uid])
            require(branch.name == code, "different return test")
            verify_bundle(work / "programs" / code, code)
            for x in load(work, uid):
                q = x["q"]
                label = (uid, digest(q))
                require(label not in tapes, "repeated wait")
                tapes[label] = x
    used = set()
    checks = {m: {} for m in grid_policy.MODES}
    waits = []
    for key, home in (("initial", first), ("repeat", second)):
        for arm in paired.ARMS:
            src, cohort = inputs(key, home, matched, arm)
            for side, rows in src.items():
                require(
                    digest(rows) == previous["hashes"][paired.name(key, side, arm)],
                    "unpaired previous output",
                )
                for old in rows:
                    q = old["q"]
                    lvl, seed, m = sample.address(q)
                    if (lvl, seed) not in cohort:
                        continue
                    uid = "main" if side == "full" else str(lvl)
                    tok = (uid, digest(q))
                    used.add(tok)
                    x = tapes[tok]
                    checks[m][key, arm, side, lvl, seed] = x
                    w = certify(old, x)
                    if w:
                        rec, _ = paired.audit.inspect(x, side, arm)
                        item = results[key, arm, side, lvl, seed, m]
                        require(item["witness"] == digest(old), "different waiting party")
                        item.update(rec)
                        waits.append(
                            {
                                "panel": key,
                                "arm": arm,
                                "side": side,
                                "level": lvl,
                                "seed": seed,
                                "grid": m,
                                "id": w["id"],
                                "start": w["due"] - 600,
                                "cleared": w["clearedAt"],
                                "due": w["due"],
                                "spent": w["spent"],
                                "light": w["light"],
                                "result": x["reason"],
                                "delivered": int(x["delivered"]),
                                "dead": rec["dead"],
                                "safe": rec["safe"],
                                "proof": digest(x),
                            }
                        )
    require(used == tapes.keys(), "extra returns")
    geometry = grid_policy.choose(checks, paired.audit.surface)
    for r in raw:
        for f in ("seed", "level", *paired.audit.FIELDS):
            r[f] = int(r[f])
    teams, margins, effects = paired.plans(raw)
    history = main.lane_results.initial.old.read(out / "cumulative.csv")
    for panel, stat in product(main.SETS, ("direction", "withOpen")):
        c = Counter(r[stat] for r in effects if r["panel"] == panel and r["part"] == "all")
        history.append(
            dict(scope="well-return-" + panel + "-" + stat, n=sum(c.values()), **{v: c[v] for v in LABELS})
        )
    info = {
        "sources": evidence(out),
        "rankEligible": False,
        "trials": len(tapes),
        "links": branches,
        "geometry": geometry,
        "primary": "alternating" if "alternating" in (geometry["primary"], previous["primary"]) else "square",
        "files": [
            save(out, "wait", waits),
            save(out, "teams-final", teams),
            save(out, "paired-final", margins),
            save(out, "policy-final", effects),
            save(out, "directions", history),
        ],
    }
    (out / "final.json").write_text(json.dumps(info, sort_keys=True, indent=2) + "\n")
    public(out)


def public(folder=main.PUBLIC):
    parent = paired.public(folder)
    summary = json.loads((folder / "final.json").read_bytes())
    mode = "alternating" if "alternating" in (parent["primary"], summary["geometry"]["primary"]) else "square"
    require(
        summary["sources"] == evidence(folder)
        and not summary["rankEligible"]
        and summary["primary"] == mode
        and {k for k, n, h in summary["files"]}
        == {"wait.csv", "teams-final.csv", "paired-final.csv", "policy-final.csv", "directions.csv"},
        "stale waiting report",
    )
    for k, n, h in summary["files"]:
        p = folder / k
        require(sha(p.read_bytes()) == h and len(main.lane_results.initial.old.read(p)) == n, "damaged " + k)
    return summary


if __name__ == "__main__":
    if sys.argv[1] == "report":
        report(*(Path(s) for s in sys.argv[2:]))
    else:
        prepare(*(Path(s) for s in sys.argv[1:5]), int(sys.argv[5]))
