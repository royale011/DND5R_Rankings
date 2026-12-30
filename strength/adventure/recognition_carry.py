"""Check the grip, bag, form-dependent defences and path through the same encounter."""

from collections import Counter

from . import courier_audit as air
from . import courier_limit as mapcheck
from . import courier_report as earlier
from . import courier_sight as optics
from . import grid_policy as grid
from .courier_audit import FIRST, HOARD, HOME, STONE, G, W
from .field_profiles import require


def inspect(m, r, room):
    battle = room["room"]
    if not battle:
        return
    # Keep the live character's modifiers in the unshifted intervals.
    # Entering a new form does not turn earlier saves into owl saves.
    start = room["arrived"]
    roles = {e["role"]: e for e in battle["order"]}
    require(
        battle["initial"][0][:3] == [W, start["hp"], start["temp"]]
        and roles["courier"]["total"] == r["route"]["join"]["hero"]
        and all(
            roles[k]["face"]
            == optics.battle.face(r["seed"], k)
            == roles[k]["total"] - mod
            for k, mod in (("Sablewing", 12), ("Darkmantles", 3))
        ),
        "initiative or hit points changed",
    )
    windows = [e for e in room["events"] if e["op"] == "opposition"]
    seats = {row[0]: row[-1] for row in battle["initial"]}
    rolls = Counter()

    def die(tag, sides):
        rolls[tag] += 1
        return air.dice(r["seed"], tag, rolls[tag], sides)

    bonus = None
    shot = None
    for n, acting, event, *data in battle["tape"]:
        tag = f"{n}/{acting}/"
        if event == "flight":
            who, flight = data
            seats[who] = optics.battle.check_flight(flight, seats[who], m)
        if event == "breath":
            beam, hits, ds = data
            require(
                acting == "Sablewing"
                and hits == [W]
                and ds == [die(tag + "breath", 8) for _ in range(12)],
                "breath roll changed",
            )
            point = windows[n - 1]["point"]
            grid.consistent(
                point in beam["cells"]
                and optics.floor.span(m, beam["start"], point) <= 60,
                "out of range",
            )
            if windows[n - 1]["index"] > 2:
                view = optics.view(tuple(seats[acting]), tuple(point))
                grid.consistent(
                    view["center"]
                    and view["from"] == beam["origin"]
                    and view["start"] == beam["start"]
                    and beam["center"] == point,
                    "unmatched tunnel",
                )
            shot = sum(ds)
        if event == "cover":
            label, v = data
            a = windows[n - 1]
            grid.consistent(
                label in ("breath", "insects")
                and a["index"] > 2
                and v == optics.view(tuple(seats["Sablewing"]), tuple(a["point"]))
                and v["through"],
                "wrong cover",
            )
            bonus = v["bonus"]
        if event == "save" and data[0] == W and data[1] in ("breath", "insects"):
            _, source, stat, ds, mod, penalty, dc, passed, legend, bias = data
            window = windows[n - 1]
            base = 1 if window["shape"] else r["released"][0]["stats"][1]
            require(
                stat == 1
                and not legend
                and dc == (18 if source == "breath" else 17)
                and ds == [die(tag + W + "/" + source + "/save", 20) for _ in ds]
                and (window["index"] <= 2 or bonus is not None)
                and mod == base + (bonus or 0)
                and passed
                == ((max(ds) if bias > 0 else min(ds)) + mod - penalty >= dc),
                "wrong body or save",
            )
            if source == "breath":
                shot //= 2 if passed else 1
            bonus = None
        if event == "hit" and data[0] == W:
            _, source, amount, hp, after, temp, left = data
            require(
                after == max(0, hp - max(0, amount - temp))
                and left == max(0, temp - amount),
                "invalid buffer",
            )
            if source == "breath":
                require(shot == amount, "wrong breath result")
                shot = None
    require(bonus is None and shot is None, "unresolved exposure")


