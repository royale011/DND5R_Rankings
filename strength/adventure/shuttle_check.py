"""Validate a branch against the exact first return and the opportunities that follow."""

from collections import Counter

from . import backup_audit as entrance
from . import backup_battle as battle
from . import draw_cove_report as rolls
from . import grid_policy as grid
from . import shore_check as medical
from . import split_audit as field
from .contest_audit import (
    DD,
    DRAGON,
    ENTRY,
    MONSTERS,
    NIGHT,
    PADS,
    check_flight,
    distance,
    face,
)
from .field_profiles import require

W, G = "wizard", "cleric"
CREW = {"rogue", "warlock"}
HOME = {"wizard": [380, 465, 0], "cleric": [375, 465, 0]}
PADS_OUT = [[380, 470, 0], [375, 470, 0]]


def jumps(row):
    return [e for e in row["relief"]["ledger"] if e["key"] == "jump"]


def snapshot(row, person):
    return next(v[1:6] for v in row["stopEvidence"]["people"] if v[0] == person)


def signal_point(row):
    """Referee-only classification. Do not pass to the party's controller."""
    tape = row["battle"]["combat"]["tape"]
    party = next(t[4] for t in tape if t[2] == "split" and t[3] == "cove")
    (other,) = CREW - {party[1]}
    hp = None
    dead = False
    for i, (n, owner, k, *args) in enumerate(tape):
        if k == "split" and args[0] == "cove":
            return i, other, hp, dead
        if k == "round":
            v = next(t for t in args[1] if t[0] == other)
            hp, dead = v[1], v[3]
        if not args or args[0] != other:
            continue
        if k == "hit":
            hp = args[4]
            dead = args[2] - args[3] >= (73 if other == "warlock" else 64)
        if k == "heal":
            hp = args[-1]
        if k == "death":
            hp, dead = args[2], args[5]
        if k == "injury":
            dead = args[-1]
        if k == "air" and args[1] >= 6:
            dead = True
            hp = 0
    raise ValueError("missing departure")


def starting(row, old, mode, guard=None):
    x = row["shuttle"]
    s = x["terms"]
    n, k, hp, dead = signal_point(old)
    c = row["battle"]["combat"]
    prior = old["battle"]["combat"]
    require(
        all(
            row[key] == old[key]
            for key in (
                "seed",
                "mode",
                "label",
                "roster",
                "victims",
                "fire",
                "checks",
                "ready",
                "peer",
                "knowledge",
                "approach",
                "opening",
                "gestures",
                "travel",
                "exchanges",
            )
        )
        and c["initial"] == prior["initial"]
        and c["order"] == prior["order"]
        and c["tape"][: n + 2] == prior["tape"][: n + 2]
        and row["battle"]["started"] == old["battle"]["started"],
        "first intervention was rewritten",
    )
    actions = jumps(row)
    front = jumps(old)
    require(
        len(front) == 2
        and actions[:2] == front
        and (
            len(actions) in (3, 4)
            or len(actions) == 2
            and row.get("cue", {}).get("plan") == "silence"
        )
        and actions[1]["at"] == s["start"]
        and s["first"] == front[1]["ids"][1]
        and s["other"] == k
        and s["id"] == front[1]["id"]
        and s["episode"] == front[0]["at"]
        and s["round"] == prior["tape"][n][0]
        and s["start"] == row["battle"]["started"]["at"] + 6 * (s["round"] - 1),
        "wrong rendezvous",
    )
    permits = medical.intended(row)
    require(
        len(permits) == 2
        and x["permits"] == permits
        and {t["who"] for t in permits} == CREW
        and row["rally"]["first"] == old["rally"]["first"]
        and row["rally"]["first"]["ability"]["slots"] == s["slots"]
        and s["slots"][3:] == [0, 2, 0, 0, 0, 0]
        and row["rally"]["first"]["ability"]["doors"]
        and row["rally"]["first"]["ability"]["hp"] == s["hp"] > 0,
        "different offer or spell reserve",
    )
    require(
        s["order"] == order(row, guard)
        and row["backup"]["order"] == "standard"
        and row["relief"]["mission"]["again"] == x["launch"]
        and x["launch"] >= s["start"] + 6,
        "new action before caster's turn",
    )
    grid.consistent(
        row["mode"] == mode and row["backup"]["route"]["basis"] == "seen-via-eye",
        "unknown return route",
    )
    return n, k, hp, dead


