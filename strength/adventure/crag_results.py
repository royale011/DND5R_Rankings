"""Keep every unresolved result and replayed action cost separate from real deliveries."""

import csv
import gzip
import json
import sys
import tempfile
from collections import Counter
from pathlib import Path

from strength.storage import ROOT

from . import crag_audit as checks
from . import crag_records, grid_policy
from . import crag_runs as sim
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import sha
from .ritual_trials import load
from .validation import digest, verify_bundle

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/crag-20261220"
PREVIOUS = PUBLIC.parent / "bell-20261220/negotiation.csv"
M = grid_policy.MODES
KEYS = ("level", "seed", "grid")
TOTALS = [
    "answered",
    "eligible",
    "prior",
    "accepted",
    "repeat",
    "terms",
    "rest",
    "loan",
    "climbFail",
    "h7",
    "warned",
    "h8",
    "mouth",
    "escaped",
    "proof",
    "returned",
    "paid",
    "delivered",
    "recovered",
    "overall",
    "previous",
    "same",
    "onlyEarly",
    "unknownEarly",
    "onlyOld",
    "unresolved",
    "hostageLost",
    "noSurvivor",
    "liveOpen",
    "oldStopped",
    "savedFromStop",
    "stoppedInstead",
    "dead",
    "deathInDelivery",
    "deadAfterOffer",
    "arrows",
    "slots",
]


def base():
    return {
        str(f.relative_to(ROOT)): sha(f.read_bytes())
        for f in [PREVIOUS, *sorted(HERE.glob("crag_*.*"))]
        if f.is_file()
    }


def read(path):
    with (
        gzip.open(path, "rt", encoding="utf-8-sig")
        if path.suffix == ".gz"
        else path.open(encoding="utf-8-sig")
    ) as f:
        return list(csv.DictReader(f))


def identifier(q):
    return tuple(q[k] for k in KEYS)


def admitted(x):
    return next((v for v in x["log"] if v["type"] == "reconsider"), None)


def describe(label, x, o, eligible):
    q = x["q"]
    post = q["post"]
    tags = Counter(v["type"] for v in x["log"])
    late = admitted(x)
    signs = late["signs"] if late else {}
    heard = bool(late and late["approved"])
    success = x["reason"] == "delivered"
    wins = o["a"]["guide"] is True
    unknown = o["a"]["unknown"]
    # Keep the source scorer untouched. A still-open cell can nevertheless
    # lack a living hostage or any surviving party member at the horizon.
    old_stop = unknown and (o["a"]["hostageDead"] or all(p[1] for p in o["a"]["final"]))
    unresolved = x["goals"][1] is None
    gone = unresolved and x["guide"]["dead"]
    lost = unresolved and not gone and all(p[2] for p in x["remaining"])
    moves = [m for m in x["moves"] if m[2] == "travel-party" and m[-1] == "village" and "guide" in m[3]]
    reply = o["b"]["answerState"] or []
    return {
        "group": label,
        **{k: q[k] for k in KEYS},
        "part": "a" if q["seed"] < 113000000 else "b",
        "reason": x["reason"],
        "answered": int(x["answered"]),
        "eligible": int(eligible),
        "prior": int(eligible and x["answered"]),
        "accepted": int(heard),
        "repeat": int(heard and x["answered"]),
        "terms": tags["terms"],
        "rest": tags["short-rest"],
        "loan": tags["loan-draught"],
        "climbFail": int(x["reason"] == "shaft-open"),
        **{k: sum(v["type"] == "contact" and v["room"] == k for v in x["log"]) for k in ("h7", "h8")},
        "warned": tags["warning"],
        "mouth": int(x["reason"] == "mouth-open"),
        "escaped": int(x["reason"] == "chief-escaped"),
        "proof": tags["evidence"],
        "returned": tags["presented"],
        "paid": int(x["log"][-1]["access"]),
        "delivered": int(success),
        "recovered": int(post and success and x["answered"]),
        "overall": int(x["delivered"]),
        "previous": int(wins),
        "same": int(wins and x["delivered"]),
        "onlyEarly": int(not post and success and not wins),
        "unknownEarly": int(not post and success and unknown),
        "onlyOld": int(wins and not x["delivered"]),
        "unresolved": int(unresolved),
        "hostageLost": int(gone),
        "noSurvivor": int(lost),
        "liveOpen": int(unresolved and not (gone or lost)),
        "oldStopped": int(old_stop),
        "savedFromStop": int(not post and success and old_stop),
        "stoppedInstead": int(wins and (gone or lost)),
        "dead": sum(v[2] for v in x["remaining"]),
        "deathInDelivery": int(success and any(t[2] for t in x["remaining"])),
        "deadAfterOffer": (sum(t[2] for t in x["remaining"]) - sum(t[1] for t in x["start"]))
        if tags["terms"]
        else 0,
        "arrows": x["log"][0]["stock"]["arrows"] - x["log"][-1]["stock"]["arrows"],
        "slots": sum(v[3] > 0 for v in x["pays"]),
        "activeAtReply": sum(hp > 0 for hp, *_ in reply),
        "seen": signs.get("seenLosses"),
        "standing": signs.get("standing"),
        "aboveHalf": signs.get("recovered"),
        "when": x["asked"],
        "began": x["began"],
        "decision": late and late["time"],
        "arrived": moves[-1][0] if moves else None,
        "oldOpen": int(unknown),
        "result": {True: "yes", False: "no", None: "open"}[x["goals"][1]],
        "witness": digest(x),
    }


