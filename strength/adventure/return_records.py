"""Tie every replay to a registered opening, an actual decision and a paid outcome."""

import sys
from collections import Counter
from pathlib import Path

from strength.storage import ROOT

from . import branch_evidence as evidence
from . import branch_formation as earlier
from . import grid_policy as grid
from . import return_follow as follow
from . import return_loss as road
from . import return_verify as check
from .chain_catalog import require
from .ritual_trials import load, record
from .validation import digest, verify_bundle

post = follow.post
ridge = follow.ridge
start = follow.start
day = check.day
v = check.v
SCOPE = ("old", "fresh")


def facts(x, tag, source, method, origin, parent):
    q = x["q"]
    require(not x["rankEligible"], "diagnostic only")
    w = v.wave(x) if x.get("contact") else {}
    logs = [
        a for z in x.get("westHistory", []) + [x.get("west")] if z for a in z["log"]
    ]
    falls = [a for a in logs if a["kind"] == "collapse"]
    helps = x.get("crossingCare", [])
    life = day.status(x)
    m = day.mark(x, "last")
    end = day.mark(x, "horizon")
    goals = x["objectives"]
    face = w.get("asked") or 0
    forced = q.get("face", q.get("d4", 0))
    require(not forced or forced == face, "not the requested face")
    proof = digest(x)
    death = life.count("D")
    stop = day.outcome(x)
    loss = x.get("loss", {})
    review = next((e for e in x["trace"] if e.get("type") == "reconsider"), {})
    return {
        "source": source,
        "method": method,
        "level": q["level"],
        "side": "full" if tag.endswith("main") else "ref",
        "seed": q["seed"],
        "grid": q["grid"],
        "arm": q["route"],
        "driver": q["driver"] or "",
        "face": face,
        "forced": int(bool(forced)),
        "second": int(bool(x.get("first"))),
        "oldFace": origin["face"] if origin else face,
        "origin": origin["receipt"] if origin else proof,
        "parent": parent or proof,
        "post": int(bool(x["contact"])),
        "west": int(bool(x["west"])),
        "den": int(ridge.old.hit(x, "den")),
        "cargo": int(bool(x["cargo"])),
        "hostage": int(x["delivered"]),
        "guideDead": int(x["guide"]["dead"]),
        "openCargo": int(goals[0][2] is None),
        "openHostage": int(goals[1][2] is None),
        "signedAt": x["cargo"] or "",
        "cut": x["cut"],
        "life": life,
        "stop": stop,
        "present": sum(p[0] > 0 for p in m["body"]),
        "delayed": sum(
            a[0] == 0 and b[0] > 0 for a, b in zip(m["body"], end["body"], strict=True)
        ),
        "where": "+".join(
            sorted(
                {
                    place
                    for (_, place), state in zip(m["people"], m["body"], strict=True)
                    if not state[1]
                }
            )
        ),
        "eliminated": int(death == 4),
        "street": loss.get("arrival", ""),
        "loanCp": loss.get("loanCp", ""),
        "robbers": len(loss.get("robbers", [])),
        "recovered": loss.get("ready", ""),
        "muster": (x.get("meeting") or {}).get("at", ""),
        "alone": (x.get("rendezvous") or {}).get("reached", ""),
        "warning": (x.get("recall") or {}).get("told", ""),
        "westClear": int(bool(x["west"] and x["west"]["done"])),
        "visits": len(x.get("westHistory", [])) + 1 if x["west"] else 0,
        "falls": len(falls),
        "hit": sum(len(a["people"]) for a in falls),
        "helpers": sum(a["kind"] in ("east-approach", "assist-approach") for a in logs),
        "aid": sum(a["kind"] == "aid" and a["passed"] for a in logs),
        "cover": len(helps),
        "hauls": sum(len(a["pairs"]) for a in helps),
        "shuttles": sum(bool(a.get("legs")) for a in helps),
        "gear": sum(len(a["equipment"]) for a in helps),
        "protected": sum(a["rejoined"] - a["at"] for a in helps),
        "granted": int(bool(review.get("approved"))),
        "receipt": proof,
    }


def inspect(root, folder, label, program, qs, meta):
    require(qs and label not in meta["blocks"], "empty or repeated inputs")
    verify_bundle(folder / "programs" / program, program)
    tag = label.split("/")[-1]
    stamp = load(root, tag + "-inputs")
    require(stamp == {"code": program, "questions": digest(qs)}, "foreign batch")
    rows = load(root, tag)
    require([x["q"] for x in rows] == qs, "changed query")
    meta["blocks"][label] = [len(rows), digest(rows), program, stamp["questions"]]
    return rows


