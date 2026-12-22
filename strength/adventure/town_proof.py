"""Reduce independently verified 1A ledger events. Only the pre-registered 512 pairs enter."""

import sys
from pathlib import Path

from . import grid_policy as grid
from . import return_records as base
from . import return_report as prior
from . import town_bend as camp
from . import town_later as later
from . import town_ledger as audit
from . import town_loss as market
from . import town_memory as study
from .chain_catalog import require
from .ritual_trials import load, record
from .validation import digest

town = camp.town
SOURCES = ("together", "later", "resupply")
BENDS = {"together": "bend0", "resupply": "bendAfter"}
people = audit.crew


def identity(x):
    q = x["q"]
    return (q["level"], q["seed"], q["grid"], q.get("refit", {}).get("arm", ""))


def place(tag):
    return "full" if tag.endswith("main") else "ref"


def gear_key(x):
    return x["q"].get("refit", {}).get("arm", "")


def geometry(rows, meta, k, where, code):
    floor = base.evidence.floor(where, code)
    by = {m: {} for m in grid.MODES}
    for x in rows:
        l, s, g, a = identity(x)
        ident = l, s, a, x["q"].get("d4", 0), x["q"].get("face", 0)
        require(ident not in by[g], "same face twice")
        by[g][ident] = x
    keys = sorted(set.union(*(set(t) for t in by.values())))
    meta["geometry"][k] = grid.choose(
        {mode: {j: c.get(j) for j in keys} for mode, c in by.items()},
        lambda m, key, x: audit.checks.field(m, floor, x),
    )


def bundle(prior0, work, meta):
    codes = {}
    codes["together"] = town.base(prior0, work)
    for name, fn in (("later", later.patch), ("resupply", market.patch)):
        codes[name] = town.edition(work / "together", work / name, fn)
    for src, name in BENDS.items():
        codes[name] = town.edition(work / src, work / name, camp.patch)
    codes["defer"] = town.edition(work / "bend0", work / "defer", study.patch)
    meta["programs"] = codes
    return codes


def detail(x, tag, method, earlier=""):
    v = base.facts(x, tag, "fresh", method, None, None)
    a = x.get("purchase") or {}
    loss = x.get("loss") or {}
    c = x.get("bend") or {}
    guard = x.get("alarm") or x.get("report") or {}
    # First H6 rest is still a choice with its own time and payment.
    meeting = next((e for e in x["trace"] if e["type"] == "short-rest"), None)
    slots = lambda roster: roster[0][3][0] if roster and roster[0][3] else 0
    lamp = x.get("town", {})
    tr = x["roadFacts"]["tracks"]
    return {
        k: v[k]
        for k in (
            "level",
            "side",
            "grid",
            "seed",
            "method",
            "face",
            "forced",
            "post",
            "west",
            "westClear",
            "den",
            "cargo",
            "hostage",
            "guideDead",
            "openCargo",
            "openHostage",
            "life",
            "stop",
            "signedAt",
            "cut",
            "receipt",
        )
    } | {
        "arm": gear_key(x),
        "parent": earlier,
        "wakeCount": len(loss.get("recoveries", [])),
        "recoveryDice": sum(
            a["before"][2] - a["after"][2] for a in loss.get("recoveries", [])
        ),
        "recoveryHp": sum(
            a["after"][0] - a["before"][0] for a in loss.get("recoveries", [])
        ),
        "reported": guard.get("heard", ""),
        "band": len(loss.get("robbers", [])),
        "recovered": loss.get("ready", ""),
        "arrival": x["legs"][1]["at"],
        "news": x["news"]["at"],
        "priceCp": a.get("cost", lamp.get("cp", 0)),
        "debtCp": a.get("debtCp", 0),
        "kit": "|".join(k["id"] for e in a.get("orders", []) for k in e["items"]),
        "held": "|".join(g["id"] for g in loss.get("kept", [])),
        "missing": "|".join(g["id"] for g in loss.get("sealed", [])),
        "ac": "/".join(str(m["ac"]) for m in a.get("gear", [])),
        "light": int(a.get("light", True)),
        "cutter": int(a.get("cut", False)) if a else "",
        "rest": x["rest"][0][1],
        "left": x["rest"][0][2],
        "back": x["legs"][2]["at"],
        "dragged": int(tr["dragged"]),
        "trackAt": tr["at"],
        "snare": x["obstacles"][0]["outcome"] if x["obstacles"][0] else "",
        "postAt": x["contact"]["at"] if x["contact"] else "",
        "h6At": x["h6"] or "",
        "priorSlot": slots(audit.day.mark(x, "west")["body"]) if x["west"] or c else 0,
        "h6Slot": slots(x["ready"]) if x["h6"] else 0,
        "pause": int(bool(c)),
        "pauseStart": c.get("start", ""),
        "pauseEnd": c.get("joined", ""),
        "wizardGain": c["post"][0]["slot"] - c["pre"][0]["slot"] if c else 0,
        "warlockGain": c["post"][2]["slot"] - c["pre"][2]["slot"] if c else 0,
        "hpGain": sum(
            b["hp"] - a["hp"] for a, b in zip(c["pre"], c["post"], strict=True)
        )
        if c
        else 0,
        "h6Rest": int(bool(meeting)),
        "laterGain": slots(meeting["group"]) - slots(meeting["before"])
        if meeting
        else 0,
    }


