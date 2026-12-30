"""A volunteer is a particular creature. Follow that person's turns through landing."""

from dataclasses import dataclass

from . import backup_audit as original
from . import backup_battle as room
from . import draw_cove_report as dice
from . import grid_policy as grid
from .contest_audit import NIGHT, distance, face
from .field_profiles import require

WIZ = "wizard"
GUARD = "cleric"
HOME = [380, 465, 0]
PASSENGER = [380, 470, 0]
ESCORT = [375, 465, 0]


@dataclass(frozen=True)
class Arrived:
    name: str
    at: int
    initial: tuple
    events: tuple

    def health_at(self, until):
        state = self.initial
        for at, current in self.events:
            if at >= until:
                break
            state = current
        return state[:2]


def intended(r):
    """Each gesture is made by a conscious actor and binds one current mission."""
    x = r["shore"]
    m = r["relief"]["mission"]
    grants = x["permits"]
    require(
        len(grants) == len(r["gestures"])
        and len({v["who"] for v in grants}) == len(grants),
        "unknown volunteer",
    )
    for v, (who, t, token, channel, hp, after) in zip(
        grants, r["gestures"], strict=True
    ):
        require(
            channel == "free"
            and hp == after > 0
            and v
            == {
                "who": who,
                "caster": WIZ,
                "action": token,
                "at": t,
                "to": "380,465,0",
                "episode": m["decided"],
            }
            and m["id"] == WIZ
            and m["decided"] <= t
            and who in ("warlock", "rogue"),
            "different evacuation",
        )
    return grants


def permit(mode, r):
    x = r["shore"]
    t = x["trip"]
    who = t["id"]
    grants = intended(r)
    m = r["relief"]["mission"]
    b = r["battle"]
    c = b["combat"]
    flights = [z for z in r["relief"]["ledger"] if z["key"] == "jump"]
    require(
        len(flights) == 2
        and m["state"] == "back"
        and m["passengers"] == [WIZ, who]
        and t["permit"] in grants
        and t["permit"]["who"] == who
        and t["permit"]["at"] <= t["at"] == m["returned"]
        and flights[-1]["id"] == t["ticket"]
        and flights[-1]["to"] == "cove"
        and t["at"] == b["started"]["at"] + 6 * (t["round"] - 1),
        "unwitnessed consent",
    )
    grid.consistent(
        t["point"] == PASSENGER
        and distance(HOME, PASSENGER, mode) == 5
        and distance(ESCORT, PASSENGER, mode) == 5
        and len({tuple(v) for v in (HOME, PASSENGER, ESCORT)}) == 3,
        "occupied landing",
    )
    require(
        not any(f[1] == GUARD or f[2] == GUARD for f in r["travel"]), "absent guard"
    )
    tape = c["tape"]
    cut = next(i for i, e in enumerate(tape) if e[2:4] == ["split", "cove"])
    willing = next(
        i for i, e in enumerate(tape[:cut]) if e[2:] == ["volunteer", who, WIZ]
    )
    require(
        tape[willing][0] == (t["permit"]["at"] - b["started"]["at"]) // 6 + 1,
        "consent out of turn",
    )
    falls = []
    dead = False
    hp = None
    bad = good = 0
    stable = False
    attachments = {}
    for i, e in enumerate(tape[:cut]):
        _n, _owner, kind, *v = e
        if kind == "attach":
            attachments[v[0]] = v[1]
        if kind == "detach" and v[-1]:
            attachments.pop(v[1], None)
        if kind == "down":
            attachments.pop(v[0], None)
        if not v or v[0] != who:
            continue
        if kind == "down":
            hp = 0
            bad = good = 0
            stable = False
            falls.append(i)
        elif kind == "death":
            hp, good, bad, dead = v[2:6]
            stable = good >= 3
        elif kind == "injury":
            bad, dead = v[2:]
            stable = False
        elif kind == "heal":
            hp = v[-1]
            stable = False
        elif kind == "air" and v[1] >= 6:
            dead = True

    require(
        falls
        and willing < falls[-1] < cut
        and not dead
        and not hp
        and t["initial"] == [0, False, stable, bad, good]
        and who not in attachments.values()
        and WIZ not in attachments.values(),
        "down before gesture, dead, or unverified passenger",
    )
    return cut


