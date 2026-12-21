"""Validate the trip from the road to custody. Keep interrupted routes in the denominator."""

import json
import sys
import tempfile
from collections import Counter
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import captive_report as prior
from . import grid_policy as grid
from . import wagon_audit as audit
from . import wagon_camp as camp
from . import wagon_return as back
from . import wagon_runs as trial
from . import wagon_street as street
from . import wagon_survivors as follow
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import sha
from .margin_review import LABELS, classify
from .ritual_trials import load
from .validation import digest, verify_bundle

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/wagon-20261221"
HOLDS = tuple(k + "4" for k in street.TIMES)
EXECUTED = ("two", *trial.ARMS, *HOLDS, *street.TIMES, "camp")
OPTIONS = ("news", "signs")
ARMS = (*EXECUTED, *OPTIONS)


def route(name, *, location, tracks):
    """Policy inputs exist before the party leaves or takes a rest."""
    require(name in OPTIONS, "unregistered decision")
    return "pursue" if location or name == "signs" and tracks else "deliver"


def policy_rows(rows):
    source = {}
    for row in rows:
        if row["arm"] not in ("deliver", "pursue"):
            continue
        key = tuple(row[t] for t in ("level", "grid", "side", "seed"))
        group = source.setdefault(key, {})
        require(row["arm"] not in group, "repeated disclosure")
        group[row["arm"]] = row
    offered = []
    for pair in source.values():
        require(len(pair) == 2, "no matched route")
        a, b = pair["deliver"], pair["pursue"]
        require(all(a[k] == b[k] for k in ("informed", "tracks", "preface", "won")), "hindsight in decision")
        for name in OPTIONS:
            which = route(name, location=bool(a["informed"]), tracks=bool(a["tracks"]))
            offered.append({**pair[which], "arm": name})
    return offered


PAIRS = (
    ("two", "pursue"),
    ("pursue", "news"),
    ("news", "signs"),
    ("news", "deliver"),
    ("pursue", "deliver"),
    ("pursue", "unled"),
    ("unled", "camp"),
    ("camp", "deliver"),
    ("deliver", "missing"),
    ("deliver", "alert"),
    ("deliver", "quiet"),
    ("deliver", "evening"),
    ("deliver", "morning"),
    ("evening", "morning"),
    ("evening4", "evening"),
    ("morning4", "morning"),
)
NUM = (
    "won",
    "cargo",
    "immediate",
    "tracks",
    "cargoUnknown",
    "escort",
    "open",
    "both",
    "cargoOnly",
    "alone",
    "rescued",
    "earlyCargo",
    "earlyRescue",
    "informed",
    "guide",
    "pit",
    "signal",
    "watch",
    "alert",
    "h6",
    "h6day1",
    "parley",
    "h8",
    "returned",
    "descents",
    "withdraw",
    "late",
    "villageRest",
    "lateRest",
    "street",
    "victory",
    "broken",
    "streetLost",
    "streetDeaths",
    "smaller",
    "reachedThree",
    "handed",
    "torch",
    "savedThree",
    "openSnare",
    "dead",
    "safe",
    "seatSafe",
    "otherSafe",
    "unknown",
    "slots",
    "h6time",
    "total",
    "uncertain",
)


def basis():
    return {
        p.name: sha(p.read_bytes())
        for p in [
            prior.PUBLIC / "order.json",
            *(
                HERE / k
                for k in (
                    "wagon_rules.mjs",
                    "wagon_delivery.js.inc",
                    "wagon_entities.js.inc",
                    "wagon_receipt.js.inc",
                    "wagon_edition.py",
                    "wagon_runs.py",
                    "wagon_street.py",
                    "wagon_survivors.py",
                    "wagon_street.js.inc",
                    "wagon_foot.js.inc",
                    "wagon_back.js.inc",
                    "wagon_return.py",
                    "wagon_camp.py",
                    "wagon_sources.json",
                    "wagon_town.json",
                    "wagon_audit.py",
                    "wagon_report.py",
                )
            ),
        ]
    }


def check_codes(root, dest, fn, expected):
    require(load(root, "links") == expected, "parent mismatch")
    codes = load(dest, "links")
    require(codes.keys() == expected.keys(), "missing executable")
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        for k, code in codes.items():
            verify_bundle(dest / "programs" / code, code)
            require(fn(Path(tmp), root / "programs" / expected[k]).name == code, "source mismatch")
    return codes


