"""Compare policies at the first differing decision, then follow both parties to the horizon."""

import gzip
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from . import grid_policy as grids
from . import mouth_proof as checks
from . import mouth_runs as run
from . import niche_ledger as old
from . import turn_road_review as review
from .chain_catalog import require
from .ritual_trials import record
from .validation import digest

TRACKS = ("follow", *run.CORE)
FIELDS = (
    "cargo",
    "hostage",
    "openHostage",
    "openCargo",
    "safe",
    "dead",
    "unknown",
    "selfSafe",
    "othersSafe",
    "score",
)
DATA = (
    "silent",
    "back",
    "help",
    "up",
    "newOrder",
    "quick",
    "afterClash",
    "afterHit",
    "afterLoss",
    "afterUnconscious",
    "sameSecond",
    "checkAfter",
    "answered",
    "peak",
    "sawDown",
    "heardBack",
    "receivedHelp",
    "missed",
    "lowered",
    "slow",
    "fell",
    "blocked",
    "blockedAgain",
    "madeWay",
    "passed",
    "slipped",
    "newlyFree",
    "readyAfter",
    "reversed",
    "opportunity",
    "protected",
    "fellWhileLeaving",
    "returner",
    "passage",
    "missedSlot",
    "leadDropped",
    "openAfter",
    "withoutReport",
    "slowHome",
    "unpaid",
    "waiting",
    "stalled",
    "reserved",
    "checkedBelow",
    "pressure",
)


def first(signals, label):
    return next((v for v in signals if v["type"] == label), None)


def derive(x, mode):
    z = checks.events(x) if mode != "follow" else []
    entry, post = checks.earlier.entry(x)
    lead = post["line"][0]
    labels = Counter(q["type"] for q in z)
    by = defaultdict(list)
    for e in z:
        by[e["type"]].append(e)
    spoke = by["word"]
    initial = spoke[0]["word"] if spoke else ""
    t = spoke[0] if spoke else None
    retreat = initial == "back"
    revision = spoke[1] if len(spoke) > 1 else None
    affected = lambda k: (
        retreat
        and checks.where(k) > checks.where(t)
        and (not revision or checks.where(k) < checks.where(revision))
    )
    hits = [u for u in by["strike"] if affected(u) and u["id"] == lead]
    changed = [u for u in hits if u["hit"]]
    combat = {checks.where(t): t for t in checks.room(x) if t["phase"] == "turn"}
    damage = sum(
        max(0, a[0] - b[0])
        for v in hits
        for i, a, b in combat[checks.where(v)]["changes"]
        if checks.PEOPLE[i] == lead
    )
    down = any(
        a[0] and not b[0]
        for v in hits
        for i, a, b in combat[checks.where(v)]["changes"]
        if checks.PEOPLE[i] == lead
    )
    leadDown = any(
        a[0] and not b[0]
        for ev in combat.values()
        for i, a, b in ev["changes"]
        if checks.PEOPLE[i] == lead
    )
    calls = [s for s in by["heard"] if s["word"] != "clash"]
    blocked = [u for u in by["blocked"] if u["id"] == lead]
    leave = next((u for u in by["descent"] if u["id"] == lead), None)
    vacated = False
    bypass = False
    if leave:
        occupants = {m["depth"] for m in leave["start"] if m["stage"] == "shaft"}
        bypass = any(v < leave["to"] for v in occupants)
        if blocked:
            prior = blocked[0]
            occupied = {v["depth"] for v in prior["start"] if v["stage"] == "shaft"}
            # Hold the actual later budget fixed and put back the earlier
            # queue. Did the previous occupants remove all legal endpoints?
            vacated = checks.clear(
                leave | {"start": prior["start"]}, mode, x["q"]["level"]
            )[0] == 0 and bool(occupied - occupants)
    end = x["chiefState"].get("exit")
    closed = any(row["type"] == "cleared-side-passage" for row in x["trace"])
    callSuccess = any(
        v["who"] == lead
        and v["word"] == "help"
        and any(s["heard"] for s in v["receipts"])
        for v in calls
    )
    responded = any(
        q["facts"]["message"] == "help" and q["answer"] == "up" for q in by["answer"]
    )
    # The recorded order at a shared second determines which message was in time.
    arrivals = [
        (s, m)
        for s, m in x["roomLog"]
        if m["action"] == "emerge" and m.get("room") == "h8"
    ]
    paidBefore = bool(x["cargo"] and x["cargo"] <= entry)
    charge = old.body(mode, "aid-main", x)
    require(not charge["hostage"] or not charge["openHostage"], "open receipt")
    needs = any(a["facts"]["expired"] and a["answer"] == "check" for a in by["answer"])
    stats = {
        "silent": mode != "follow" and not t,
        "back": retreat,
        "help": initial == "help",
        "up": initial == "up",
        "newOrder": bool(revision),
        "quick": bool(
            revision
            and revision["report"]["slow"]
            and any(
                e["id"] == lead
                and e["kind"] == "slow"
                and checks.where(e) == checks.where(revision)
                for e in by["descent"]
            )
        ),
        "afterClash": bool(hits),
        "afterHit": bool(changed),
        "afterLoss": damage,
        "afterUnconscious": down,
        "sameSecond": any(q["at"] == t["at"] for q in hits),
        "checkAfter": any(
            k["facts"]["message"] == "back" and k["facts"]["afterOrder"]
            for k in by["answer"]
        ),
        "answered": responded,
        "peak": bool(by["look"]),
        "sawDown": any(t["downed"] for t in by["look"]),
        "heardBack": sum(
            s["heard"] for c in calls if c["word"] == "back" for s in c["receipts"]
        ),
        "receivedHelp": callSuccess,
        "missed": any(not s["heard"] for c in calls for s in c["receipts"]),
        "lowered": any(e["id"] != lead for e in by["lower"]),
        "slow": any(e["kind"] == "slow" for e in by["descent"]),
        "fell": bool(by["landing"]),
        "blocked": bool(blocked),
        "blockedAgain": len(blocked) > 1,
        "madeWay": bool(leave and blocked),
        "passed": bypass,
        "slipped": bool(leave and leave["kind"] == "fall"),
        "newlyFree": vacated,
        "readyAfter": bool(vacated and leave["kind"] == "move"),
        "reversed": bool(by["rejoin"]),
        "opportunity": any(not w["ward"] for w in by["reaction-window"]),
        "protected": any(w["ward"] for w in by["reaction-window"]),
        "fellWhileLeaving": bool(by["stopped"]),
        "returner": bool(end),
        "passage": bool(end and closed),
        "missedSlot": needs,
        "leadDropped": leadDown,
        "openAfter": bool(end and x["parley"] != "returned-from-base"),
        "withoutReport": bool(not calls and arrivals),
        "slowHome": bool(
            end
            and any(
                m["type"] == "back-foot" and m["reason"] in ("slow", "ongoing")
                for m in x["trace"]
            )
        ),
        "unpaid": not paidBefore,
        "waiting": bool(labels["slow-wait"]),
        "stalled": bool(labels["vacated"]),
        "reserved": any(q["answer"] == "hold" for q in by["answer"]),
        "checkedBelow": any(q["answer"] == "check" for q in by["answer"]),
        "pressure": bool(
            any(
                q["answer"] == "up" and q["facts"]["message"] == "back"
                for q in by["answer"]
            )
        ),
    }
    return dict(
        lead=lead,
        entry=entry,
        issued=t["at"] if t else "",
        ord=t["ord"] if t else "",
        word=initial,
        warning=revision["at"] if revision else "",
        firstHarm=changed[0]["at"] if changed else "",
        exitAt=end["at"] if end else "",
        prior=paidBefore,
        attempt=leave["at"] if leave else "",
        kind=leave["kind"] if leave else "",
        attemptOrd=leave["ord"] if leave else "",
        firstContact=arrivals[0][0] if arrivals else "",
        archive=digest(x),
        **charge,
        **{k: int(stats[k]) for k in DATA},
    )


