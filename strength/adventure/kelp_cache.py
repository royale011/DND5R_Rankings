"""S18 after the crabs. A floor key, the chest lid, four doses and reaching dry land are separate events."""

import json
import sys
from collections import defaultdict
from dataclasses import dataclass, replace
from fractions import Fraction as F
from functools import lru_cache
from itertools import product
from pathlib import Path

from strength.adventure import (
    frozen_note,
    grid_policy,
    party_edition,
)
from strength.adventure import patient_delivery as cure
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode, verify_bundle

PUBLIC = ROOT / "docs/work-notes/kelp-20261226"
WATER = (4, 4, 4, 3, 3, 2, 1, 1, 1, 1)
# Five-foot centres from the west (top) of map 5.10. The camera does not
# tell us which of the ten sites against the far wall contains the lock.
PINS = {
    "9/2/2": "8042ceb84b9e66c8d975381529d0fde34844786b4e2882fff6a9a0407917b68f",
    "9/2/6": "d343bca14cc1d8cb8736acc664ed5bb2d99fc03305aeccedc7b97441bf714b25",
    "9/2/8": "60feb15cf27fab08082ff19ed670f3044eddd97678b06581a0680961404e1c2a",
    "11/4": "888cb42f8f0ed8d1e89d28c2af5e5279c96a78e062b9836d743cc12d49882914",
    "11/5": "f8e28867839e168d9c5771f39baf90651a1587e20e677dce69799ac8ab49e5f0",
    "9/1/3/1": "ee6146c877203de7c4f57ae4d686a57c6cc8f91a7841643da961bca26e3cae37",
}
PACKS = {
    True: "af481506f3636ecebdccccd72188527cb05cc78c7919df93d2156c5fb3f85bfa",
    False: "e413a4676756bcec7432b05582a4b559ae269db5699a57d6040ce097eca89cfe",
}


def check():
    cure.sources()
    frozen_note.evidence()
    for link, h in PINS.items():
        require(
            digest(
                read(
                    "adventure/adventure-fs.json",
                    "/adventureData/0/data/0/entries/" + link.replace("/", "/entries/"),
                )
            )
            == h,
            "different chamber",
        )
    require(
        digest(read("spells/spells-xphb.json", "/spell/217"))
        == "4fbd882a1a83e36c5ccfaa579f86841bf380603ee358a84d20bc2134bf313c24",
        "Mage Hand changed",
    )
    for i, h in [
        (53, "db82f92442e925d4bd535dfa9836d85adb2710e5c1575d6bfbdee9b886349f8b"),
        (217, "4b36d1ad5b0f2a9dd3e3d15533a49588ac6bdee201d6df8d697377bc8a742428"),
    ]:
        require(
            digest(read("variantrules.json", f"/variantrule/{i}")) == h,
            "changed movement",
        )
    return {
        "rankEligible": False,
        "program": sha(Path(__file__).read_bytes()),
        "sources": PINS,
        "calendar": sha((cure.PUBLIC / "evidence.json").read_bytes()),
    }


def caster(root, enabled):
    selections = {
        "Wizard:2:0:0:0:0": [
            "Fire Bolt|XPHB",
            "Minor Illusion|XPHB",
            "Mage Hand|XPHB" if enabled else "Message|XPHB",
        ],
        "Bard:2:0:0:0:0": [
            "Vicious Mockery|XPHB",
            "Mage Hand|XPHB" if enabled else "Minor Illusion|XPHB",
        ],
    }
    path = party_edition.build(root, list(selections), cantrip_choices=selections)
    require(path.name == PACKS[enabled], "wrong party")
    verify_bundle(path, path.name)
    proofs = []
    for who, c in json.loads((path / "packet.json").read_bytes())["selections"].items():
        g = [
            v
            for v in c["access"]["planner"]["grants"]
            if v["resource"] == "Mage Hand"
            and v["acquisition"] == "acquired"
            and v["route"] == "direct"
        ]
        p = c["profile"]
        require(
            len(g) == int(enabled) and p["speed"] == 30 and p["save"][2] == 2,
            "different card",
        )
        proofs.append(
            {
                "profile": who,
                "packet": path.name,
                "perception": 10 + p["skills"][5],
                "acquired": bool(g),
                "grant": g[0]["id"] if g else "",
                "rankEligible": False,
            }
        )
    return proofs