def project(x, side, name, detail):
    c = x["checkpoint"]
    old = name == "two"
    h = x.get("haul", {})
    city = h.get("street")
    survivor = bool(city and "survivors" in city)
    reached = c["openH6"]
    victorious = bool(city and not city["result"]["lost"])
    done = x["delivered"]
    receipt = x["goals"][0]
    cargo = int(receipt == 1)
    open_cargo = int(receipt is None and detail["dead"] < 4)
    early = min([r["from"] for r in h.get("rests", [])] + [x["atEnd"]])
    released = x["guide"]["rescuedAt"]
    reported = c.get("alarm", {}).get("heard")
    # An awake survivor in a contested street has not necessarily escaped.
    safe = {i for (i, z), v in zip(x["final"], x["remaining"], strict=True) if z == "village" and not v[2]}
    if city and not city["marched"] and not victorious:
        safe = set()
    alive = 4 - detail["dead"]
    crew = detail["dead"]
    require(len(safe) <= alive, "lost formation")
    phase = h.get("threat", "")
    desc = h.get("retreat")
    signed = h.get("received")
    require(old or (signed is not None) == bool(cargo), "false receipt")
    total = 3 * cargo + int(done)
    unknown = 3 * open_cargo + detail["open"]
    require(0 <= total <= total + unknown <= 4, "unexpected double credit")
    slot = sum(c["arrival"]["body"][0][3]) if reached else 0
    return {
        "arm": name,
        "side": side,
        "grid": x["q"]["grid"],
        "seed": x["q"]["seed"],
        "level": x["q"]["level"],
        "won": int(not c["road"]["lost"]),
        "cargo": cargo,
        "tracks": int(c.get("tracks", {}).get("dragged", False)),
        "immediate": int(name in ("pursue", "unled") and not c["road"]["lost"]),
        "cargoUnknown": open_cargo,
        "escort": int(done),
        "open": detail["open"],
        "both": int(cargo and done),
        "cargoOnly": int(cargo and not done),
        "alone": int(bool(desc and cargo and not done and h["setup"]["order"] == "pursue")),
        "rescued": int(released is not None),
        "earlyCargo": int(signed is not None and signed < early),
        "earlyRescue": int(released is not None and released < early),
        "informed": int(c.get("location", {}).get("passed", False)),
        "guide": int(c.get("pit", {}).get("outcome") == "bypass"),
        "pit": int("fall" in c),
        "signal": int(reported is not None),
        "watch": int(phase == "overdue"),
        "alert": int(phase in ("on-guard", "report")),
        "h6": int(reached),
        "h6day1": int(reached and c["entered"] < early),
        "parley": int(x["answered"]),
        "h8": detail["entered"],
        "returned": int(bool(h.get("leftShaft"))),
        "descents": len(desc["down"]) if desc else 0,
        "withdraw": int(bool(desc)),
        "late": int(done and h.get("safe", 0) >= audit.DAY),
        "villageRest": int(any(t["place"] == "village" for t in h.get("rests", []))),
        "lateRest": int(
            any(t["place"] == "junction" and t["from"] > (h.get("h6") or 0) for t in h.get("rests", []))
        ),
        "street": int(bool(city)),
        "victory": int(victorious),
        "broken": int(victorious and not reached),
        "smaller": int(survivor),
        "reachedThree": int(survivor and reached),
        "handed": int(survivor and "handoff" in city),
        "torch": int(survivor and "lamp" in city),
        "savedThree": int(survivor and done),
        "openSnare": int(survivor and c["stop"] == "trail-open"),
        "streetLost": int(bool(city and city["result"]["lost"])),
        "streetDeaths": sum(v[1] for v in city["after"]) if city else 0,
        "dead": crew,
        "safe": len(safe),
        "seatSafe": int("wizard" in safe),
        "otherSafe": len(safe) - int("wizard" in safe),
        "unknown": alive - len(safe),
        "slots": slot,
        "h6time": c["entered"] or 0,
        "total": total,
        "uncertain": unknown,
        "atShop": signed,
        "emerged": h.get("leftShaft"),
        "release": released,
        "atHome": h.get("safe"),
        "report": reported,
        "reason": c["stop"] if city and not reached else x["reason"],
        "source": name,
        "preface": digest([c.get(k) for k in ("guard", "capture", "tracks", "location", "escort", "flight")]),
        "execution": digest(x),
        "events": digest(h),
    }