def price(x, y, tag, price):
    p = x["log"]
    n = next(i + 1 for i, v in enumerate(p) if v["type"] == "presented")
    t = p[n - 1]["time"]
    require(
        p[:n] == y["log"][:n]
        and x["pays"] == y["pays"]
        and all([r for r in x[k] if r[0] <= t] == [r for r in y[k] if r[0] <= t] for k in ("moves", "steps")),
        "different battle before payment",
    )
    r = y["log"][n]
    require(r["type"] in ("promise", "ransom"), "price absent")
    return {
        "group": tag,
        "price": price,
        **{k: y["q"][k] for k in KEYS},
        "offered": int(r["type"] == "ransom"),
        "test": int(bool(r.get("attempt"))),
        "agreed": int(r.get("accepted", True)),
        "delivered": int(y["reason"] == "delivered"),
        "paid": r.get("coins", 0) + 4000 * int(r.get("statue", False)),
        "witness": digest(y),
    }


def compare(found):
    grid = []
    summary = []
    tactics = []
    checks = []
    for tag, group in found.items():
        for level in (1, 2):
            block = [r for r in group.values() if r["level"] == level]
            a, b = ([r for r in block if r["grid"] == mode] for mode in M)
            require([r["seed"] for r in a] == [r["seed"] for r in b] and len(a) == 96, "unmatched cases")
            grid.append(
                {
                    "group": tag,
                    "level": level,
                    "n": len(a),
                    "square": sum(r["delivered"] for r in a),
                    "alternating": sum(r["delivered"] for r in b),
                    "both": sum(s["delivered"] and t["delivered"] for s, t in zip(a, b, strict=True)),
                }
            )
            for mode, rows in zip(M, [a, b], strict=True):
                for part in ("all", "a", "b"):
                    sel = rows if part == "all" else [r for r in rows if r["part"] == part]
                    info = {"group": tag, "level": level, "grid": mode, "part": part, "n": len(sel)}
                    summary.append({**info, **{k: sum(r[k] for r in sel) for k in TOTALS}})
                    if tag in ("line", "stairs", "file", "together", "line-scout", "line-alarm"):
                        # Same choice checkpoint, never pick on a finished branch.
                        for plan in ("refuse", "all", "hurt", "ready"):
                            judged = [(r, select(plan, r["activeAtReply"])) for r in sel]
                            tactics.append(
                                {
                                    **info,
                                    "plan": plan,
                                    "hear": sum(t for _, t in judged),
                                    "delivered": sum(
                                        r["delivered"] if t else r["previous"] for r, t in judged
                                    ),
                                    "open": sum(r["unresolved"] if t else r["oldOpen"] for r, t in judged),
                                    "liveOpen": sum(
                                        r["liveOpen"] if t else r["oldOpen"] - r["oldStopped"]
                                        for r, t in judged
                                    ),
                                }
                            )
    for tag in ("line-retry", "prisoners"):
        strict, broad = ("line-strict", "line-open") if tag == "line-retry" else ("screen", "all")
        for key, medium in found[tag].items():
            a, b = found[strict][key], found[broad][key]
            require(
                a["accepted"] <= medium["accepted"] <= b["accepted"] == medium["eligible"], "reversed gate"
            )
            for k in ("prior", "seen", "standing", "aboveHalf", "decision"):
                require(a[k] == medium[k] == b[k], "changed visible evidence")
            for r in (a, medium):
                if r["accepted"]:
                    require(
                        r["delivered"] == b["delivered"]
                        and r["reason"] == b["reason"]
                        and r["arrived"] == b["arrived"],
                        "changed task",
                    )
            if medium["eligible"]:
                checks.append(
                    {
                        **{
                            k: medium[k]
                            for k in ("group", *KEYS, "prior", "seen", "standing", "aboveHalf", "decision")
                        },
                        "strict": a["accepted"],
                        "usual": medium["accepted"],
                        "open": b["accepted"],
                        "ifAccepted": b["delivered"],
                        "why": b["reason"],
                    }
                )
    return grid, summary, tactics, checks