def reach(mode, col, shift=0):
    require(
        mode in grid_policy.MODES
        and type(col) is int
        and 0 <= col < 10
        and shift in (-1, 0, 1),
        "unknown square",
    )
    wet = max(1, min(6, WATER[col] + shift))
    # Distances from nearest same-file dry square to a lock at the bottom.
    # shift < 0 means one additional row under water.
    steps = 7 - wet
    return steps, 5 * steps


def geometry(mode, k, v):
    col, shift = k
    wet = max(1, min(6, WATER[col] + shift))
    start = (col, wet - 1, 0)
    end = (col, 6, -1)
    for a, b in ((start, end), (end, start)):
        x, y, z = sorted(abs(j - i) for j, i in zip(a, b, strict=True))
        grid_policy.consistent(
            v == (z, 5 * (z + (y // 2 if mode == "alternating" else 0))), "lock depth"
        )
        grid_policy.consistent(v[1] <= 30 and x == 0, "outside reach")


def magic(
    *,
    paid,
    range_ft,
    visible,
    key,
    open_chest=False,
    known_operation=False,
    lid=True,
    weight=None,
    free=True,
):
    """Each fresh casting or control is a paid Magic action. Lift one dose at a time.
    No chance to pick a lock, target unobserved contents or take the lid for granted.
    """
    require(
        all(
            type(v) is bool
            for v in (paid, visible, key, open_chest, known_operation, lid, free)
        )
        and type(range_ft) is int
        and range_ft > 0,
        "unknown cast",
    )
    if not paid or not free or not visible or range_ft > 30:
        return ()
    if weight is None or not (0 < weight <= 10):
        return ()
    events = []
    if not open_chest:
        if not (key and known_operation and lid):
            return ()
        # Interaction with a previously supplied key, not opening a locked container.
        events.extend(("cast-and-take-key", "carry-and-unlock", "open-lid"))
    for i in range(4):
        # On the following action move back and deposit the dose on shore.
        # Stop and cast anew before a full minute; nothing is in transit then.
        if len(events) == 9:
            events.append("replace-empty-hand")
        events.extend(
            (
                ("cast-and-take" if not events else "take") + str(i + 1),
                "deposit" + str(i + 1),
            )
        )
    return tuple(events)


@dataclass(frozen=True)
class State:
    at: int = 0
    exhaustion: int = 0
    attempts: int = 0
    opened: bool = False
    doses: int = 0
    out: bool = False


@lru_cache(None)
def check_roll(bonus, dc):
    return F(sum(i + bonus >= dc for i in range(1, 21)), 20)


def walk(q, budget, price):
    # Only step onto the shore with the last five feet.
    while q.at > 0 and budget >= (5 if q.at == 1 else price):
        budget -= 5 if q.at == 1 else price
        q = replace(q, at=q.at - 1)
    return q


def action(q, steps, access, relay, cost, tries, limit, quick):
    v = max(0, 30 - 5 * q.exhaustion)
    if q.out or q.exhaustion >= limit:
        if quick and not q.out and q.opened and q.at == steps and not relay and v >= 5:
            q = replace(q, doses=min(4, q.doses + 1))
        yield walk(replace(q, out=True), v * 2, cost), F(1)
        return
    # Stand over the embedded chest. Count every five feet in water.
    movement = (steps - q.at) * cost
    if movement > v:
        new = q.at + min(steps - q.at, 2 * v // cost)
        free = int(quick and new == steps and q.opened and not relay)
        yield replace(q, at=new, doses=q.doses + free, out=q.doses + free == 4), F(1)
        return
    q = replace(q, at=steps)
    if not q.opened:
        good = (
            F(1)
            if access == "key"
            else check_roll(
                (5 if access == "tools" else 3) - 2 * q.exhaustion,
                15 if access == "tools" else 18,
            )
        )
        q = replace(q, attempts=q.attempts + 1)
        # One action to unlock and one object interaction to open the lid.
        # The diver cannot take four doses as part of the same interaction.
        if good:
            success = replace(q, opened=True, out=relay)
            yield walk(success, v - movement, cost) if relay else success, good
        if good < 1:
            abort = q.attempts >= tries
            yield (
                walk(replace(q, out=True), v - movement, cost) if abort else q,
                1 - good,
            )
        return
    # One free interaction and one Utilize action; each dose goes in a carried pouch.
    quantity = min(4, q.doses + 2)
    nxt = replace(q, doses=quantity, out=quantity == 4)
    yield walk(nxt, v, cost) if nxt.out else nxt, F(1)


@lru_cache(None)
def solve(
    steps,
    access,
    relay,
    *,
    swim=True,
    tries=3,
    limit=2,
    opened=False,
    bank=0,
    quick=True,
    con=None,
):
    require(
        type(steps) is int
        and 1 <= steps <= 6
        and access in ("tools", "key", "force")
        and type(opened) is type(quick) is bool
        and type(bank) is int
        and 0 <= bank < 4
        and (not bank or opened)
        and (con is None or type(con) is int and con in (2, 3))
        and type(swim) is bool
        and type(relay) is bool
        and type(tries) is int
        and 1 <= tries <= 10
        and type(limit) is int
        and 1 <= limit <= 5,
        "bad crossing",
    )
    # Starts on land. A creature with a swimming speed does not ignore kelp.
    cost = 15 if swim else 10
    if con is None:
        con = 3 if access == "force" else 2
    live = {State(opened=opened, doses=bank): F(1)}
    tally = defaultdict(F)
    for turn in range(1, 31):
        pending = defaultdict(F)
        for st, mass in live.items():
            risk = 1 - check_roll(con - 2 * st.exhaustion, 10) if st.at else 0
            tally["saves"] += mass * int(bool(st.at))
            for z, p in ((0, 1 - risk), (1, risk)):
                if not p:
                    continue
                q = replace(st, exhaustion=st.exhaustion + z)
                share = mass * p
                if q.exhaustion == 6:
                    tally["dead"] += share
                    continue
                for end, w in action(
                    q, steps, access, relay, cost, tries, limit, quick
                ):
                    x = share * w
                    if end.out and not end.at:
                        tally["ashore"] += x
                        tally["tired"] += x * int(end.exhaustion > 0)
                        if end.opened:
                            tally["unlocked"] += x
                        if end.doses == 4:
                            tally["four"] += x
                        elif end.opened and relay:
                            require(
                                len(
                                    magic(
                                        paid=True,
                                        range_ft=steps * 5,
                                        visible=True,
                                        key=False,
                                        open_chest=True,
                                        weight=1,
                                    )
                                )
                                == 8,
                                "unverified handoff",
                            )
                            tally["four"] += x
                        else:
                            tally["short"] += x
                            tally[
                                ("open" if end.opened else "locked") + str(end.doses)
                            ] += x
                    else:
                        pending[end] += x
        live = pending
        if not live:
            break
    tally["unresolved"] = sum(live.values(), F())
    require(
        tally["ashore"] + tally["dead"] + tally["unresolved"] == 1
        and tally["four"] + tally["short"] == tally["ashore"],
        "lost diver",
    )
    return {
        k: tally[k]
        for k in (
            "four",
            "unlocked",
            "short",
            "ashore",
            "tired",
            "dead",
            "unresolved",
            "saves",
            "open0",
            "open1",
            "open2",
            "open3",
            "locked0",
        )
    }


@lru_cache(None)
def relief(steps, access, relay, *, swim=True, limit=2, quick=True):
    # A different, still well teammate takes over once the first is safely
    # on land. No retry from inside the chest, no second copy of the key.
    first = solve(steps, access, relay, swim=swim, limit=limit, quick=quick)
    nxt = "tools" if access == "force" else "key" if access == "key" else "force"
    four = first["four"]
    saves = first["saves"]
    dead = first["dead"]
    tired = first["tired"]
    attempts = F()
    for opened, n in [(False, 0), *((True, i) for i in range(4))]:
        chance = first[("open" if opened else "locked") + str(n)]
        if not chance:
            continue
        require(not (relay and opened), "duplicate hand action")
        second = solve(
            steps,
            nxt,
            relay,
            swim=swim,
            limit=limit,
            opened=opened,
            bank=n,
            quick=quick,
            con=2 if access == "force" else 3,
        )
        attempts += chance
        four += chance * second["four"]
        saves += chance * second["saves"]
        dead += chance * second["dead"]
        tired += chance * second["tired"]
    require(
        attempts == first["short"] and first["four"] <= four <= 1 and 0 <= tired <= 2,
        "bad exchange",
    )
    return {
        "once": first["four"],
        "second": attempts,
        "netFour": four,
        "totalSaves": saves,
        "returnedTired": tired,
        "deadDuringTrip": dead,
    }


def measurements(teams):
    batch = {
        m: {(i, j): reach(m, i, j) for i, j in product(range(10), (-1, 0, 1))}
        for m in grid_policy.MODES
    }
    grid = grid_policy.choose(batch, geometry)
    layouts = []
    rows = []
    for mode, sites in batch.items():
        for (col, shift), (depth, feet) in sites.items():
            layouts.append(
                {
                    "mode": mode,
                    "file": col + 1,
                    "shift": shift,
                    "wetSquares": depth,
                    "rangeFeet": feet,
                    "rankEligible": False,
                }
            )
    for steps, access, relay, swim, limit in product(
        range(1, 7), ("key", "force", "tools"), (False, True), (False, True), (2, 4)
    ):
        result = solve(steps, access, relay, swim=swim, limit=limit)
        rows.append(
            dict(
                steps=steps,
                access=access,
                handAfterOpening=relay,
                swimming=swim,
                withdrawAt=limit,
                **result,
                rankEligible=False,
            )
        )
    interactions = []
    for card in teams:
        for view, known, lid, ready in product((False, True), repeat=4):
            events = magic(
                paid=card["acquired"],
                range_ft=30,
                visible=view,
                key=True,
                open_chest=ready,
                known_operation=known,
                lid=lid,
                weight=1,
            )
            interactions.append(
                {
                    "actor": card["profile"],
                    "acquired": card["acquired"],
                    "detailVisible": view,
                    "keyAllowed": known,
                    "canOpenLid": lid,
                    "alreadyOpen": ready,
                    "actions": len(events),
                    "drinksDelivered": 0,
                    "steps": " / ".join(events),
                    "rankEligible": False,
                }
            )
    return grid, {
        "cards": teams,
        "locations": layouts,
        "water": rows,
        "relief": [
            dict(
                steps=n,
                access=access,
                handAfterOpening=relay,
                swimming=swim,
                withdrawAt=limit,
                quick=quick,
                **relief(n, access, relay, swim=swim, limit=limit, quick=quick),
                rankEligible=False,
            )
            for n, access, relay, swim, limit, quick in product(
                range(1, 7),
                ("key", "tools", "force"),
                (False, True),
                (False, True),
                (2, 4),
                (True, False),
            )
        ],
        "operations": interactions,
    }


def build(root, out):
    require(
        not any(t.resolve().is_relative_to(ROOT.resolve()) for t in (root, out)),
        "external workspace",
    )
    meta = check()
    out.mkdir()
    grid, groups = measurements(
        [v for enabled in (True, False) for v in caster(root / str(enabled), enabled)]
    )
    meta.update(
        grid=grid, tables=[save(out, name, rows) for name, rows in groups.items()]
    )
    (out / "evidence.json").write_bytes(encode(meta))
    return meta


def review():
    stored = json.loads((PUBLIC / "evidence.json").read_bytes())
    require(
        check() | {"grid": stored["grid"], "tables": stored["tables"]} == stored,
        "wrong code",
    )
    require(stored["grid"]["primary"] in grid_policy.MODES, "unmeasured")
    names = {"water.csv", "relief.csv", "cards.csv", "locations.csv", "operations.csv"}
    for f, n, h in stored["tables"]:
        require(
            f in names
            and n == len(cure.registry.data(PUBLIC / f))
            and sha((PUBLIC / f).read_bytes()) == h,
            "wrong table",
        )
        names.remove(f)
    require(not names, "missing records")


if __name__ == "__main__":
    review() if len(sys.argv) == 1 else build(*map(Path, sys.argv[1:]))