def pivot(a, b):
    log, other = checks.events(a), checks.events(b)
    n = next(
        (j for j, (x, y) in enumerate(zip(log, other, strict=False)) if x != y), None
    )
    if n is None:
        require(
            log == other and all(a[k] == b[k] for k in a if k != "q"),
            "drift without a changed response",
        )
        return {}
    x, y = log[n], other[n]
    require(
        x["type"] == y["type"] == "answer"
        and x | {"answer": "up"} == y
        and x["answer"] == "lower"
        and x["facts"]["message"] == "back"
        and x["facts"]["afterOrder"],
        "earlier divergence",
    )
    key = checks.where(x)

    def prefix(t):
        return [
            z for z in checks.room(t) if z["phase"] == "turn" and checks.where(z) < key
        ]

    require(prefix(a) == prefix(b), "unmatched earlier state")
    word = first(log, "word")
    hits = [
        v
        for v in log[:n]
        if v["type"] == "strike"
        and v["id"] == word["id"]
        and checks.where(v) > checks.where(word)
    ]
    require(hits, "no new attack")
    return {
        "receiver": x["id"],
        "decisionAt": x["at"],
        "decisionRound": x["rd"],
        "decisionOrder": x["ord"],
        "latest": hits[-1]["at"],
        "latestOrd": hits[-1]["ord"],
        "contactHit": int(any(v["hit"] for v in hits)),
        "same": int(any(t["at"] == word["at"] for t in hits)),
        "prefix": digest(log[:n]),
    }