def select(plan, standing):
    require(plan in ("refuse", "all", "hurt", "ready") and 0 <= standing <= 4, "unknown decision")
    return bool(
        standing
        and (plan == "all" or (plan == "hurt" and standing <= 2) or (plan == "ready" and standing >= 3))
    )


def tables(detail):
    result = []
    for tag in sim.PRICE_ARMS:
        for mode in M:
            for level in (1, 2):
                for p in ["statue", *sim.PRICES]:
                    chosen = [
                        r
                        for r in detail
                        if r["group"] == tag and r["level"] == level and r["grid"] == mode and r["price"] == p
                    ]
                    result.append(
                        {
                            "group": tag,
                            "grid": mode,
                            "level": level,
                            "price": p,
                            "n": len(chosen),
                            **{k: sum(r[k] for r in chosen) for k in ("test", "agreed", "delivered", "paid")},
                        }
                    )
    return result


def approach(work):
    """Only match a warning comparison if all preparation before H8 is identical."""
    result = []
    straight = load(work, "line")
    warned = load(work, "line-alarm")
    for x, y in zip(straight, warned, strict=True):
        require(dict(x["q"], alert=True) == y["q"], "changed approach")

        def onset(row):
            stop = next((j for j, ev in enumerate(row["log"]) if ev["type"] == "contact"), None)
            return None if stop is None else row["log"][: stop + 1]

        path = onset(x)
        require(path == onset(y), "preparation depended on future warning")
        if not path:
            continue
        group = [v for v in path if v["type"] == "shaft" and v["direction"] == "up"]
        m = next(i for i, v in enumerate(group) if v["result"] != "fall")
        delay = group[m + 1 :]
        end = path[-1]["time"]
        first = next(t["time"] for t in path if t["type"] == "shaft-elapsed")
        slow = sum(t["result"] == "slow" for t in delay)
        falls = sum(t["result"] == "fall" for t in delay)
        result.append(
            {
                **{k: x["q"][k] for k in KEYS},
                "first": group[m]["who"],
                "secondsToContact": end - first,
                "slow": slow,
                "falls": falls,
                "quiet": int(x["delivered"]),
                "warned": int(y["delivered"]),
                "pair": digest(path),
            }
        )
    return result


def example(work):
    rows = load(work, "line-retry")
    history = []
    for x in rows:
        if not x["delivered"] or x["reason"] != "delivered":
            continue
        head = {k: x["q"][k] for k in KEYS}

        def note(t, name, who="", value="", data=head):
            history.append({**data, "time": t, "event": name, "actor": who, "detail": value})

        if x["answered"]:
            note(x["asked"], "refusal")
        for e in x["log"]:
            k = e["type"]
            if "group" in e:
                if k == "short-rest":
                    note(e["then"], "before-rest", value=" ".join(str(a[0]) for a in e["before"]))
                note(e["time"], k, value=" ".join("dead" if a[1] else str(a[0]) for a in e["group"]))
            elif k in ("evidence", "chest", "presented", "ransom", "ignite", "drink", "terms"):
                note(
                    e["time"],
                    k,
                    e.get("who", e.get("holder", e.get("id", e.get("speaker", "")))),
                    (e["target"] + " +" + str(e["restored"]))
                    if k == "drink"
                    else "jade"
                    if e.get("statue")
                    else "",
                )
        for at, verb, task, people, _, dest in x["moves"]:
            if verb == "completion" and task == "travel-party" and dest == "village":
                note(at, "village", value=" ".join(people))
        for t, who, spell, level, _ in x["pays"]:
            if level:
                note(t, spell, who, level)
    return sorted(history, key=lambda t: (t["level"], t["seed"], t["grid"], t["time"]))