def gather(parent, root):
    archive = trial.order.public()
    require(load(parent / "grouped", "links") == archive["programs"], "different control")
    live = root / "hauls"
    backroot = root / "return3"
    city = root / "gang"
    basecodes = check_codes(parent / "grunners", live, trial.ed.build, archive["runners"])
    codes = check_codes(live, backroot, back.build, basecodes)
    citycodes = check_codes(backroot, city, street.build, codes)
    partial = check_codes(city, root / "survivors", follow.build, citycodes)
    campcodes = check_codes(backroot, root / "camp", camp.build, codes)
    rows = []
    data = {}
    maps = {}
    for side in trial.SIDES:
        old = load(parent / "grouped", "ordinary-" + side)
        require([len(old), digest(old)] == archive["inputs"]["ordinary-" + side], "wrong signed control")
        fixed = {trial.TRIAL.addr(x): x for x in old}
        panels = {}
        for name in EXECUTED:
            before = None
            compare = None
            if name == "two":
                panel = fixed
            elif name in trial.ARMS:
                key = name + "-" + side
                base = trial.PARENT.get(name)
                before = panels.get(base)
                raw = load(live, key)
                data[key] = [len(raw), digest(raw)]
                panel = trial.match(side, name, before, raw)
                later = load(backroot, key)
                data["exit-" + key] = [len(later), digest(later)]
                require(
                    [t["q"] for t in later] == [r["q"] for r in raw if r["reason"] in back.ELIGIBLE],
                    "missed return",
                )
                # Raw and final claims are distinct. Check both before using the new one.
                for y in later:
                    k = trial.TRIAL.addr(y)
                    source = panel[k]
                    audit.continuation(source, y)
                    audit.inspect(source, side)
                    panel[k] = y
            elif name == "camp":
                raw = load(root / "camp", side)
                data[name + "-" + side] = [len(raw), digest(raw)]
                require([t["q"] for t in raw] == camp.cases(side), "wrong camp")
                panel = {trial.TRIAL.addr(x): x for x in raw}
                compare = panels["deliver"]
            elif name in street.TIMES:
                before = panels[name + "4"]
                key = name + "-" + side
                continuations = load(root / "survivors", key)
                require(
                    [t["q"] for t in continuations]
                    == [r["q"] for r in before.values() if follow.eligible(r)],
                    "unmatched survivors",
                )
                data["survivors-" + key] = [len(continuations), digest(continuations)]
                for y in continuations:
                    a = before[trial.TRIAL.addr(y)]
                    first, second = a["haul"]["street"], y["haul"]["street"]
                    require(
                        all(
                            first[k] == second[k]
                            for k in ("at", "before", "after", "when", "end", "gang", "result")
                        ),
                        "intervention before street clearance",
                    )
                    require(
                        y["checkpoint"]["openH6"]
                        or (
                            y["checkpoint"]["stop"] == "trail-open"
                            and y["checkpoint"]["snare"]["outcome"] == "caught"
                            and len(second["survivors"]) == 1
                        ),
                        "unknown stop",
                    )
                panel = before | {trial.TRIAL.addr(t): t for t in continuations}
            else:
                before = panels["deliver"]
                key = name[:-1] + "-" + side
                raw = load(city, key)
                data[key] = [len(raw), digest(raw)]
                require(
                    [t["q"] for t in raw]
                    == [
                        dict(x["q"], street=name[:-1])
                        for x in before.values()
                        if x["haul"]["received"] is not None
                    ],
                    "wrong town exposure",
                )
                panel = before | {trial.TRIAL.addr(x): x for x in raw}
            require(panel.keys() == fixed.keys(), "unpaired road")
            if name in ("pursue", "deliver", *HOLDS):
                panels[name] = panel
            paired = {m: {} for m in grid.MODES}
            for k, x in panel.items():
                l, s, m = k
                if name == "two":
                    detail = audit.base.inspect(x, side, "ordinary")
                else:
                    audit.earlier(fixed[k], x)
                    if before:
                        if name in ("missing", "alert", "quiet"):
                            require(
                                before[k]["first"] == x["first"] and before[k]["combat"] == x["combat"],
                                "premature watch",
                            )
                        if name in (*street.TIMES, *HOLDS):
                            require(before[k]["haul"]["received"] == x["haul"]["received"], "annulled goods")
                    if compare:
                        require(
                            x["first"] == compare[k]["first"]
                            and x["combat"] == compare[k]["combat"]
                            and x["delivered"] == compare[k]["delivered"],
                            "time changed the same fight",
                        )
                        require(
                            all(
                                compare[k]["checkpoint"].get(t, {}).get("body")
                                == x["checkpoint"].get(t, {}).get("body")
                                for t in ("ready", "arrival")
                            ),
                            "recovery not comparable",
                        )
                    detail = audit.inspect(x, side, camp=name == "camp")
                paired[m][l, s] = x
                rows.append(project(x, side, name, detail))
            maps[name + "-" + side] = grid.choose(paired, audit.geometry)
            print(name, side, len(panel), flush=True)
            del paired
        del panels, old, fixed
    rows.extend(policy_rows(rows))
    return rows, {
        "basis": basis(),
        "rankEligible": False,
        "parents": archive["runners"],
        "programs": basecodes,
        "exit": codes,
        "street": citycodes,
        "survivors": partial,
        "camp": campcodes,
        "geometry": maps,
        "primary": prior.primary(archive, maps),
        "executed": sum(n for n, _ in data.values()),
        "runs": data,
    }


