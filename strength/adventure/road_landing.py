"""An emergency exit does not prove surrender. One paid trip never entitles anyone to another."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from pathlib import Path

from strength.adventure import road_safety as road
from strength.adventure import sortie_return
from strength.adventure.abveku import Dice
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.fort_map import gap
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

if __package__:
    from . import fork_inventory as inventory
else:
    import fork_inventory as inventory

PUBLIC = ROOT / "docs/work-notes/fork-20261225"
TAPE = "town.jsonl.xz"


def check(p, entered):
    (
        name,
        arrived,
        hp,
        cap,
        dead,
        stable,
        awake,
        rage,
        silence,
        spell,
        slots,
        start,
        costs,
        reader,
    ) = p
    flags = (arrived, dead, stable, awake, rage, silence, spell, reader)
    require(
        name
        and all(type(v) is int and v in (0, 1) for v in flags)
        and 0 <= hp <= cap
        and 0 <= slots <= start
        and costs >= 0
        and (not dead or not (hp or stable or awake))
        and (not awake or hp and arrived)
        and not (stable and hp)
        and (entered or arrived or dead),
        "invalid traveler",
    )
    return bool(arrived and awake and not rage and not silence)


def inventory_at_home(status, receipt):
    tick, end, pax, scroll, _, team = receipt
    require(
        tick > 0
        and tick <= end <= tick + 12
        and len(team) == 4
        and len(pax) == len(set(pax))
        and set(pax) <= set(range(4))
        and status[8] - 1 in pax
        and status[5] + status[6] == 1
        and (scroll is None) == bool(status[6]),
        "reused scroll",
    )
    ready = []
    personal = []
    watch = []
    conscious = []
    unharmed = 0
    paid = 0
    lost = 0
    for i, (before, after) in enumerate(team):
        check(before, True)
        can = check(after, False)
        require(
            before[1] == after[1] == int(i in pax)
            and before[0] == after[0]
            and all(before[j] == after[j] for j in (3, 9, 11, 13))
            and before[12] <= after[12]
            and after[10] <= before[10]
            and before[4] == int(i not in pax)
            and after[4] == (status[4] >> i & 1)
            and (after[2] or after[4] or after[5]),
            "missing triage",
        )
        if can:
            ready.append(i)
            if after[13]:
                watch.append(i)
            if after[9] and after[10]:
                personal.append(i)
        if after[6]:
            conscious.append(i)
        if after[2] * 2 > after[3]:
            unharmed += 1
        paid += after[12]
        lost += int(before[1] and after[4])
    require(
        status[3] | status[4] == 15
        and not status[3] & status[4]
        and paid == status[7]
        and (scroll is None or scroll in range(4) and team[scroll][0][13]),
        "unmatched caster",
    )
    holder = scroll in ready
    kept = scroll in pax
    stone = 0 in pax
    confident = len(conscious) == 4
    return Counter(
        n=1,
        scrollRetained=int(kept),
        reader=int(holder),
        otherReader=int(kept and not holder and bool(watch)),
        personal=int(bool(personal)),
        both=int(holder and bool(personal)),
        onlyScroll=int(holder and not personal),
        either=int(holder or bool(personal)),
        stone=int(stone),
        withStone=int(stone and (holder or bool(personal))),
        allUp=int(confident),
        readyFour=int(confident and (holder or bool(personal))),
        ownFour=int(confident and bool(personal)),
        strongFour=int(confident and (holder or bool(personal)) and unharmed == 4),
        deadAfter=lost,
        time=end - tick,
        revived=sum(int(a[1] and not a[2] and bool(b[2])) for a, b in team),
    ), personal


def landing(grid, receipt, operator, kind, seed, knowledge):
    # Explicit group consent, all four awake and adjacent. Wait for the
    # selected character's next full action after aid. Copy the inventory.
    _tick, end, pax, scroll, _, team = receipt
    casters = [list(b) for a, b in team]
    require(
        set(pax) == set(range(4))
        and all(b[6] for b in casters)
        and operator in pax
        and max(
            gap(grid, inventory.route.ARRIVAL[operator], inventory.route.ARRIVAL[i])
            for i in pax
        )
        <= 10,
        "not all present",
    )
    actor = casters[operator]
    require(check(actor, False) and kind in ("slot", "scroll"), "missing operator")
    if kind == "slot":
        require(actor[9] and actor[10], "no slot")
        actor[10] -= 1
        actor[12] += 1
    else:
        require(operator == scroll and actor[13], "no scroll")
        scroll = None
    # Second departure uses its own event addresses. Preserve damage rolls
    # for a future continuation. The post-impact threshold is only a check
    # of positive HP without temporary HP, mitigation, death saves or healing.
    outcome, losses, dist, angle = sortie_return.transit(Dice(seed), knowledge)
    return [
        end + 1,
        operator,
        kind,
        actor[10],
        scroll,
        outcome,
        losses,
        dist,
        angle,
        min(b[2] for b in casters) - sum(losses),
    ]


def calculate(folder):
    groups = defaultdict(Counter)
    routes = defaultdict(Counter)
    arrivals = []
    with lzma.open(folder / TAPE) as f, lzma.open(road.PUBLIC / road.TAPE) as original:
        for case in road.engine.replay.model.fresh():
            seed, raw = json.loads(next(original))
            tag, records = json.loads(next(f))
            require(seed == tag == case[0], "lost team")
            native = [z for z in raw if z[3] == "respond" and z[4][5] + z[4][6]]
            for saved, row in zip(native, records, strict=True):
                i, h, g, _, status, *obs = saved
                ix, choice, grid, stamp, rec = row
                require(
                    (i, h, g) == (ix, choice, grid)
                    and stamp == digest([status, *obs])
                    and obs[0][0] == rec[0],
                    "changed rescue",
                )
                values, personal = inventory_at_home(status, rec)
                groups[g, i].update(values)
                if not values["readyFour"]:
                    continue
                require(rec[3] in range(4) or personal, "lost scroll")
                if personal:
                    operator, method = min(personal), "slot"
                else:
                    operator, method = rec[3], "scroll"
                for knowledge in ("once", "studied", "linked"):
                    applied = landing(grid, rec, operator, method, seed, knowledge)
                    out = applied[5]
                    a = routes[g, i, knowledge]
                    a.update(
                        n=1,
                        cast=int(method == "slot"),
                        read=int(method == "scroll"),
                        on=int(out == "on"),
                        clear=int(out == "on" and applied[9] > 0),
                        incident=int(bool(applied[6])),
                        rolls=len(applied[6]),
                        lostPosition=int(out != "on"),
                    )
                    arrivals.append(
                        {
                            "seed": seed,
                            "index": i,
                            "grid": g,
                            "familiarity": knowledge,
                            "actor": operator,
                            "cost": method,
                            "round": applied[0],
                            "remaining": applied[3],
                            "scroll": "" if applied[4] is None else applied[4],
                            "result": out,
                            "hits": " ".join(map(str, applied[6])),
                            "miles": applied[7],
                            "direction": applied[8],
                            "lowestWithoutMitigation": applied[9],
                            "rankEligible": False,
                        }
                    )
        require(not f.read(1) and not original.read(1), "too many visits")
    players = []
    panels = []
    for g in road.GRIDS:
        for i in range(41):
            t = groups[g, i]
            if not t["n"]:
                continue
            require(
                t["either"] == t["personal"] + t["onlyScroll"]
                and t["both"] + t["onlyScroll"] == t["reader"]
                and t["readyFour"] <= t["withStone"],
                "bad capacities",
            )
            players.append(dict(grid=g, index=i, **t, rankEligible=False))
            for mode in ("once", "studied", "linked"):
                x = routes[g, i, mode]
                require(
                    x["n"]
                    == t["readyFour"]
                    == x["read"] + x["cast"]
                    == x["on"] + x["lostPosition"],
                    "missing comparison",
                )
                if x["n"]:
                    panels.append(
                        dict(grid=g, index=i, knowledge=mode, **x, rankEligible=False)
                    )
    return {"arrival": players, "attempts": panels, "payments": arrivals}


def bases(root):
    scene = read("adventure/adventure-aud.json", "/adventureData/0/data/4")
    spell = read("spells/spells-xphb.json", "/spell/350")
    require(
        "approach your missions on foot" in str(scene)
        and "in 10 minutes" in str(scene)
        and spell["name"] == "Teleport"
        and spell["range"]["distance"]["amount"] == 10
        and "Viewed once or described" in str(spell),
        "different destination",
    )
    return {
        "schema": "road-home-1",
        "rankEligible": False,
        "evidence": digest([scene, spell]),
        "prior": sha((road.PUBLIC / road.TAPE).read_bytes()),
        "clock": [sortie_return.walk_time(p) for p in ("fast", "normal", "slow")],
        "programs": {
            p.name: sha(p.read_bytes())
            for p in map(
                Path,
                (
                    __file__,
                    inventory.__file__,
                    inventory.travel.__file__,
                    sortie_return.__file__,
                ),
            )
        },
        "tape": sha((root / TAPE).read_bytes()),
    }


def publish(src, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "external",
    )
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=3) as f:
        for j in range(572):
            f.write((src / f"{j}.json").read_bytes() + b"\n")
    report = bases(out)
    report["files"] = [
        save(out, k, t, compress=k == "payments") for k, t in calculate(out).items()
    ]
    (out / "evidence.json").write_bytes(encode(report) + b"\n")


def verify(folder=PUBLIC):
    meta = json.loads((folder / "evidence.json").read_bytes())
    files = meta.pop("files")
    require(meta == bases(folder), "wrong rules or archive")
    results = calculate(folder)
    for (k, v), (f, n, code) in zip(results.items(), files, strict=True):
        require(
            f.split(".")[0] == k
            and n == len(v)
            and sha((folder / f).read_bytes()) == code
            and data(folder / f) == [{s: str(w) for s, w in t.items()} for t in v],
            "recheck " + k,
        )
    return sum(v["n"] for v in results["arrival"])


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 2:
        publish(*args)
    else:
        print(verify(*args))