def order(r, guard=None):
    people = [
        {
            **v,
            "id": {"pilot": "warlock", "guide": "rogue", "second": "wizard"}[v["role"]],
        }
        for v in r["battle"]["combat"]["order"]
        if v["role"] in ("pilot", "guide", "second")
    ]
    val = face(r["seed"], "guard") if guard is None else guard
    require(type(val) is int and 1 <= val <= 20, "invalid guard roll")
    people.append(
        {"id": G, "role": "guard", "index": 5, "face": val, "mod": 2, "total": val + 2}
    )
    return sorted(people, key=lambda e: (-e["total"], e["index"]))


def travel(row, mode):
    actions = jumps(row)
    events = {k[3]: k for k in row["outside"] if k[2] == "split-jump"}
    if "released" in row.get("cue", {}):
        ((at, actor, token, _, kind, *_),) = row["opportunities"][1:]
        events[token] = [
            at,
            actor,
            kind,
            token,
            [
                [e[k] for k in ("id", "from", "at", "oldHolder", "holder")]
                for e in row["opportunities"][1][-1]
            ],
        ]
    require(
        len(events)
        == len(actions)
        == len([k for k in row["outside"] if k[2] == "split-jump"])
        + int("released" in row.get("cue", {})),
        "missing or duplicate jump",
    )
    for i, j in enumerate(actions):
        inbound = i % 2 == 0
        ids = j["ids"]
        require(
            j["rank"] == (4 if i < 2 else 5)
            and ids[0] == W
            and j["to"] == (ENTRY if inbound else "cove")
            and j["id"] in events
            and (
                i == 0
                or j["at"]
                >= (row["shuttle"]["launch"] if i == 3 else actions[i - 1]["at"]) + 6
            ),
            "chained spell without action",
        )
        time, who, _, _, changes = events[j["id"]]
        require(
            time == j["at"]
            and who == W
            and (
                ids == [W]
                if inbound
                else len(ids) <= 2
                and (
                    len(ids) == 1
                    or ids[1] == row["shuttle"]["terms"]["first" if i == 1 else "other"]
                )
            ),
            "unexpected passenger",
        )
        grid.consistent(
            j["offset"] == (entrance.IN if inbound else entrance.OUT)
            and field.grid.span(j["offset"], mode) == j["feet"] <= 500
            and j["obstructed"] == (inbound and field.on_entry(j, PADS["second"]))
            and (not j["occupants"] or inbound),
            "occupied landing or inconsistent distance",
        )
        if j["obstructed"]:
            require(
                not changes
                and len(j["rolls"]) == 4
                and all(1 <= v <= 6 for v in j["rolls"]),
                "unpaid obstruction",
            )
        else:
            require(
                not j["rolls"]
                and all(
                    any(
                        t[:3] == [p, "cove" if inbound else ENTRY, j["to"]]
                        for t in changes
                    )
                    for p in ids
                ),
                "missing physical relocation",
            )
    costs = list(actions)
    if row.get("cue"):
        held = row["cue"]
        charge = {"at": held["at"], "ids": [W], "rank": 5}
        costs[2:3] = [charge]
    else:
        require(
            actions[2]["at"] == row["shuttle"]["launch"],
            "late movement without a trigger",
        )
    entrance.raid.check_payment(row, relief={"jumps": costs})
    entrance.trip(mode, row, {"jumps": actions})
    require(
        sum(row["slots"][0][5][3:]) == 4 - len(costs), "a spent return slot reappeared"
    )