def choice_effects(rows):
    """Partition the full denominator. Common wins are explanatory only."""
    idx = {(v["side"], v["level"], v["grid"], v["arm"], v["seed"]): v for v in rows}
    out = []
    for level, mode, name in product((1, 2), grid.MODES, OPTIONS):
        counts = {k: Counter() for k in ("road", "bothPursue", "bothDeliver", "onlyFull", "onlyRef")}
        for seed, lv in trial.ed.ed.grid.panel.batches():
            if lv != level:
                continue
            a, b = [idx[s, level, mode, name, seed] for s in trial.SIDES]
            if not (a["won"] and b["won"]):
                key = "road"
            elif a["source"] == b["source"]:
                key = "bothPursue" if a["source"] == "pursue" else "bothDeliver"
            else:
                key = "onlyFull" if a["source"] == "pursue" else "onlyRef"
            m = counts[key]
            m["n"] += 1
            for k in ("cargo", "cargoUnknown", "escort", "open", "total", "dead", "safe"):
                m[k] += a[k] - b[k]
            m["low"] += a["total"] - b["total"] - b["uncertain"]
            m["high"] += a["total"] - b["total"] + a["uncertain"]
        require(sum(v["n"] for v in counts.values()) == 256, "missing starts")
        for k, v in counts.items():
            out.append(
                dict(
                    level=level,
                    grid=mode,
                    arm=name,
                    observation=k,
                    **{
                        m: v[m]
                        for m in (
                            "n",
                            "cargo",
                            "cargoUnknown",
                            "escort",
                            "open",
                            "total",
                            "low",
                            "high",
                            "dead",
                            "safe",
                        )
                    },
                )
            )
    return out


