"""Check the original stall, custody, passage and the handoff at separate times."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import product
from pathlib import Path

from strength.adventure import gala_follow, gemstone_audit
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

if __package__:
    from . import gala_aisle as aisle
else:
    import gala_aisle as aisle

PUBLIC = ROOT / "docs/work-notes/stalls-20261226"
TAPE = "replays.jsonl.xz"
fork = aisle.fork
PROGRAMS = {
    "daca621e02ef42dd68543c62f21823e748412048fce80b9a6f4e9517dd24c3fb": "shelter-grasp-service-mundane",
    "941951766a0ac7982583e4d6f8435d399032be5c1f3efd60fca8b077145eb667": "shelter-grasp-service-wand",
    "242bc2e1cad39038f0115bef44dc80c72495497aa03585c999936586adac8805": "shelter-none-service-mundane",
    "7feca5cce243bbb4216c91168bc6b67bbd5eb896c0ed9f04494906bcc760e1c2": "shelter-none-service-wand",
}
BIND = {v: k for k, v in PROGRAMS.items()}


@lru_cache(None)
def runtime(label):
    return BIND[aisle.tag(label)], digest(aisle.driver(label))


def paths():
    def combined(grid, name, route):
        if name == "approach":
            aisle.checked(grid, name, aisle.legs(grid))
        else:
            fork.geometry(grid, name, route)

    return aisle.grid.choose(
        {
            g: {"stall": fork.STALL, "exit": fork.EXIT, "approach": None}
            for g in aisle.grid.MODES
        },
        combined,
    )


def sight(v, old, state, packet):
    # The observed rejection or return at the desk is immutable. The
    # rerun branches only after the last fact available before setting off.
    task = packet["expedition"]
    details = task["detour"]
    runner = fork.GUEST
    ac = state["ac"]
    history = v["storage"]["response"]["journal"]
    previous = old["storage"]["response"]["journal"]
    left = [
        z for z in previous if z["at"] <= state["decision"] and z["event"] != "stall"
    ]
    require(
        history[:-1] == left
        and history[-1] == {"actor": runner, "at": state["arrival"], "event": "stall"}
        and v["check"] == old["check"]
        and v["storage"]["contacts"] == old["storage"]["contacts"]
        and v["storage"]["armor"] == ac == task["actualArmor"]
        and v["storage"]["at"]["holder"]
        == (runner if ac == 15 else old["storage"]["at"]["holder"])
        and v["gate"]["clearance"]
        and v["gate"]["fixed"]
        and v["night"]["downline"],
        "moved earlier evidence",
    )
    for k in ("given", "target", "before", "after", "die", "until"):
        require(
            v.get("gift", {}).get(k) == old.get("gift", {}).get(k), "new inspiration"
        )
    require(
        next((u[0] for u in v["responseLog"] if u[2] == "take-post"), 0)
        == state["guide"]
        and next(u[0] for u in v["night"]["steps"] if u[2] == "lower") == state["line"]
        and [s[0] for s in v["night"]["steps"] if s[1] == task["prep"]["agent"]][-1]
        == state["ground"]
        and v["gate"]["milestones"][0]
        == dict(t=fork.PLAY, key="launch", **{"from": "vent", "to": "gallery"}),
        "missing passage",
    )
    private = v["privy"]
    if ac == 15:
        require(
            [z[2] for z in private[:4]]
            == ["meet-stalls", "unpack-at-stalls", "give-at-stalls", "dress-at-stalls"]
            and [z[0] for z in private[:4]] == [7206, 7212, 7218, 7278]
            and [z[4] for z in private[:4]]
            == ["loan-bag", "loan-bag", task["prep"]["agent"], runner],
            "remote trade",
        )
        private = private[4:]
    elif ac == 16:
        require(
            v["ward"]["remaining"] == 1 and v["ward"]["payment"] == [[runner, 6, 1]],
            "spell benefit lost",
        )
    require(
        all(x[1] == runner and x[5] == ac for x in private)
        and [x[2] for x in private]
        == ["stage-aisle"]
        + ["hide-at-turn"] * len(details["hide"])
        + ["pass-aisle", "through-aperture"]
        and [z[0] for z in private]
        == [7476, 7482] + ([7488] if len(details["hide"]) == 2 else []) + [7494, 7500]
        and [x[6]["face"] for x in private[1:-2]] == details["hide"]
        and all(z[6]["success"] == (z[6]["face"] >= 10) for z in private[1:-2])
        and [x[6]["feet"] for x in private[-2:]] == details["budget"][:2],
        "wrong order or movement",
    )
    require(not v["dead"] and not v["rankEligible"], "unreviewed end")


def run(readback):
    menu = aisle.setups()
    decisions = 0
    windows = defaultdict(Counter)
    summary = defaultdict(Counter)
    support = defaultdict(Counter)
    resolution = defaultdict(Counter)
    paired = {}
    draws = Counter()
    for row, old, prep in fork.starts():
        group = row["grid"]
        for plan, x, pressure in product(fork.PLANS, (False, True), (False, True)):
            state = fork.resume(row, old, prep, plan, x, urgent=pressure)
            decisions += 1
            k = group, row["look"], row["stop"], plan, int(x), int(pressure)
            summary[k].update(
                n=1,
                stall=state["stall"],
                left=state["departed"],
                pending=state["open"],
                armor=state["ac"] == 15,
                spell=state["ac"] == 16,
                ready=state["ready"],
                second=bool(state["handover"]),
            )
        if row["look"] != "close":
            continue
        chosen = aisle.condition(row, old, prep)
        seed = int(row["seed"])
        for n in range(aisle.REPS):
            hide, climb, _fees, terminal = aisle.attempt(seed, n, 3)
            count = Counter(
                n=1,
                late=row["stop"] == "no return",
                worn=chosen["ac"] == 15,
                magic=chosen["ac"] == 16,
                failedHide=terminal == "not-hidden",
                triedAgain=len(hide) > 1,
                failedWall=terminal == "at-wall",
                climbAgain=len(climb) > 1,
                contact=terminal == "stand",
            )
            street = freed = 0
            flags = [None, None]
            if terminal == "stand":
                label, packet, (key, opening, hall, roof, exit) = aisle.opportunity(
                    row, old, prep, chosen, n, menu, evidence=True
                )
                made = aisle.tag(label)
                draws[made] += 1
                body = readback(made, packet)
                sight(body, old, chosen, packet)
                gemstone_audit.check(
                    key, "pass", opening, hall, roof, exit, ac=chosen["ac"]
                )
                gemstone_audit.observe(
                    key, hall, roof, exit, packet, body, binding=runtime(label)
                )
                lo, hi = gala_follow.leaf(body)
                require(lo <= hi, "changed result")
                street = int(body["award"]["handoff"] == 75)
                freed = int(body["award"]["free"] == 25)
                flags = [body["award"]["handoff"], body["award"]["free"]]
                count.update(
                    v13=hall["stop"] == "knocked-out",
                    v12=bool(roof and not exit),
                    street=bool(exit),
                    handed=street,
                    free=freed,
                    partial=lo != hi,
                )
            else:
                count["partial"] += 1
            count.update(lateReceipt=street and row["stop"] == "no return")
            for k in (0, 1, 2, 3):
                _, _, _, place = aisle.attempt(seed, n, k)
                eligible = place == "stand"
                windows[group, k].update(
                    n=1,
                    held=place == "hold",
                    quietFailed=place == "not-hidden",
                    wall=place == "at-wall",
                    above=place == "lip",
                    floor=place == "gallery-entry",
                    stand=eligible,
                    confirmed=eligible and street,
                    single=eligible and street and len(hide) == len(climb) == 1,
                    retryHide=eligible and street and len(hide) > 1,
                    retryWall=eligible and street and len(climb) > 1,
                    both=eligible and street and len(hide) > 1 and len(climb) > 1,
                )
            for k in (row["arm"], "all"):
                support[group, k].update(count)
            resolution[group, seed, n].update(count)
            k = (group, seed, n, row["case"], row["plan"], row["arm"])
            require(k not in paired, "duplicate opening")
            paired[k] = (street, freed, flags)
    keys = sorted(set().union(*support.values()))
    comparison = []
    for (grid, seed, n, visit, plan, a), (delivered, free, _f) in paired.items():
        if a in ("skip", "skip-kit", "skip-cache", "ward"):
            ref = a.replace("skip", "base").replace("ward", "base")
            nav = paired[grid, seed, n, visit, plan, ref]
            require(
                a == "ward" or (delivered, free) == nav[:2],
                "different performance without a spell",
            )
            comparison.append([grid, a, seed, n, delivered - nav[0], free - nav[1]])
    net = defaultdict(Counter)
    affected = defaultdict(set)
    influences = defaultdict(set)
    for g, h, seed, n, x, y in comparison:
        if x:
            affected[g, h].add((seed, n))
        if x or y:
            influences[g, h].add(seed)
        net[g, h].update(n=1, gain=x > 0, loss=x < 0, more=y > 0, less=y < 0)
    require(
        decisions == 1248 * 12
        and len(paired) == 7168
        and len(net) == 8
        and len(draws) == 4,
        "incomplete receipt",
    )
    for (g, role), value in support.items():
        require(
            value["n"] == value["contact"] + value["failedHide"] + value["failedWall"]
            and value["contact"] == value["v13"] + value["v12"] + value["street"]
            and value["free"] <= value["handed"] <= value["street"],
            "inconsistent trial",
        )
    return {
        "clocks": [
            dict(
                grid=g,
                watch=w,
                source=s,
                plan=m,
                exchange=x,
                early=p,
                **c,
                rankEligible=False,
            )
            for (g, w, s, m, x, p), c in sorted(summary.items())
        ],
        "approach": [
            dict(grid=g, arm=role, **{k: int(v[k]) for k in keys}, rankEligible=False)
            for (g, role), v in sorted(support.items())
        ],
        "openings": [
            dict(
                grid=g,
                seed=seed,
                draw=n,
                **{k: int(v[k]) for k in keys},
                rankEligible=False,
            )
            for (g, seed, n), v in sorted(resolution.items())
        ],
        "opportunities": [
            dict(
                grid=g, turns=k, **{a: int(b) for a, b in v.items()}, rankEligible=False
            )
            for (g, k), v in sorted(windows.items())
        ],
        "comparisons": [
            dict(
                grid=g,
                arm=arm,
                alteredRolls=len(affected[g, arm]),
                affectedSeeds=len(influences[g, arm]),
                **v,
                rankEligible=False,
            )
            for (g, arm), v in sorted(net.items())
        ],
    }


def meta(folder):
    return {
        "rankEligible": False,
        "programs": PROGRAMS,
        "map": paths(),
        "source": fork.source(),
        "scripts": [
            sha(Path(x).read_bytes())
            for x in (
                __file__,
                aisle.__file__,
                fork.__file__,
                aisle.HERE / "privy_steps.js.inc",
                aisle.HERE / "privy_guest.js.inc",
            )
        ],
        "prior": sha((fork.archive.PUBLIC / "evidence.json").read_bytes()),
        "raw": sha((folder / TAPE).read_bytes()),
    }


def publish(src, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "external only",
    )
    out.mkdir()
    paths()
    pending = {(lab, p.stem) for lab in BIND for p in (src / lab).glob("*.json")}
    with lzma.open(out / TAPE, "wb", preset=4) as t:

        def consume(tag, packet):
            k = digest(packet)
            pending.remove((tag, k))
            record = json.loads((src / tag / (k + ".json")).read_bytes())
            require(encode(record.pop("q")) == encode(packet), "changed movement")
            t.write(encode([tag, k, record]) + b"\n")
            return record | {"q": packet}

        tables = run(consume)
    require(not pending, "surplus records")
    (out / "evidence.json").write_bytes(
        encode(meta(out) | {"tables": [save(out, k, v) for k, v in tables.items()]})
        + b"\n"
    )


def verify(folder=PUBLIC):
    header = json.loads((folder / "evidence.json").read_bytes())
    tables = header.pop("tables")
    require(encode(header) == encode(meta(folder)), "wrong ruling")
    with lzma.open(folder / TAPE) as f:

        def consume(tag, packet):
            name, pin, record = json.loads(next(f))
            require(
                tag == name and pin == digest(packet) and "q" not in record,
                "changed seed",
            )
            return record | {"q": packet}

        items = run(consume)
        require(not f.read(1), "extra attempts")
    for (k, v), (name, n, sig) in zip(items.items(), tables, strict=True):
        require(
            name == k + ".csv"
            and len(v) == n
            and sha((folder / name).read_bytes()) == sig
            and data(folder / name)
            == [{k: str(m) for k, m in row.items()} for row in v],
            "wrong coverage",
        )
    return sum(z[1] for z in tables)


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 2:
        publish(*args)
    else:
        print(verify(*args))