def short_control(x, before):
    a, b = before["bend"], x["bend"]
    require(
        a["start"] == b["start"]
        and a["pre"] == b["pre"]
        and a["post"][1:] == b["post"][1:]
        and a["post"][0]["hp"] == b["post"][0]["hp"]
        and a["post"][0]["hd"] == b["post"][0]["hd"]
        and a["post"][0]["slot"] - b["post"][0]["slot"] == 1,
        "changed other recovery",
    )
    require(a["joined"] == b["joined"] and a["stock"] == b["stock"], "changed return")


def decisions(choices):
    for k, group in choices.items():
        for probe, q, d in group:
            ok = probe["won"]
            pre = probe.get("pre")
            post = probe.get("rested")
            yield {
                "side": place(k),
                "level": q["level"],
                "grid": q["grid"],
                "seed": q["seed"],
                "won": int(ok),
                "route": q["route"] if ok else "lost",
                "driver": q["driver"] or "",
                "early": pre["at"] if pre else "",
                "late": post["at"] if post and q["route"] != "deliver" else "",
                "location": int(
                    bool(probe.get("location") and probe["location"]["passed"])
                ),
                "guide": int(bool(probe.get("escort") and probe["escort"]["passed"])),
                "hurt": int(later.hurt(pre)) if ok else "",
                "night": int(later.needs(post))
                if ok and q["route"] != "deliver"
                else "",
                "risk": int(later.conservative(post))
                if ok and q["route"] != "deliver"
                else "",
                **d,
                "witness": digest(probe),
            }


def collect(home, prior0, work):
    original = prior.public()
    protocol = town.start.freeze(home, work / "starts")
    require(digest(protocol) == digest(original["protocol"]), "not the same starts")
    for s in town.start.SIDES:
        require(
            digest(load(work / "starts", s)) == original["probes"][s], "moved start"
        )
    plans = later.plan(home, work)
    require(
        digest(load(work / "later", "plan"))
        == digest({"profiles": later.PROFILES, "choices": digest(plans)}),
        "different plan",
    )
    meta = {
        "blocks": {},
        "geometry": {},
        "policy": digest(plans),
        "original": protocol,
        "probes": {},
    }
    codes = bundle(prior0, work, meta)
    ready = town.requests(work)
    lost = market.queries(work)
    observations = list(decisions(plans))
    data = []

    def fetch(name, label, qs):
        k = name + "/" + label
        src = work / name
        code = codes[name][label]
        batch = base.inspect(src, src, k, code, qs, meta)
        geometry(batch, meta, k, src, code)
        return batch

    for name in SOURCES:
        for slot, choices in plans.items():
            probes = {base.v.address(x): x for x, _, _ in choices}
            qs = (
                ready[slot]
                if name == "together"
                else later.select(slot, choices)
                if name == "later"
                else [
                    dict(q, refit=market.stance(a))
                    for q in lost[slot]
                    for a in market.BAGS
                ]
            )
            free = {}
            for phase in ("aid", "faces"):
                label = phase + "-" + slot
                if not qs:
                    break
                xs = fetch(name, label, qs)
                for x in xs:
                    if phase == "aid":
                        free[identity(x)] = x
                    else:
                        base.evidence.exact_join(free[identity(x)], x)
                    audit.entry(x, probes[base.v.address(x)])
                    data.append(detail(x, label, name))
                if name in BENDS and (eligible := camp.select(xs)):
                    step = BENDS[name]
                    tasks = [x["q"] for x in eligible]
                    ys = fetch(step, label, tasks)
                    for x, y in zip(eligible, ys, strict=True):
                        audit.entry(y, probes[base.v.address(y)])
                        audit.bend(y, x)
                        data.append(detail(y, label, step, digest(x)))
                    if name == "together" and slot == "main":
                        hold = fetch("defer", label, tasks)
                        for x, y, z in zip(eligible, ys, hold, strict=True):
                            audit.entry(z, probes[base.v.address(z)])
                            audit.bend(z, x, delayed=True)
                            short_control(z, y)
                            data.append(detail(z, label, "defer", digest(x)))
                print("verified", name, label, len(xs), len(data), flush=True)
                if phase == "aid":
                    qs = town.extra(xs)
    return observations, data, meta


if __name__ == "__main__":
    home, prior0, work = (Path(t) for t in sys.argv[1:4])
    record(work, sys.argv[4], collect(home, prior0, work))