def verify(m, j, r):
    b = r["carrierTest"]
    room = b["room"]
    check = r["first"]
    party = r["released"]
    body = party[0]
    require(
        check["stop"] == "returned"
        and not check["faults"]
        and not b["rankEligible"]
        and not j[-1]["world"]["survey"]
        and j[0] == body["role"]
        and room["id"] == body["id"] == W
        and j[-1]["world"]["seed"] == r["seed"]
        and room["policy"] == "search"
        and all(
            x["where"] == HOME and "Dimension Door" not in x["prepared"] for x in party
        )
        and check["gem"]["holder"] == G
        and check["gem"]["at"] == HOME,
        "unqualified traveller",
    )
    ops = {}
    stock = body["wild"]
    held = packed = shaped = False
    picked = stashed = returned = sampled = None
    land = next((x for x in room["events"] if x["op"] == "land"), None)
    checked = next((x for x in room["events"] if x["op"] == "identify"), None)
    people = {x["id"]: HOME for x in party}
    gems = {FIRST: [HOME, G], STONE: [HOARD, None]}
    channels = set()
    trip = set()
    mounts = set()

    def inventory():
        return [[k, *item] for k, item in gems.items()]

    flags = {}
    for t, token, who, op, ch, start, to, changes in b["timeline"]:
        require(token not in ops and start <= t, "reused receipt")
        ops[token] = [t, who, op, ch, to, changes]
        if ch in ("bonus", "main", "free"):
            require((who, t, ch) not in channels, "double action")
            channels.add((who, t, ch))
        if op == "haul-sample":
            require(
                who == W
                and people[W] == HOME
                and gems[FIRST] == [HOME, G]
                and ch == "main",
                "borrowed sample",
            )
            sampled = t
        if op == "wing-shift":
            require(
                who == W and ch == "bonus" and stock > 0 and not held, "extra shape"
            )
            if picked and not shaped:
                require(
                    people[W] == HOARD and packed and stashed <= t and t >= picked + 6,
                    "early departure",
                )
                returned = t
            shaped = True
            stock -= 1
        if op == "wing-revert":
            require(
                who == W
                and shaped
                and ch == "bonus"
                and (
                    people[W] == HOME
                    or (people[W] == HOARD and land and land["at"] <= t and not picked)
                ),
                "improper dismissal",
            )
            shaped = False
        if op == "haul-pick":
            require(
                land
                and checked
                and sampled < checked["at"] <= land["at"] <= t
                and checked["token"]
                and ops[checked["token"]][2:4] == ["haul-check", "main"]
                and not shaped
                and who == W
                and ch in ("free", "main")
                and token == room["carry"]
                and not picked
                and changes == [[STONE, HOARD, HOARD, None, W]]
                and people[W] == HOARD,
                "illegal grip",
            )
            picked = t
            held = True
        if op == "stow" and who == W and picked:
            require(
                held and not shaped and ch in ("free", "main") and people[W] == HOARD,
                "improper stow",
            )
            held = False
            packed = True
            stashed = t
        if op == "haul-drop":
            require(
                held
                and not packed
                and not r["final"][0]["hp"]
                and changes == [[STONE, people[W], people[W], W, None]],
                "wrong drop",
            )
            held = False
        if op == "journey":
            if not trip:
                require(
                    b["before"] == inventory()
                    and all(x["hp"] and x["where"] == HOME for x in r["final"])
                    and packed
                    and not shaped
                    and returned
                    and all(x == HOME for x in people.values()),
                    "missing cargo",
                )
            require(
                who not in trip
                and start == b["depart"] < check["night"]
                and t == b["returned"] == start + 8400
                and to == "square",
                "late road",
            )
            trip.add(who)
        if op == "install":
            gem = FIRST if who == G else STONE
            require(
                people[who] == "vane"
                and trip == people.keys()
                and gem not in mounts
                and ch == "free"
                and changes == [[gem, "vane", "vane", who, None]],
                "false repair",
            )
            mounts.add(gem)
        for ident, old, new, prev, nxt in changes:
            if ident in people:
                require(
                    people[ident] == old and prev is None and nxt is None,
                    "teleported courier",
                )
                people[ident] = new
            else:
                require(
                    gems[ident] == [old, prev]
                    and (prev == nxt or op in ("haul-pick", "haul-drop", "install")),
                    "illegal transfer",
                )
                gems[ident] = [new, nxt]
        require(
            all(
                owner is None or people[owner] == where
                for where, owner in gems.values()
            ),
            "separated cargo",
        )
        # Opposition starts before a same-tick forced drop.
        if op != "haul-drop" and who == W:
            flags[t] = shaped, held, stock
    require(
        bool(picked) == bool(room["carry"])
        and stock == r["final"][0]["wild"]
        and b["after"] == inventory()
        and bool(trip) == b["installed"] == (mounts == gems.keys()),
        "missing change",
    )
    if not trip:
        require(
            b["depart"] is b["returned"] is None
            and b["before"] == inventory()
            and people == {x["id"]: x["where"] for x in r["final"]},
            "unrecorded crossing",
        )
    for ev in room["events"]:
        if ev["op"] == "opposition":
            last = max(time for time in flags if time <= ev["at"])
            require(
                (ev["shape"], ev["held"], ev["wild"]) == flags[last],
                "mismatched defence",
            )
        if ev["op"] == "pick":
            require(not ev["high"], "owl picked up stone")
    require(not held or r["final"][0]["hp"], "unconscious grip")
    air.movement(m, r, ops)
    grid.consistent(mapcheck.conflict(r) is None, "pursuer crossed wall")
    inspect(m, r, room)
    return {
        **earlier.summarize(r),
        "stowed": int(bool(packed)),
        "reshaped": int(bool(returned)),
    }