def build(source, work, out):
    require(
        all(not p.resolve().is_relative_to(ROOT.resolve()) for p in (source, work, out)),
        "external replay folders only",
    )
    require(
        crag_records.reviewed() == json.loads((HERE / "crag_sources.json").read_bytes()), "changed sources"
    )
    parent = load(work, "parent")
    verify_bundle(work / "code/chapters" / parent, parent)
    previous_bundle = load(source, "1A")["program"]
    original = source / "ambush" / previous_bundle
    verify_bundle(original, previous_bundle)
    with tempfile.TemporaryDirectory(dir=work) as scratch:
        rebuilt = sim.crag_edition.edition(Path(scratch), original)
        require(rebuilt.name == parent, "unmatched runtime or inputs")
    prior = load(source, "hostage")
    previous = read(PREVIOUS)
    require(len(prior) == len(previous) == 192, "size")
    anchors = {}
    for p, d, q in zip(prior, previous, sim.field_window.cases("1A"), strict=True):
        require(
            d["witness"] == digest(p)
            and p["q"] == q
            and int(d["seed"]) == q["seed"]
            and int(d["level"]) == q["level"],
            "different parent",
        )
        anchors[q["level"], q["seed"]] = (p, d["available"] == "1")
    require(len(anchors) == 192, "duplicate")
    meta = {
        "basis": base(),
        "program": parent,
        "inherited": previous_bundle,
        "anchors": digest(prior),
        "rankEligible": False,
        "paired": 192,
        "native": 0,
        "cost": 0,
        "samples": 0,
        "hashes": {},
        "geometry": {},
    }
    found = {}
    details = []
    for tag in sim.VARIANTS:
        rows = load(work, tag)
        require([x["q"] for x in rows] == sim.cases(tag), "cases")
        meta["samples"] += len(rows)
        meta["hashes"][tag] = digest(rows)
        both = {m: {} for m in M}
        group = found[tag] = {}
        for x in rows:
            k = identifier(x["q"])
            o, available = anchors[k[:2]]
            meta["native"] += checks.audit(x, o, available)
            group[k] = describe(tag, x, o, available)
            both[k[-1]][k[:2]] = x
        meta["geometry"][tag] = grid_policy.choose(both, checks.spatial)
        if tag in sim.PRICE_ARMS:
            name = "cost-" + tag
            alt = load(work, name)
            require([x["q"] for x in alt] == sim.pricing(rows), "incomplete prices")
            meta["hashes"][name] = digest(alt)
            meta["cost"] += len(alt)
            seq = iter(alt)
            for x in rows:
                if not group[identifier(x["q"])]["returned"]:
                    continue
                details.append(price(x, x, tag, "statue"))
                for test in sim.PRICES:
                    y = next(seq)
                    checks.audit(y, *anchors[identifier(y["q"])[:2]])
                    details.append(price(x, y, tag, test))
        print(tag, flush=True)
    meta["primary"] = M[int(any(z["primary"] == M[1] for z in meta["geometry"].values()))]
    grid, summary, tactics, checks_by_case = compare(found)
    runs = [r for g in found.values() for r in g.values()]
    out.mkdir()
    meta["files"] = [
        save(out, "runs", runs, compress=True),
        save(out, "summary", summary),
        save(out, "grids", grid),
        save(out, "choices", tactics),
        save(out, "approach", approach(work)),
        save(out, "late", example(work)),
        save(out, "offers", checks_by_case),
        save(out, "prices", tables(details)),
        save(out, "receipts", details, compress=True),
    ]
    (out / "audit.json").write_text(json.dumps(meta, ensure_ascii=False, sort_keys=True, indent=2) + "\n")
    public(out)


def public(folder=PUBLIC):
    data = json.loads((folder / "audit.json").read_bytes())
    require(
        data["basis"] == base()
        and not data["rankEligible"]
        and data["paired"] == 192
        and data["samples"] == len(sim.VARIANTS) * 384
        and data["primary"] in M,
        "stale work or promotion",
    )
    require(
        set(data["hashes"]) == set(sim.VARIANTS) | {"cost-" + k for k in sim.PRICE_ARMS}
        and data["geometry"].keys() == sim.VARIANTS.keys(),
        "unexpected arms",
    )
    expected = {
        "runs.csv.gz",
        "approach.csv",
        "late.csv",
        "summary.csv",
        "grids.csv",
        "prices.csv",
        "offers.csv",
        "receipts.csv.gz",
        "choices.csv",
    }
    require(
        {a[0] for a in data["files"]} == expected and len(data["files"]) == len(expected), "invalid manifest"
    )
    for f, n, h in data["files"]:
        path = folder / f
        require(sha(path.read_bytes()) == h and len(read(path)) == n, "bad file " + f)
    return data


if __name__ == "__main__":
    build(*(Path(p) for p in sys.argv[1:]))