def check_clock(row, mode):
    """Merge the two locations in existing initiative order. Roll death saves
    on the owner's actual turn and clinical checks by actor, patient, ordinal."""
    x = row["shuttle"]
    s = x["terms"]
    by = {v["id"]: i for i, v in enumerate(s["order"])}
    land = x["landings"]
    trips = jumps(row)
    returns = [v for v in trips if v["to"] == "cove" and len(v["ids"]) == 2]
    require(
        len(returns) == len(land) in (1, 2) and not x.get("collision"),
        "unaccounted patient or collision",
    )
    receipts = {v[3]: v for v in x["proof"]}
    require(len(receipts) == len(x["proof"]), "duplicated receipt")
    guest = {}
    positions = dict(HOME)
    for n, (record, journey) in enumerate(zip(land, returns, strict=True)):
        person = record["id"]
        positions[person] = record["point"]
        offer = next(p for p in x["permits"] if p["action"] == record["grant"])
        require(
            person == offer["who"] == journey["ids"][1]
            and record["when"] == journey["at"]
            and offer["at"] <= journey["at"]
            and journey["id"] == record["token"]
            and not record["state"][1],
            "different permission",
        )
        grid.consistent(
            positions[person] == PADS_OUT[n]
            and distance(positions[person], HOME[W], mode) == 5
            and len(set(map(tuple, positions.values()))) == len(positions),
            "invalid shore occupancy",
        )
        guest[person] = record
    initial = {p: dict(t) for p, t in guest.items()}
    events = x["dock"]
    log = Counter()
    states = {p: t["state"] for p, t in initial.items()}
    visits = {p: [] for p in guest}
    spent = set()
    previous = None
    # Independent couriers depart at the start of a combat round; the
    # group's return after combat is processed after the dock has settled.
    departures = {v["by"]: v["departure"] for v in row["rally"]["trips"]}
    require(
        all(id0 in departures or at >= x["end"] for id0, at, _, _ in row["road"]),
        "unconfirmed passenger on road",
    )

    def present(person, when, rank):
        if person in departures and departures[person] <= when:
            return False
        if person == G:
            return True
        if person == W:
            return when < x["launch"] or (len(trips) == 4 and when >= trips[3]["at"])
        return (when, rank) > (guest[person]["when"], by[W])

    def unsettled(p):
        return not any(states[p][:3])

    for e in events:
        id0 = e["by"]
        when = e["at"]
        slot = (when, by[id0])
        require(
            (when - s["start"]) % 6 == 0
            and s["start"] <= when <= x["end"] < NIGHT
            and slot > (s["start"], by[W])
            and (previous is None or previous < slot)
            and present(id0, *slot)
            and (when, id0) not in spent,
            "action from the wrong place or turn",
        )
        spent.add((when, id0))
        previous = slot
        if e["kind"] == "death":
            p = id0
            n = s["round"] + (when - s["start"]) // 6
            d = rolls.face(row["seed"], f"{n}/{p}/{p}/death", 1)
            require(
                e["die"] == d
                and e["round"] == n
                and states[p] == e["before"]
                and unsettled(p),
                "unverified save",
            )
            states[p] = medical.after_save(states[p], d)
        else:
            require(id0 in (W, G) and e["action"] in receipts, "unknown caregiver")
            t, actor, kind, _, channel, moves = receipts.pop(e["action"])
            require(
                t == when
                and actor == id0
                and channel == "main"
                and (id0 != W or when not in [j["at"] for j in trips]),
                "double payment",
            )
            if e["kind"] == "collect":
                p = e["from"]
                item = e["item"]
                require(
                    kind == "shuttle-take"
                    and not states[p][0]
                    and present(p, *slot)
                    and moves == [[item, "cove", "cove", p, id0]]
                    and item in field.GEMS,
                    "unpaid change of custody",
                )
                grid.consistent(
                    distance(positions[id0], positions[p], mode) <= 5, "out of reach"
                )
                continue
            p = e["id"]
            require(
                present(p, *slot)
                and kind == "shuttle-aid"
                and not moves
                and states[p] == e["before"]
                and unsettled(p),
                "phantom patient",
            )
            grid.consistent(
                distance(positions[id0], positions[p], mode) <= 5, "remote help"
            )
            log[id0, p] += 1
            d = rolls.face(row["seed"], f"shore/medicine/{id0}/{p}", log[id0, p])
            require(d == e["face"] and e["mod"] == 1, "different Medicine check")
            if d + 1 >= 10:
                states[p] = [0, False, True, 0, 0]
        require(states[p] == e["after"], "unearned recovery")
        visits[p].append((when, states[p], id0))
    for actor, rec in guest.items():
        expected = rec["when"] + 6 * int(by[actor] < by[W])
        for when, _, kind in visits[actor]:
            if kind == actor:
                require(expected == when, "skipped death save")
                expected += 6
        require(
            rec["end"] == states[actor] == snapshot(row, actor)
            and not unsettled(actor),
            "unstable patient abandoned",
        )
    transfer = x.get("given")
    if transfer:
        require(
            transfer["offered"] == transfer["passed"] == list(field.GEMS)
            and len(receipts) == 2,
            "not both items",
        )
        for i, e in enumerate(receipts.values()):
            t, giver, op, _token, channel, moves = e
            require(
                t == transfer["at"]
                and giver == W
                and op == "give"
                and channel == ("free" if i == 0 else "main")
                and moves == [[field.GEMS[i], "cove", "cove", W, G]]
                and (t, W) not in spent
                and t < x["launch"],
                "unearned second interaction",
            )
        grid.consistent(distance(HOME[W], HOME[G], mode) == 5, "guard out of reach")
    else:
        require(not receipts, "missing order")
    return visits