def revision(old, now):
    # Before the first felt difficulty, changing the time of a signal
    # cannot change a check, the order, the caller or an ally's move.
    a, b = checks.events(old), checks.events(now)
    line = checks.earlier.entry(old)[1]["line"]
    i = next(
        (
            i
            for i, t in enumerate(a)
            if t["type"] == "descent" and t["id"] == line[0] and t["kind"] == "slow"
        ),
        None,
    )
    if i is None:
        require(
            all(old[k] == now[k] for k in old if k != "q"), "correction without trouble"
        )
        return False
    require(
        a[: i + 1] == b[: i + 1]
        and b[i + 1]["type"] == "word"
        and b[i + 1]["word"] == "help"
        and checks.where(b[i + 1]) == checks.where(a[i]),
        "correction changed its own cause",
    )
    return True


def physical(mode, item):
    if item is None:
        return
    floor, x = item
    old.prior.SCOUT.review.proof.field(mode, floor, x)
    if not x["q"].get("handcall"):
        return
    for t in checks.events(x):
        if t["type"] == "heard":
            grids.consistent(
                t["horizontal"]
                == checks.earlier.length(mode, checks.earlier.MOUTH, t["xy"]),
                "wrong mouth range",
            )
        if t["type"] in ("lower", "landing"):
            space = [p["depth"] for p in t["after"] if p["stage"] == "shaft"]
            grids.consistent(
                len(space) == len(set(space))
                and all(p in (5, 10, 15, 20, 25) for p in space),
                "shaft overlap",
            )


def inspect(source, oldroot, work, partial=False):
    registered = run.base.prior.selected()
    probes = old.recover(source)
    samples = []
    records = []
    logs = []
    pivots = []
    coverage = defaultdict(dict)
    index = {}
    codes = Counter()
    for group, k, orig, prog in run.packages(oldroot, work):
        loc = run.filename(work, group, prog, k)
        if partial and not loc.is_file():
            continue
        a = registered[k]
        side = a["side"]
        key = run.STUDIES[group]
        if prog.name not in index:
            index[prog.name] = review.previous.book.evidence.floor(work, prog.name)
        floor = index[prog.name]
        raw = json.loads(gzip.decompress(loc.read_bytes()))
        require(set(raw) == set(run.CORE), "incomplete policy")
        sample = {
            "study": key,
            "group": group,
            "leaf": k,
            "level": a["level"],
            "grid": a["grid"],
            "side": side,
            "seed": a["seed"],
            "face": a["face"],
        }
        stamps = []
        for mode, x in [("follow", orig), *raw.items()]:
            if mode != "follow":
                checks.validate(orig, x, mode)
                old.prior.SCOUT.review.proof.verify(
                    x, probes[old.prior.SCOUT.review.book.v.address(orig), side], side
                )
                logs.append(
                    sample
                    | {
                        "mode": mode,
                        "turns": json.dumps(
                            [
                                [
                                    v["rd"],
                                    v["ord"],
                                    v["at"],
                                    v["seat"],
                                    v["actions"],
                                    [
                                        [seat, before[0], after[0]]
                                        for seat, before, after in v["changes"]
                                        if before[0] != after[0]
                                    ],
                                ]
                                for v in checks.room(x)
                                if v["phase"] == "turn"
                            ],
                            separators=(",", ":"),
                        ),
                        "return": json.dumps(
                            [
                                t
                                for t in x["trace"]
                                if t["type"]
                                in (
                                    "break-contact",
                                    "back-foot",
                                    "cleared-side-passage",
                                )
                            ],
                            separators=(",", ":"),
                        ),
                        "trace": json.dumps(
                            checks.events(x), ensure_ascii=False, separators=(",", ":")
                        ),
                    }
                )
            physicalKey = (key, int(a["level"]), a["side"], a["seed"], a["face"], mode)
            require(physicalKey not in coverage[a["grid"]], "duplicate physical path")
            coverage[a["grid"]][physicalKey] = floor, x
            row = derive(x, mode)
            stamps.append(row["archive"])
            records.append(sample | {"mode": mode} | row)
        revision(raw["listen"], raw["correct"])
        revision(raw["noise"], raw["react"])
        point = pivot(raw["listen"], raw["noise"])
        if point:
            pivots.append(sample | point)
        codes[prog.name] += 1
        samples.append(sample | {"version": prog.name, "stamp": digest(stamps)})
    keys = set().union(*(d.keys() for d in coverage.values()))
    ruler = grids.choose(
        {g: {k: coverage[g].get(k) for k in keys} for g in grids.MODES},
        lambda g, k, v: physical(g, v),
    )
    return {
        "cases": samples,
        "records": records,
        "messages": logs,
        "decisions": pivots,
        "ruler": ruler,
        "versions": dict(codes),
    }


if __name__ == "__main__":
    source, priorRoot, work = map(Path, sys.argv[1:4])
    output = inspect(source, priorRoot, work, "partial" in sys.argv)
    name = "partial" if "partial" in sys.argv else "verified"
    record(work, name, output)
    print(output["ruler"], len(output["cases"]), len(output["decisions"]))