def geometry(meta, label, where, code, rows):
    floor = evidence.floor(where, code)
    by = {m: {} for m in grid.MODES}
    for x in rows:
        q = x["q"]
        key = (
            *day.addr(x)[:2],
            q.get("d4", 0),
            q.get("face", 0),
            q.get("edgeRule", ""),
            q.get("extend", False),
            q.get("walkBack", ""),
            q.get("holdMissile", False),
        )
        require(key not in by[q["grid"]], "repeated geometry")
        by[q["grid"]][key] = x
    keys = sorted(set.union(*(set(a) for a in by.values())))
    meta["geometry"][label] = grid.choose(
        {m: {k: b.get(k) for k in keys} for m, b in by.items()},
        lambda mode, k, x: check.field(mode, floor, x),
    )


def different(x, y, mode):
    if mode == "offer":
        require(
            y["trace"][0] == x["trace"][0]
            and x["h6"] == y["h6"]
            and x["h6state"] == y["h6state"]
            and x["west"] == y["west"]
            and x["parley"] == "no-response",
            "foreseen terms",
        )
    if mode == "base":
        require(
            y["roomLog"] == x["roomLog"]
            and x["chiefState"] == y["chiefState"]
            and not y["delivered"],
            "rewritten upper battle",
        )
        if y.get("belowExit", {}).get("clear"):
            c = y["belowExit"]
            require(
                set(c["crew"]) <= set(c["base"])
                and c["at"] <= y["cut"]
                and not y["guide"]["rescuedAt"],
                "missing descent",
            )
            if y["parley"] == "returned-from-base":
                require(
                    y["legs"][-1]["to"] == "village"
                    and y["legs"][-1]["at"] >= c["at"] + 36 + 6000 + 14400
                    and any(
                        e["type"] == "cleared-side-passage"
                        and set(e["crew"]) == set(c["crew"])
                        for e in y["trace"]
                    ),
                    "free departure",
                )
    if mode == "shelter":
        require(
            (y.get("firstWest") or y.get("west")) == (x.get("firstWest") or x["west"]),
            "changed attempt",
        )
    if mode == "appointments":
        require(
            check.v.op(x) == check.v.op(y)
            and y["cargo"] == x["cargo"]
            and day.status(x) == day.status(y)
            and y.get("rendezvous"),
            "imagined contact",
        )


def bind(prior, work, folders):
    west, second, more = folders.values()
    return {
        "original": ridge.old.roads.anchor(prior),
        "west": ridge.bind(prior, west),
        "second": post.bind(prior, second.parent),
        "more": post.more_bind(more.parent),
        "loss": road.bind(prior, work / "loss"),
        "extra": follow.bind(folders, work / "follow"),
    }


