"""Separate actual custody and survival from the time for which a route is proved."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from . import aftermath_evidence as old
from . import aftermath_scores as crew
from . import draw_report as archive
from . import grid_policy as grid
from . import receipt_audit as audit
from . import receipt_trials as study
from .aftermath_trials import load
from .decision_trials import table
from .field_profiles import require
from .frontier_crown import validate
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

PUBLIC = study.parent.original.PUBLIC / "receipt-20261215"


def raw(root):
    src = root / "trials"
    label = study.label()
    seals = json.loads((src / "complete.json").read_bytes())
    require(
        digest(label) == seals["label"]
        and (src / "plan.json").read_bytes() == encode(label)
        and all((src / k).read_bytes() == v for k, v in study.scripts().items()),
        "different protocol",
    )
    versions = json.loads((src / "actors.json").read_bytes())
    for *_, v in versions:
        verify_bundle(root / "bases/icecrown_finish" / v, v)
    rows = []
    for q, pin in zip(study.schedule(), seals["records"], strict=True):
        x = load(src / (digest(q) + ".json.gz"))
        require(digest(x) == pin, "changed transcript")
        rows.append(x)
    # This legacy dispatcher selects its variable-terrain leg format by
    # name. Only geometry is condensed here. The incoming jobs, rosters,
    # sources, archive and scoring contract throughout are all 4A.
    return versions, old.condense("2A", rows), rows


def paired(versions, hist, rows):
    books = {tuple(k): v for *k, v in versions}
    require(
        len(versions) == len(books) == 12
        and set(books) == {study.key(q) for q in study.schedule()},
        "bad programmes",
    )
    batches = {m: {} for m in grid.MODES}
    for q, x in zip(study.schedule(), rows, strict=True):
        validate(q, x, books[study.key(q)])
        r = x["observation"]
        archive.verify_words(q, "separate", r["words"])
        k = q["study"], q["seed"], q["control"]
        group = batches[q["mode"]]
        if q["duty"] != "fixed":
            parent = group[*k, "fixed"]
            require(
                all(r[f] == parent[f] for f in ("begin", "openingHash")),
                "changed pre-rescue state",
            )

            def prefix(record):
                events = record["events"]
                return events[
                    : next(
                        (i for i, e in enumerate(events) if e["kind"] == "assignment"),
                        len(events),
                    )
                ]

            require(
                q["duty"] == "walls" or prefix(r) == prefix(parent), "premature choice"
            )
        require((*k, q["duty"]) not in group, "duplicate")
        group[*k, q["duty"]] = {**r, "request": q}
    return grid.choose(
        {m: {**p, ("coverage",): (hist[m], p)} for m, p in batches.items()},
        audit.inspect,
    )


def credit(at, *, through, deadline=None, inclusive=False):
    """Session deadlines default to strict 'before'. Observation includes its last tick."""
    require(
        all(t is None or type(t) is int and t >= 0 for t in (at, through, deadline))
        and through is not None
        and type(inclusive) is bool,
        "invalid clock",
    )
    if at is None or at > through:
        return 0
    return 10 * int(deadline is None or at < deadline or inclusive and at == deadline)


def result(q, r, v=None, *, deadline=None, inclusive=False):
    # Only consume records audited above. An unobserved future is not a
    # handoff. A late actual payment, death or recovery cannot be unwound.
    require(v is None or v in r["watches"], "watch from another route")
    if v is None and r["watches"]:
        v = r["watches"][0]
        require(v["condition"] == "field", "missing actual observation")
    codes, state, _ = crew.observation(q, r)
    received = state["delivered"]
    time = None
    recipient = None
    if received:
        e = next(
            e
            for e in reversed(r["events"])
            if e["kind"] in ("crystal-gift", "crystal-handoff")
        )
        time = e["at"]
        recipient = e["to"]
    if v and v["outcome"] == "received":
        require(not received, "duplicate credit")
        time = v["end"]
        recipient = v["recipient"]
    if q["control"] and recipient == "Cleric":
        recipient = "Ref"
    end = v["end"] if v else r["now"]
    item = credit(
        time,
        through=min(end, v["limit"]) if v else end,
        deadline=deadline,
        inclusive=inclusive,
    )
    clear = state["fieldClear"]
    free = state["dragonAliveFree"]
    require(not item or clear and free, "unearned credit")
    extra = [e for e in v["journal"] if e["kind"] == "recall"] if v else []
    alive = 4 - sum(int(m[2]) for m in v["team"]) if v else 4 - state["dead"]
    # The party is never promised a quiet interval. Area security beyond the
    # observation is unknown, even with an ally present. No free resurrection.
    if v is not None:
        require(
            not received
            and clear
            and free
            and v["start"] == r["now"]
            and v["limit"] == v["start"] + audit.LIMITS[v["condition"]]
            and v["start"] <= end <= v["limit"],
            "unverified observation",
        )
    if time is not None:
        source = v if v else r
        keeper = v["recipient"] if v else e["to"]
        require(
            keeper in source["witnesses"]
            and (
                v is None
                or v["custody"] == [keeper] * 4
                and v["journal"][-1]["kind"] == "receive"
                and v["journal"][-1]["at"] == time
            ),
            "unproved receiver",
        )
    # Unknown enemy decisions or an interruption do not prove a negative.
    # These are conservative ceilings, NOT playable extra paths.
    task = 45 * int(clear) * (1 + int(free)) + item
    pending = bool(alive and not clear)
    waiting = bool(
        v
        and v["outcome"] in ("unobserved", "blocked", "blocked-recall")
        and (deadline is None or end < deadline)
    )
    can_still_receive = deadline is None or end < deadline
    ceiling = 90 + 10 * int(can_still_receive) if pending else task + 10 * int(waiting)
    require(task <= ceiling <= 100, "invalid local bounds")
    # All four returned to safety outside this room remains a separate question.
    return {
        "dragon": 45 * int(free and clear),
        "threat": 45 * int(clear),
        "item": item,
        "task": task,
        "taskHigh": ceiling,
        "openField": int(pending),
        "itemHigh": 10 if waiting or (pending and can_still_receive) else item,
        "allLocalHigh": int(alive == 4),
        "secure": alive if v else state["secure"],
        "at": time,
        "recipient": recipient,
        "end": end,
        "delay": end - r["now"],
        "crewAtField": codes,
        "alive": alive,
        "allLocal": int(state["partySafe"] if not v else alive == 4),
        "positive": (
            sum(m[1] > 0 for m in v["team"]) if v else sum(m[2] > 0 for m in r["end"])
        ),
        "paidSlots": sum(p[5] > 0 for p in r["paid"])
        + sum(e["route"] == "wish" for e in extra),
        "extraSpells": "|".join(e["spell"] for e in extra),
        "interventions": sum(e["route"] == "intervention" for e in extra),
        "status": v["outcome"] if v else r["stop"],
    }


def csv(rows):
    fields = list(rows[0])
    return table([fields, *[[r[f] for f in fields] for r in rows]])


def reports(rows, decision):
    earlier = {}
    for tag in study.parent.SOURCES:
        for x in study.parent.records(tag):
            earlier[tag, x.get("grid", x.get("mode")), int(x["seed"]), x["seat"]] = int(
                x["received"]
            )
    groups = defaultdict(Counter)
    pairs = {}
    detail = []
    ends = []
    for x in rows:
        q, r = x["input"], x["observation"]
        m = q["mode"]
        if m in decision["quarantined"]:
            continue
        tag, duty, seed = q["study"], q["duty"], q["seed"]
        seat = "Ref" if q["control"] else "Cleric"
        dims = {"panel": tag, "grid": m, "seed": seed, "seat": seat, "duty": duty}
        by = {v["condition"]: v for v in r["watches"] if v["policy"] == q["watch"]}
        for v in r["watches"]:
            ends.append(
                dict(
                    **dims,
                    watch=v["policy"],
                    condition=v["condition"],
                    crossing=int(v["crossing"]),
                    start=r["now"],
                    **result(q, r, v),
                )
            )
        for name in audit.LIMITS:
            score = result(q, r, by.get(name))
            if name == "field":
                detail.append(
                    dict(**dims, previous=earlier.get((tag, m, seed, seat)), **score)
                )
            k = tag, m, duty, name
            g = groups[*k, seat]
            g.update(
                n=1,
                delivered=int(score["item"] > 0),
                delayed=int(bool(score["delay"] and score["item"])),
                unresolvedWatch=int(score["status"] == "unobserved"),
                reassigned=int(score["item"] and score["recipient"] != audit.c.NEXT),
                task=score["task"],
                taskHigh=score["taskHigh"],
                openField=score["openField"],
                secure=score["secure"],
                localHigh=score["allLocalHigh"],
                local=score["allLocal"],
                alive=score["alive"],
                paidSlots=score["paidSlots"],
                seconds=score["end"],
            )
            pairs[*k, seed, seat] = score
    by_group = []
    for (tag, m, duty, name, seat), totals in sorted(groups.items()):
        require(totals["n"] == 128, "lost denominator")
        by_group.append(
            dict(panel=tag, grid=m, duty=duty, condition=name, seat=seat, **totals)
        )
    diffs = defaultdict(Counter)
    for (tag, m, duty, name, seed, seat), s in pairs.items():
        if seat == "Ref":
            continue
        ref = pairs[tag, m, duty, name, seed, "Ref"]
        actual = s["task"] - ref["task"]
        base = (
            pairs[tag, m, "fixed", name, seed, "Cleric"]["task"]
            - pairs[tag, m, "fixed", name, seed, "Ref"]["task"]
        )
        diffs[tag, m, duty, name].update(
            n=1,
            witnessedNet=actual,
            taskNetLow=s["task"] - ref["taskHigh"],
            taskNetHigh=s["taskHigh"] - ref["task"],
            itemNetLow=s["item"] - ref["itemHigh"],
            itemNetHigh=s["itemHigh"] - ref["item"],
            localNetLow=s["allLocal"] - ref["allLocalHigh"],
            localNetHigh=s["allLocalHigh"] - ref["allLocal"],
            livingNetLow=s["secure"] - ref["alive"],
            livingNetHigh=s["alive"] - ref["secure"],
            itemNet=s["item"] - ref["item"],
            localNet=s["allLocal"] - ref["allLocal"],
            livingNet=s["alive"] - ref["alive"],
            aboveFixed=int(actual > base),
            belowFixed=int(actual < base),
        )
    net = [
        dict(panel=tag, grid=m, duty=duty, condition=name, **stats)
        for (tag, m, duty, name), stats in sorted(diffs.items())
    ]
    return {
        "cases.csv": csv(detail),
        "watches.csv": csv(ends),
        "groups.csv": csv(by_group),
        "paired.csv": csv(net),
    }


def render(versions, hist, rows):
    decision = paired(versions, hist, rows)
    data = {
        **archive.pack("4A", versions, hist, rows),
        "plan.json": encode(study.label()),
        **reports(rows, decision),
    }
    result = {
        "rankEligible": False,
        "runs": len(rows),
        "continued": sum(bool(x["observation"]["watches"]) for x in rows),
        "watches": sum(len(x["observation"]["watches"]) for x in rows),
        "grid": decision,
        "files": {n: sha(b) for n, b in data.items()},
        "checks": {
            n: sha((HERE / n).read_bytes())
            for n in ("receipt_audit.py", "receipt_report.py")
        },
    }
    data["summary.json"] = encode(result)
    return data


def verify(source=PUBLIC):
    data = render(*archive.restore(source, "4A"))
    require(
        set(data) == {p.name for p in source.iterdir()}
        and all((source / k).read_bytes() == b for k, b in data.items()),
        "receipt changed",
    )
    return json.loads(data["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", nargs=2, type=Path)
    p.add_argument("--verify", type=Path, default=PUBLIC)
    a = p.parse_args()
    if a.generate:
        work, out = a.generate
        require(
            not out.exists() and not out.resolve().is_relative_to(ROOT),
            "fresh output directory required",
        )
        data = render(*raw(work))
        for k, b in data.items():
            write(out / k, b)
        value = json.loads(data["summary.json"])
    else:
        value = verify(a.verify)
    print(value["runs"], value["continued"], value["watches"], value["grid"])