def should_renew(view, peak):
    if view["buffer"] or not view["charges"] or peak <= 0:
        return False
    return view["charges"] > 1 or view["hp"] <= peak


def damage(m, j, r):
    """Measure peak incoming loss, once, without reading the opponent's turn in advance."""
    air.check(m, j, r)
    optics.check(m, r)
    require(
        j[-1]["world"]["situation"]["cavern"]["reserve"] == 1,
        "different emergency policy",
    )
    courier = r["carrierTest"]
    records = r["route"]["deep"]["records"]
    receipts = {e[1]: e for e in courier["timeline"]}
    starts = {e["at"]: e for e in courier["room"]["events"] if e["op"] == "opposition"}
    above = changed = peak = 0
    spent = set()
    for item in records:
        view = item["view"]
        choice = item["choice"]
        t = item["at"]
        # The previous interval ended before this turn's actions.
        begin = starts.get(t - 6)
        if begin:
            loss = begin["hp"] + begin["temp"] - view["hp"] - view["buffer"]
            require(loss >= 0, "unobserved healing")
            peak = max(peak, loss)
        actual = max(view["peak"], peak)
        renew = should_renew(view, actual)
        original = should_renew(view, view["peak"])
        require(
            choice["knownPeak"] == actual
            and choice["earlierRenew"] == original
            and choice["renew"] == renew == bool(item["renew"]),
            "wrong emergency signal",
        )
        above += int(actual > view["peak"])
        if renew:
            token = item["renew"]
            require(
                token not in spent
                and receipts[token][:5] == [t, token, W, "wing-shift", "bonus"],
                "renewal unpaid",
            )
            spent.add(token)
            changed += int(not original)
    require(
        r["released"][0]["wild"] - r["final"][0]["wild"]
        == len(spent) + 1
        == sum(x[3] == "wing-shift" for x in courier["timeline"]),
        "reused shape",
    )
    return {
        **earlier.summarize(r),
        "learned": int(above > 0),
        "adjusted": int(changed > 0),
    }