def after_save(state, die):
    hp, dead, stable, bad, good = state
    require(not hp and not dead and not stable and 1 <= die <= 20, "no death save due")
    if die == 20:
        return [1, False, False, 0, 0]
    if die >= 10:
        good += 1
    else:
        bad += 2 if die == 1 else 1
    return [0, bad >= 3, good >= 3, bad, good]


def follow(r):
    x = r["shore"]
    t = x["trip"]
    who = t["id"]
    start = t["at"]
    role = "pilot" if who == "warlock" else "guide"
    order = [
        dict(v, id=who if v["role"] == role else WIZ)
        for v in r["battle"]["combat"]["order"]
        if v["role"] in ("second", role)
    ]
    die = face(r["seed"], "guard")
    order.append({"id": GUARD, "face": die, "mod": 2, "index": 5, "total": die + 2})
    order.sort(key=lambda v: (-v["total"], v["index"]))
    require(order == t["order"] and len(order) == 3, "changed initiative at safety")
    index = {v["id"]: n for n, v in enumerate(order)}
    receipts = {v[3]: v for v in x["receipts"]}
    require(len(receipts) == len(x["receipts"]), "repeated receipt")
    state = t["initial"]
    records = []
    departed = {z[0]: (z[1], z[3]) for z in r["road"]}
    # While combat continues, rally dispatch is before this round's
    # treatments. After the encounter, finish shore aid before dispatch.
    last_round = r["battle"]["ending"]["at"]
    last = (start, index[WIZ])
    carried = set()
    for gem, item in zip(original.field.GEMS, r["port"]["items"], strict=True):
        if any(v[1:] == [start, "split-jump", "cove", who] for v in item["custody"]):
            carried.add(gem)
    attempts = {GUARD: 0, WIZ: 0}
    actions = list(x["rescue"])
    require(
        start <= t["settled"] < NIGHT and (t["settled"] - start) % 6 == 0,
        "invalid care window",
    )
    for now in range(start, t["settled"] + 1, 6):
        for i, unit in enumerate(order):
            actor = unit["id"]
            leave, trip_id = departed.get(actor, (NIGHT, None))
            if (now, i) <= last or leave < now or (leave == now and now <= last_round):
                continue
            needs = not any(state[:3])
            if actor == who and not needs:
                continue
            if not needs and not (actor == WIZ and not state[0] and carried):
                continue
            require(actions, "missing turn on shore")
            event = actions.pop(0)
            require(
                event["at"] == now and event["by"] == actor,
                "skipped turn or duplicate action",
            )
            last = now, i
            if actor == who:
                n = t["round"] + (now - start) // 6
                value = dice.face(r["seed"], f"{n}/{who}/{who}/death", 1)
                require(
                    event["kind"] == "death"
                    and event["round"] == n
                    and event["die"] == value
                    and event["before"] == state,
                    "changed death roll",
                )
                state = after_save(state, value)
            else:
                action = event["action"]
                require(action in receipts, "cost not paid")
                if leave == now:
                    require(
                        action.startswith("a")
                        and trip_id.startswith("a")
                        and int(action[1:]) < int(trip_id[1:]),
                        "action after departure",
                    )
                stamp, user, kind, _, channel, moves = receipts.pop(action)
                require(
                    (stamp, user, channel) == (now, actor, "main"), "aid without a turn"
                )
                if needs:
                    attempts[actor] += 1
                    value = dice.face(
                        r["seed"], f"shore/medicine/{actor}/{who}", attempts[actor]
                    )
                    require(
                        kind == "shore-aid"
                        and not moves
                        and event["before"] == state
                        and event["kind"] == "medicine"
                        and event["check"] == value
                        and event["mod"] == 1,
                        "unknown helper, bonus or die",
                    )
                    if value + 1 >= 10:
                        state = [0, False, True, 0, 0]
                else:
                    item = event["item"]
                    require(
                        event["kind"] == "handoff"
                        and kind == "shore-pass"
                        and moves == [[item, "cove", "cove", who, WIZ]]
                        and actor == WIZ
                        and item in carried,
                        "unearned handoff",
                    )
                    carried.remove(item)
                    continue
            require(event["after"] == state, "incorrect stabilization or death")
            records.append((now, tuple(state)))
    require(
        not actions
        and not receipts
        and state == t["final"]
        and sorted(carried) == sorted(t["carried"])
        and any(state[:3])
        and not (state[1] and state[2]),
        "unresolved casualty",
    )
    final = next(v for v in r["stopEvidence"]["people"] if v[0] == who)
    require(final[1:6] == state and (state[0] or final[6] == "cove"), "missing patient")
    return Arrived(who, start, tuple(t["initial"]), tuple(records))