def summarize(rows):
    tab = {}
    for x in rows:
        g = tab.setdefault((x["arm"], x["side"], x["level"], x["grid"]), {})
        require(x["seed"] not in g, "duplicate wagon")
        g[x["seed"]] = x
    totals = []
    paired = []
    effects = []
    for m, latch, part in product(grid.MODES, (1, 2), ("all", "c", "d")):
        seeds = [
            s
            for s, l in trial.ed.ed.grid.panel.batches()
            if l == latch and part in ("all", prior.home.main.panel(s))
        ]
        stats = {}
        common = {"grid": m, "level": latch, "part": part, "n": len(seeds)}
        for name in ARMS:
            for side in trial.SIDES:
                block = tab[name, side, latch, m]
                require(set(seeds) <= set(block) and len(block) == 256, "truncated panel")
                out = {f: sum(block[i][f] for i in seeds) for f in NUM}
                require(
                    out["dead"] + out["unknown"] + out["safe"] == 4 * len(seeds)
                    and out["safe"] == out["seatSafe"] + out["otherSafe"]
                    and out["cargo"] == out["cargoOnly"] + out["both"],
                    "bad partition",
                )
                stats[name, side] = out
                totals.append({**common, "arm": name, "side": side, **out})
            a, b = [stats[name, k] for k in trial.SIDES]
            row = {**common, "arm": name}
            for k in (
                "cargo",
                "cargoUnknown",
                "escort",
                "open",
                "safe",
                "dead",
                "unknown",
                "total",
                "uncertain",
            ):
                row[k + "Full"] = a[k]
                row[k + "Ref"] = b[k]
                row[k + "Net"] = a[k] - b[k]
            own, ref = [tab[name, k, latch, m] for k in trial.SIDES]
            row["gain"] = sum(own[i]["escort"] > ref[i]["escort"] for i in seeds)
            row["loss"] = sum(ref[i]["escort"] > own[i]["escort"] for i in seeds)
            require(row["gain"] - row["loss"] == row["escortNet"], "missing escort")
            row["low"] = row["totalNet"] - b["uncertain"]
            row["high"] = row["totalNet"] + a["uncertain"]
            paired.append(row)
        for a, b in PAIRS:
            metrics = {**common, "before": a, "after": b}
            delta = []
            interval = []
            for side in trial.SIDES:
                src, dst = [tab[k, side, latch, m] for k in (a, b)]
                pairs = [(src[s], dst[s]) for s in seeds]
                for k in ("cargo", "escort", "total", "dead", "safe", "unknown", "parley", "h8"):
                    metrics[side + k] = sum(y[k] - x[k] for x, y in pairs)
                for k in ("cargo", "escort"):
                    metrics[side + k + "Up"] = sum(y[k] > x[k] for x, y in pairs)
                    metrics[side + k + "Down"] = sum(y[k] < x[k] for x, y in pairs)
                if a == "camp" and b == "deliver":
                    metrics[side + "same"] = sum(x["escort"] == y["escort"] for x, y in pairs)
                else:
                    metrics[side + "same"] = None
                diff = metrics[side + "total"]
                delta.append((diff, diff))
                new = [(u, v) for u, v in pairs if u["execution"] != v["execution"]]
                interval.append(
                    (diff - sum(u["uncertain"] for u, v in new), diff + sum(v["uncertain"] for u, v in new))
                )
            metrics.update(
                direction=classify(*delta),
                withOpen=classify(*interval),
                net=metrics["fulltotal"] - metrics["reftotal"],
            )
            effects.append(metrics)
    return totals, paired, effects


def report(parent, root, out):
    require(all(not p.resolve().is_relative_to(ROOT.resolve()) for p in (parent, root, out)), "external only")
    out.mkdir(exist_ok=True)
    rows, info = gather(parent, root)
    totals, pairs, effects = summarize(rows)
    history = prior.data(prior.PUBLIC / "history-all.csv")
    for key in ("direction", "withOpen"):
        t = Counter(r[key] for r in effects if r["part"] == "all" and r["grid"] == info["primary"])
        history.append({"scope": "wagon-" + key, "n": sum(t.values()), **{k: t[k] for k in LABELS}})
    info["files"] = [
        save(out, "entries", rows, compress=True),
        save(out, "teams", totals),
        save(out, "paired", pairs),
        save(out, "choices", choice_effects(rows)),
        save(out, "changes", effects),
        save(out, "history", history),
    ]
    (out / "proof.json").write_text(json.dumps(info, indent=2, sort_keys=True) + "\n")
    public(out)


def public(out=PUBLIC):
    parent = trial.order.public()
    info = json.loads((out / "proof.json").read_bytes())
    require(
        info["rankEligible"] is False
        and info["parents"] == parent["runners"]
        and info["basis"] == basis()
        and info["primary"] == prior.primary(parent, info["geometry"])
        and set(info["geometry"]) == {k + "-" + s for k in EXECUTED for s in trial.SIDES},
        "unverified edition",
    )
    expected = {f + tag + "-" + side for tag in trial.ARMS for side in trial.SIDES for f in ("", "exit-")} | {
        tag + "-" + s for tag in ("camp", *street.TIMES) for s in trial.SIDES
    }
    expected |= {"survivors-" + t + "-" + s for t in street.TIMES for s in trial.SIDES}
    require(
        set(info["runs"]) == expected and info["executed"] == sum(n for n, _ in info["runs"].values()),
        "unverified runs",
    )
    files = {
        "choices.csv": 40,
        "entries.csv.gz": 2048 * len(ARMS),
        "teams.csv": 24 * len(ARMS),
        "paired.csv": 12 * len(ARMS),
        "changes.csv": 12 * len(PAIRS),
        "history.csv": len(prior.data(prior.PUBLIC / "history-all.csv")) + 2,
    }
    require(
        {k: n for k, n, _ in info["files"]} == files and len(info["files"]) == len(files), "missing panels"
    )
    for k, n, h in info["files"]:
        require(sha((out / k).read_bytes()) == h and len(prior.data(out / k)) == n, "bad table " + k)
    return info


if __name__ == "__main__":
    report(*(Path(p) for p in sys.argv[1:]))