def check_plan(row, events):
    x = row["shuttle"]
    s = x["terms"]
    who = s["first"]
    party = {v["id"]: i for i, v in enumerate(s["order"])}
    arrivals = row["rally"]["arrivals"]
    require(
        arrivals and len(x["orders"]) > 0 and x["orders"][-1]["choice"] == "return",
        "incomplete decision",
    )
    give = [t["id"] for t in arrivals[0]["objects"] if t["holder"] == W]
    gave = False
    for i, e in enumerate(x["orders"], 1):
        at = s["start"] + 6 * i
        state = x["landings"][0]["state"]
        for clock, after, kind in events[who]:
            if clock < at or clock == at and party[kind] < party[W]:
                state = after
        critical = not any(state[:3])
        expected = {
            "plan": x["plan"],
            "ready": True,
            "remaining": 2,
            "booked": True,
            "urgent": critical,
            "handOff": bool(give),
            "canSpend": not gave,
            "deadline": True,
        }
        require(
            e == {"at": at, "check": expected, "give": give, "choice": e["choice"]}
            and at + 6 < NIGHT,
            "outside knowledge or unpaid time",
        )
        action = (
            "help"
            if x["plan"] == "secure" and critical
            else "give" if give and x["plan"] != "rush" else "return"
        )
        require(
            e["choice"] == action and (action == "return") == (at == x["launch"]),
            "unplanned commitment",
        )
        if action == "help":
            require(
                any(
                    a["at"] == at and a["kind"] == "medicine" and a["by"] == W
                    for a in x["dock"]
                ),
                "absent treatment",
            )
        if action == "give":
            require(
                x["given"]["at"] == at and x["given"]["offered"] == give,
                "deferred handoff",
            )
            give = []
            gave = True
    require(gave == ("given" in x), "changed transfer")
    if "cue" not in row:
        return
    held = row["cue"]
    proof = row["opportunities"]
    t = x["launch"]
    require(
        held["at"] == t
        and held["claim"]["spell"] == DD
        and held["claim"]["rank"] == 5
        and held["focus"] == "shuttle:held-door"
        and held["point"] == list(PADS["second"])
        and [t, W, DD, 5, "main", held["source"]] in row["paid"]
        and held["heldSlots"] == [*s["slots"][:4], 1, 0, 0, 0, 0]
        and proof[0]
        == [
            t,
            W,
            held["source"],
            "main",
            "shuttle-ready",
            None,
            held["heldSlots"],
            held["heldSlots"],
            [],
        ],
        "missing prepaid spell",
    )
    require(held["round"] == s["round"] + (t - s["start"]) // 6, "different round")
    if held["plan"] == "silence":
        require(
            held["expired"] == t + 6
            and "signal" not in held
            and "released" not in held
            and len(proof) == 1
            and len(jumps(row)) == 2
            and row["relief"]["mission"]["state"] == "expired",
            "spurious release",
        )
        return
    i = int(party[G] < party[W])
    released = held["released"]
    when = t + 6 * i
    require(
        held["signal"]
        == {
            "at": when,
            "held": t,
            "earlier": bool(i),
            "round": i,
            "actor": G,
            "guardPresent": True,
            "react": True,
            "focused": True,
            "word": "covered",
        }
        and all(
            g[0] != G
            or g[1] > when
            or (
                g[1] == when == x["end"] and int(g[3][1:]) > int(released["action"][1:])
            )
            for g in row["road"]
        )
        and released["at"] == when == jumps(row)[2]["at"]
        and released["react"] is False
        and released["afterSlots"] == held["heldSlots"]
        and released["round"] == held["round"] + i
        and len(proof) == 2
        and released["opportunity"] == "guard-confirmed-" + held["source"]
        and proof[1][:8]
        == [
            when,
            W,
            released["action"],
            "reaction",
            "shuttle-release",
            released["opportunity"],
            held["heldSlots"],
            held["heldSlots"],
        ],
        "release outside the opportunity",
    )


def cargo(r, previous):
    x = r["shuttle"]
    s = x["terms"]
    t = s["start"]
    road = {v[0]: v[1:] for v in r["road"]}
    flights = jumps(r)
    receipts = {v[3]: v for v in x["proof"]}
    require(len(road) == len(r["road"]), "double courier")
    for gem, item, old in zip(
        field.GEMS, r["port"]["items"], previous["port"]["items"], strict=True
    ):
        chain = item["custody"]
        earlier = [
            v
            for v in old["custody"]
            if v[1] < t or (v[1] == t and v[3] == ENTRY and v[2] in ("take", "give"))
        ]
        require(
            chain[: len(earlier)] == earlier and item["taken"] == old["taken"],
            "changed prior cargo",
        )
        owner = earlier[-1][4] if earlier else None
        last = earlier[-1][0] if earlier else -1
        begin = finish = mounted = carrier = None
        for ix, when, act, dest, by in chain[len(earlier) :]:
            require(ix > last and mounted is None, "untracked custody")
            last = ix
            if act == "split-jump":
                require(
                    by == owner
                    and any(
                        j["at"] == when
                        and j["to"] == dest
                        and by in j["ids"]
                        and not j["obstructed"]
                        for j in flights
                    ),
                    "lost cargo jump",
                )
            elif act in ("give", "shuttle-take"):
                require(
                    any(
                        a == when
                        and who == (owner if act == "give" else by)
                        and k == act
                        and moved == [[gem, "cove", "cove", owner, by]]
                        for a, who, k, _, _, moved in receipts.values()
                    ),
                    "wrong handoff",
                )
            elif act == "journey":
                require(
                    by == owner
                    and dest == "square"
                    and by in road
                    and road[by][0] < NIGHT
                    and when == road[by][1] == road[by][0] + 7200,
                    "unfunded journey",
                )
                begin, finish, carrier = road[by][0], when, by
            elif act == "install":
                require(
                    finish is not None
                    and when >= finish
                    and dest == "vane"
                    and by is None
                    and carrier == owner,
                    "unverified return",
                )
                mounted = when
            elif act == "move":
                require(
                    by == owner and dest == "vane" and finish is not None,
                    "wrong location",
                )
            elif act == "end-sapphire-hand":
                require(
                    owner == "sapphire-hand" and by is None and dest == "B13-hoard",
                    "wrong dropped gem",
                )
            elif act == "split-transfer":
                require(
                    any(
                        v["at"] == when and v["from"] == owner and v["item"] == gem
                        for v in r["relief"]["ledger"]
                        if v["key"] == "transfer"
                    ),
                    "unpaid pickup",
                )
            else:
                raise ValueError("unexpected transfer " + act)
            owner = by
        require(
            [begin, finish, mounted, carrier]
            == [item[k] for k in ("departure", "completed", "mounted", "by")],
            "missing delivery evidence",
        )
    complete = all(it["mounted"] is not None for it in r["port"]["items"])
    require((r["vane"] is True) == complete, "unsupported delivery")
    if r["rally"]["trips"]:
        field.cargo(r)


def turns(row):
    """The guard acts outside, last among ties. This is an analysis stratum."""
    order0 = row["battle"]["combat"]["order"]
    guard = next(
        e
        for e in (
            row["shuttle"]["terms"]["order"] if row["shuttle"]["terms"] else order(row)
        )
        if e["id"] == G
    )
    seq = []
    for e in sorted([*order0, guard], key=lambda t: (-t["total"], t["index"])):
        name = e["role"]
        if name == "Darkmantles":
            seq.extend(k for k in MONSTERS if k != DRAGON)
        else:
            seq.append(
                {"guard": G, "pilot": "warlock", "guide": "rogue", "second": W}.get(
                    name, name
                )
            )
    return seq


def enemy_turn(row):
    order0 = turns(row)
    start = order0.index(G) + 1
    between = (order0 * 2)[start:]
    return bool(set(between[: between.index(W)]) & set(MONSTERS))


def check_room(r, base, cut, visits, mode):
    """Replay the shared prefix and the new chamber suffix. The outside
    timeline has already been checked independently, including every save."""
    b = r["battle"]
    c = b["combat"]
    tape = c["tape"]
    order0 = turns(r)
    values, pos = battle.initial(r, mode)
    caps = {k: values[k] for k in CREW | {W}}
    states = {p: [hp, False, False, 0, 0] for p, hp in values.items()}
    x = r["shuttle"]
    held = r.get("cue", {})
    release = held.get("released")
    dock = {v["id"]: v for v in x["landings"]}
    require(base["battle"]["combat"]["tape"][cut] == tape[cut], "different room")
    actions = jumps(r)
    trips = iter(actions)
    gone = {W}
    attached = {}
    shield = []
    costs = []
    spent = set()
    used = set()
    air = Counter()
    total = 0
    turn = 0
    rank = -1
    reaction = True
    pending = None
    start = b["started"]["at"]

    def reconcile(time):
        for p in gone & set(dock):
            for when, state, _ in visits[p]:
                if when < time:
                    states[p] = state

    def span(a, b):
        return min(
            distance(i, j, mode)
            for i in battle.cells(a, pos)
            for j in battle.cells(b, pos)
        )

    def confirm(before):
        require(
            {v[0] for v in before} == set(states)
            and all(
                states[p][0] == hp
                and not temp
                and states[p][1] == lost
                and (p in gone) == out
                for p, hp, temp, lost, out, *_ in before
            ),
            "different wound, death or departure",
        )
        grid.consistent(all(pos[v[0]] == v[6] for v in before), "unpaid relocation")

    for index, (n, owner, op, *a) in enumerate(tape):
        at = start + (n - 1) * 6
        if op == "round":
            require(n == a[0] == turn + 1 and not pending, "skipped round")
            turn = n
            rank = -1
            reconcile(at)
            confirm(a[1])
            continue
        rnk = order0.index(owner)
        require(turn == n and rnk >= rank, "reversed initiative")
        if rank < rnk and rank < order0.index(W) <= rnk:
            reaction = True
        if (
            release
            and n == release["round"]
            and release["round"] == held["round"] + 1
            and rnk < order0.index(W)
            and rnk >= order0.index(G)
        ):
            reaction = False
        rank = rnk
        if owner == G:
            require(
                release
                and n == release["round"]
                and (op in ("split", "rejoined") or held["plan"] == "hostile"),
                "invented enemy opportunity",
            )
        if pending:
            require(op == pending[0] and owner == pending[1], "incomplete displacement")
        if op == "split":
            j = next(trips, None)
            require(
                j
                and at == j["at"]
                and a == [j["to"], j["ids"], False]
                and states[W][0] > 0,
                "missing caster or jump",
            )
            outside = j["to"] == "cove"
            react = not outside and index > cut and release
            require(
                (W not in gone) == outside and owner == (G if react else W),
                "unpaid departure",
            )
            if react:
                reaction = False
            else:
                require((n, W, "main") not in spent, "reused action")
                spent.add((n, W, "main"))
            if not outside:
                occupied = {key: pt for key, pt, form in j["occupants"] if not form}
                grid.consistent(
                    occupied
                    == {
                        p: pos[p]
                        for p, z in states.items()
                        if p not in gone and (z[0] or not z[1] and p in caps)
                    },
                    "wrong occupants",
                )
                pending = ("rejoined", owner)
            else:
                if len(j["ids"]) == 2:
                    p = j["ids"][1]
                    require(
                        p not in gone
                        and p in dock
                        and dock[p]["state"] == states[p]
                        and not states[p][1]
                        and {p, W}.isdisjoint(attached.values()),
                        "changed passenger",
                    )
                    grid.consistent(
                        j["distance"] == span(W, p) <= 5, "passenger out of reach"
                    )
                pending = ("left", owner)
        elif op == "rejoined":
            require(pending and W in gone and a[0] == W, "unexpected arrival")
            grid.consistent(
                a[1] == pos[W] == list(PADS["second"]), "changed arrival pad"
            )
            gone.remove(W)
            pending = None
        elif op == "left":
            require(
                pending and a[0] == j["ids"] and not gone.intersection(a[0]),
                "double departure",
            )
            gone.update(a[0])
            pending = None
        elif op == "flight":
            pos[a[0]] = check_flight(a[1], pos[a[0]], mode)
        elif op == "hit":
            p, _src, d, hp, new, temp, rest = a
            require(
                p not in gone
                and states[p][0] == hp > 0
                and new == max(0, hp - d)
                and d >= 0
                and temp == rest == 0,
                "invalid damage",
            )
            states[p][0] = new
            if p in caps and not new:
                states[p] = [0, d - hp >= caps[p], False, 0, 0]
        elif op == "injury":
            target, points, failures, dead = a
            require(
                target not in gone
                and not states[target][0]
                and not states[target][1]
                and points > 0
                and failures == states[target][3] + 1
                and dead == (points >= caps[target] or failures >= 3),
                "unverified injury",
            )
            states[target][1:4] = [dead, False, failures]
        elif op == "death":
            p, d, hp, good, bad, lost, penalty = a
            require(
                owner == p
                and p not in gone
                and penalty == 2 * air[p]
                and d == rolls.face(r["seed"], f"{n}/{p}/{p}/death", 1)
                and (n, p) not in used,
                "wrong death save",
            )
            used.add((n, p))
            states[p] = medical.after_save(
                states[p], d if d in (1, 20) else max(2, d - penalty)
            )
            require(
                states[p] == [hp, lost, good >= 3, bad, good], "unearned death result"
            )
        elif op == "heal":
            p, _, before, after = a
            require(
                p not in gone and states[p][0] == before < after and not states[p][1],
                "remote healing",
            )
            states[p] = [after, False, False, 0, 0]
        elif op == "air":
            air[a[0]] += 1
            require(air[a[0]] == a[1], "incorrect suffocation")
            if a[1] >= 6:
                states[a[0]][:3] = [0, True, False]
        elif op == "attack":
            attacker, p, method, ds, bias, score, ac, hit = a
            die = (max if bias > 0 else min)(ds)
            require(
                states[p][0]
                and states[attacker][0]
                and hit == (die == 20 or die != 1 and score >= ac),
                "attack against a downed creature",
            )
            grid.consistent(
                not gone.intersection((attacker, p))
                and span(attacker, p) <= {"basic": 80, "rend": 10, "crush": 5}[method],
                "attack out of range",
            )
        elif op == "breath":
            ray, victims, ds = a
            grid.consistent(
                all(distance(ray["start"], p, mode) <= 60 for p in ray["cells"])
                and set(victims)
                == {
                    p
                    for p, z in states.items()
                    if (z[0] or p in caps and not z[1])
                    and p not in gone
                    and p != DRAGON
                    and any(q in ray["cells"] for q in battle.cells(p, pos))
                },
                "breath mismatch",
            )
        elif op == "attach":
            grid.consistent(
                a[1] not in gone and span(a[0], a[1]) <= 5, "attachment out of reach"
            )
            attached[a[0]] = a[1]
            pos[a[0]] = pos[a[1]]
        elif op == "detach" and a[-1]:
            p, u = a[:2]
            attached.pop(u, None)
            air[p] = 0
            px, py, z = pos[p]
            z += 5
            while any(
                v == [px, py, z] and states[k][0] and k not in gone and k != u
                for k, v in pos.items()
            ):
                z += 5
            pos[u] = [px, py, z]
        elif op == "action":
            p, spell, _, level = a
            ch = "bonus" if spell == "Healing Word" else "main"
            require(
                p == owner
                and p not in gone
                and states[p][0]
                and (n, p, ch) not in spent,
                "unavailable action",
            )
            spent.add((n, p, ch))
            if level is not None:
                costs.append([at, p, spell, level, ch])
        elif op == "save":
            target, _, _, ds, mod, penalty, dc, success, used_resist, bias = a
            require(
                target not in gone
                and len(ds) == 1 + bool(bias)
                and (((max if bias > 0 else min)(ds) + mod - penalty >= dc) == success)
                and (not used_resist or target == DRAGON and not success),
                "invalid saving throw",
            )
        elif op == "shield":
            require(
                a[0] == W and W not in gone and a[2] == a[1] + 5 and reaction,
                "reused reaction",
            )
            shield.append([at, W])
            reaction = False
        elif op == "legend":
            require(
                owner != DRAGON
                and a[1] not in gone
                and (owner != G or held["plan"] == "hostile"),
                "illegal legendary action",
            )
            total += owner == G
        elif index > cut and op not in {
            "dice",
            "recharge",
            "darkness",
            "air",
            "down",
            "detach",
        }:
            raise ValueError("unexpected encounter event " + op)
    require(
        not pending
        and total <= 1
        and turn == c["round"]
        and next(trips, None) is None
        and [v[:2] for v in b["shields"]] == shield
        and [v[:5] for v in b["charges"]] == costs,
        "incomplete encounter",
    )
    reconcile(r["worldAt"] + 1)
    confirm(c["final"])
    require(
        all(
            t[2] == states[t[0]][0] and t[3] == states[t[0]][1]
            for t in r["slots"]
            if t[0] in caps
        )
        and c["slain"] == (not states[DRAGON][0])
        and c["victory"] == all(not states[p][0] for p in MONSTERS),
        "unconfirmed combat outcome",
    )