def cargo(r):
    t = r["shore"]["trip"]
    who = t["id"]
    ledger = {
        (v["item"], v["at"]) for v in r["shore"]["rescue"] if v["kind"] == "handoff"
    }
    for gem, record in zip(original.field.GEMS, r["port"]["items"], strict=True):
        previous = None
        last = -1
        for i, at, event, place, owner in record["custody"]:
            require(i > last, "wrong custody order")
            if event == "shore-pass":
                require(
                    previous == who
                    and place == "cove"
                    and owner == WIZ
                    and (gem, at) in ledger,
                    "unwitnessed transfer",
                )
                ledger.remove((gem, at))
            previous = owner
            last = i
    require(
        not ledger
        and r["vane"]
        == (
            True
            if all(
                y["mounted"] is not None and y["departure"] < NIGHT
                for y in r["port"]["items"]
            )
            else None
        ),
        "invalid restoration",
    )


def check(mode, q, r, previous):
    x = r["shore"]
    t = x["trip"]
    require(
        x["priority"] == q["world"]["situation"]["priority"]
        and r["seed"] == q["world"]["seed"] == previous["seed"]
        and r["label"] == previous["label"] == q["label"]
        and not r["stopEvidence"]["faults"],
        "changed plan",
    )
    if not t:
        intended(r)
        require(
            not x["receipts"] and not x["rescue"] and r == {**previous, "shore": x},
            "unrelated change",
        )
        return
    cut = permit(mode, r)
    b = r["battle"]
    c = b["combat"]
    p = previous["battle"]["combat"]
    require(
        c["initial"] == p["initial"]
        and c["tape"][:cut] == p["tape"][:cut]
        and b["started"] == previous["battle"]["started"]
        and previous["gestures"][: len(r["gestures"])] == r["gestures"]
        and len(r["gestures"]) == sum(v[2] == "volunteer" for v in c["tape"][:cut])
        and all(v[1] >= t["at"] for v in previous["gestures"][len(r["gestures"]) :])
        and all(
            r[k] == previous[k]
            for k in (
                "checks",
                "victims",
                "knowledge",
                "opening",
                "approach",
                "roster",
                "mode",
                "touch",
            )
        ),
        "different prehistory",
    )
    original.opening(mode, False, q, r)
    patient = follow(r)
    proof = original.intervention(r, mode, True)
    original.raid.check_payment(r, relief=proof)
    original.trip(mode, r, proof)
    evidence = room.inspect(mode, r, proof, gesture=True, casualty=patient)
    original.response(mode, r, evidence)
    cargo(r)
    require(
        not original.follow.air(c)[0]
        and b["ending"]["reason"] == original.coast.STILL
        and any(v[0] in original.raid.MONSTERS and v[1] > 0 for v in c["final"]),
        "missing final status",
    )