def gather(home, prior, history, work, west, guard, finish):
    protocol = start.freeze(home, work / "starts")
    baseline = earlier.report.read("baseline")
    earlier.public()
    known = {row["receipt"] for row in baseline}
    fresh = start.choices(home, work / "starts")
    folders = follow.branches(work, west, guard)
    programs = bind(prior, work, folders)
    meta = {
        "blocks": {},
        "geometry": {},
        "protocol": protocol,
        "codes": programs,
        "probes": {k: digest(load(work / "starts", k)) for k in start.SIDES},
    }
    data = []
    for source in SCOPE:
        for tag, rows in ridge.groups(prior, history, work, source):
            label = source + "-" + tag
            k = tag.split("-")[-1]
            if source == "fresh":
                if tag.startswith("aid-"):
                    ordinary = rows
                    qs = [q for _, _, q in fresh[k]]
                    for (snapshot, _, q), x in zip(fresh[k], rows, strict=True):
                        require(
                            snapshot["won"]
                            == (x["road"]["finished"] and not x["road"].get("lost")),
                            "different road",
                        )
                        if not snapshot["won"]:
                            continue
                        before = day.mark(x, "before-choice")
                        direct = q["route"] == "deliver"
                        observed = snapshot["pre" if direct else "rested"]
                        require(
                            before["at"] - observed["at"]
                            in ((0, 6) if direct else (0,))
                            and all(
                                (body[0], body[2], body[3])
                                == (member["hp"], member["hd"], member["slots"])
                                for body, member in zip(
                                    before["body"], observed["members"], strict=True
                                )
                            ),
                            "different road resources",
                        )
                else:
                    qs = [q for x in ordinary for q in start.old.pool.complement(x)]
                code = programs["original"][tag]
                inspect(
                    work / "ordinary", prior / "pool", "control/" + tag, code, qs, meta
                )
                geometry(meta, "control/" + tag, prior / "pool", code, rows)
            byid = {day.addr(x): x for x in rows}
            require(len(byid) == len(rows), "duplicate parent")
            if tag.startswith("aid-"):
                free = {}
            basis = {}
            for x in rows:
                check.old.tail(x, "day", 0)
                row = facts(x, tag, source, "origin", None, None)
                if source == "old":
                    require(row["receipt"] in known, "changed earlier result")
                    known.remove(row["receipt"])
                addr = day.addr(x)
                if addr[-1]:
                    evidence.exact_join(free[addr[:-1]], x)
                else:
                    free[addr[:-1]] = x
                basis[addr] = row
                data.append(row)

            mains = {}

            def batch(
                name,
                qs,
                out,
                programs_at,
                code,
                method,
                parents=None,
                *,
                byid=byid,
                basis=basis,
                tag=tag,
                source=source,
                mains=mains,
            ):
                if not qs:
                    return []
                sample = inspect(out, programs_at, name, code, qs, meta)
                geometry(meta, name, programs_at, code, sample)
                for y in sample:
                    addr = day.addr(y)
                    q = y["q"]
                    old = byid[addr]
                    check.audit(y, old)
                    parent = (
                        parents[addr, q.get("face", 0)] if parents is not None else old
                    )
                    different(parent, y, method)
                    if method == "more":
                        original = mains[addr]
                        require(
                            y["first"] == original["first"], "rewritten first retreat"
                        )
                        evidence.exact_join(original, y)
                    if method == "pilot":
                        setting = next(
                            t for t in follow.EXPLORE if ridge.ask(old, t) == q
                        )
                    else:
                        setting = method
                    data.append(
                        facts(
                            y,
                            tag,
                            source,
                            setting,
                            basis[addr],
                            digest(parent)
                            if parents is not None
                            else basis[addr]["receipt"],
                        )
                    )
                return sample

            q = [x["q"] for x in rows if road.eligible(x)]
            if q:
                batch(
                    "loss/" + label,
                    q,
                    work / "loss",
                    work / "loss",
                    programs["loss"][tag],
                    "loss",
                )
            stages = {}
            for name, where in folders.items():
                if name == "west":
                    qs = [ridge.ask(x, "standard") for x in ridge.select(rows, False)]
                elif name == "second":
                    qs = post.calls(rows)
                else:
                    qs = post.extras(stages["second"])
                group = batch(
                    name + "/" + label, qs, where, where, programs[name].get(tag), name
                )
                if name == "second":
                    mains.update((day.addr(x), x) for x in group)
                stages[name] = group
                for t in follow.POLICIES if finish else ("shelter", "base"):
                    targets = [x for x in group if follow.triggered(x, t)]
                    parents = {(day.addr(x), x["q"].get("face", 0)): x for x in targets}
                    batch(
                        "extra/" + t + "-" + name + "-" + label,
                        [follow.question(x, t) for x in targets],
                        work / "follow",
                        work / "follow",
                        programs["extra"].get(name + "-" + tag),
                        t,
                        parents,
                    )
            if finish:
                batch(
                    "appointments/" + label,
                    [
                        dict(
                            ridge.ask(x, "standard"),
                            edge=24,
                            pursuit="relief",
                            assist=True,
                            report="relay",
                        )
                        for x in rows
                        if follow.missed(x)
                    ],
                    work / "appointments",
                    folders["second"],
                    programs["second"][tag],
                    "appointments",
                )
                if source == "old":
                    batch(
                        "pilot/" + tag,
                        follow.pilot(rows),
                        work / "pilot",
                        folders["west"],
                        programs["west"][tag],
                        "pilot",
                    )
            print("reconstructed", label, len(data), flush=True)
    require(not known, "missing historical record")
    return data, meta


if __name__ == "__main__":
    home, prior, history, work = (Path(t) for t in sys.argv[1:5])
    result = gather(
        home, prior, history, work, sys.argv[5], sys.argv[6], bool(int(sys.argv[7]))
    )
    print(Counter(t["method"] for t in result[0]), flush=True)
    require(not work.resolve().is_relative_to(ROOT.resolve()), "external target")
    record(work, sys.argv[8], result)
