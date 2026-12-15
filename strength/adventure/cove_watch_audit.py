"""Independent movement, payments, actions, perception and inventory audit."""

import json
from functools import lru_cache
from hashlib import sha256

from . import cove_routes as routes
from . import grid_audit as geom
from . import grid_policy as grid
from . import harbor_matching as guide
from .field_profiles import require
from .validation import encode

LANE = routes.trace(["shore", "west", "vault"])
LABELS = {
    (75, 94): "cove",
    (68, 89): "B1",
    (48, 82): "B2",
    (47, 49): "west-bank",
    (48, 49): "west-opening",
    (60, 46): "B6-door",
    (61, 46): "side-opening",
    (63, 46): "B6-room",
}
NAMES = [LABELS.get((x // 5, y // 5), f"track-{i}") for i, (x, y, _) in enumerate(LANE)]
BANK = NAMES.index("west-bank")
LOCK = NAMES.index("B6-door")
END = len(LANE) - 1
OBSERVERS = [
    ("pirate-1", 52, 53, 11),
    ("pirate-2", 52, 54, 11),
    ("pirate-3", 53, 54, 11),
    ("pirate-4", 54, 54, 11),
    ("mage-1", 54, 53, 14),
    ("mage-2", 55, 53, 14),
    ("assassin", 54, 52, 16),
]
W, G = "warlock", "rogue"


@lru_cache(None)
def die(seed, kind, i, sides):
    for retry in range(32):
        v = int(
            sha256(encode(["2D/watch/v1", seed, kind, i, sides, retry])).hexdigest()[
                :8
            ],
            16,
        )
        if v < 2**32 // sides * sides:
            return v % sides + 1
    raise ValueError("exhausted stream")


@lru_cache(None)
def ranges(mode, i):
    return {
        who: geom.span(geom.diff([x * 5, y * 5, 0], LANE[i]), mode)
        for who, x, y, _ in OBSERVERS
    }


def state(i, table):
    if i <= BANK + 5 + int(table == "wider"):
        return "west"
    if i >= LOCK + 2:
        return "inside"
    return "lock" if i >= LOCK - 2 else "cross"


def validate_payment(q, r, ref):
    v = r["initial"]
    require(
        v["roster"] == ["Ref" if ref else "Wizard", "Guard", "Bard", "Guide"]
        and v["name"] == "Guide"
        and v["speed"] == 30
        and v["stealth"] == v["tools"] == 7
        and {x[0] for x in v["fire"]} == {"pinned", "unconscious", "kitchen"}
        and len(v["fire"]) == 3
        and all(not x[1] and x[2] > 0 and x[3] == "fire-safe" for x in v["fire"]),
        "different opening",
    )
    before = v["before"]
    require(
        before == [4, 3, 3, 3, 2, 0, 0, 0, 0] and v["con"] is None and v["prepared"],
        "unknown Bard selection",
    )
    v0 = r["log"]["veil"]
    if not q["policy"]["veil"]:
        require(
            v0 is None and not r["paid"] and r["after"] == before and r["con"] is None,
            "invented Invisibility",
        )
        return
    at = v["start"]
    after = [*before]
    after[1] -= 1
    require(
        v0
        and v0["who"] == W
        and v0["to"] == G
        and v0["at"] == at
        and v0["until"] == at + 3600 > r["end"]
        and r["con"] == "Invisibility"
        and r["after"] == after
        and r["paid"] == [[at, W, v0["token"], True, before, after]]
        and r["receipts"][0]
        == [at, W, v0["token"], "west-veil", "main", None, None, []],
        "unpaid or expired effect",
    )
    actor, _, grant = json.loads(v0["grant"])
    require(
        actor == W
        and json.loads(grant) == ["paid-selection", "prepared", "Invisibility"],
        "not prepared",
    )


def road(r):
    history = r["road"]
    arrival = r["initial"]["start"]
    finish = r["end"]
    returned = r["stop"] == "returned"
    travellers = ["wizard", "cleric", W, G]
    legs = history["legs"]
    require(
        len(legs) == (12 if returned else 8) and len({e[4] for e in legs}) == len(legs),
        "unaccounted travellers",
    )
    expected = [("rest-stop", arrival - 12000, 3600), ("cove", arrival - 4800, 4800)]
    if returned:
        expected.append(("square", finish, 8400))
    require(
        [e[:4] for e in legs]
        == [
            [p, start, start + duration, dest]
            for dest, start, duration in expected
            for p in travellers
        ],
        "region travel time or short rest",
    )
    require(
        history["at"] == finish + 8400 * int(returned)
        and history["gate"] == ({**r["gem"], "at": "square"} if returned else r["gem"])
        and history["other"]
        == {
            "at": "B13-hoard",
            "holder": None,
            "id": "B13-gem",
            "kind": "item",
            "zone": "B13-hoard",
        },
        "road, cargo or gift duplicated",
    )


def replay(mode, ref, q, r):
    """Drive a second controller from actor receipts alone. Exact order, no action on a stopped turn."""
    require(
        r["seed"] == q["world"]["seed"]
        and r["label"] == q["label"]
        and not r["faults"]
        and r["rankEligible"] is False
        and r["end"] < r["night"],
        "different execution",
    )
    gift = q["world"]["situation"]["west"].get("gift")
    haze = "gift" in q["world"]["situation"]["west"]
    require(
        haze == ("road" in r) == ("gift" in r) == ("debits" in r)
        and (q["policy"].get("gift") == gift),
        "wrong environment or gift",
    )
    if haze:
        road(r)
    record = r.get("gift")
    spent = None
    if gift:
        require(gift in ("first", "reserve", "tools") and record, "unknown grant")
        at = r["initial"]["start"]
        token = record["token"]
        require(
            record
            == {
                "at": at,
                "until": at + 3600,
                "who": W,
                "target": G,
                "token": token,
                "die": 10,
                "before": 5,
                "after": 4,
                "source": "XPHB:5etools-src/data/class/class-bard.json#/classFeature/28",
                "spent": record["spent"],
            }
            and r["receipts"][0]
            == [at, W, token, "west-inspire", "bonus", None, None, []]
            and r["debits"]
            == [[at, token, 5, 5, True, False], [at, token, 5, 4, False, False]],
            "unfunded Bardic Inspiration",
        )
        validate_payment(q, {**r, "receipts": r["receipts"][1:]}, ref)
    else:
        require(not record and not r.get("debits"), "unregistered help")
        validate_payment(q, r, ref)
    seed = r["seed"]
    pol = q["policy"]
    magic = pol["veil"]
    options = q["world"]["situation"]["west"]
    table = options["table"]
    require(table == r["label"] and options["veil"] == magic, "unknown order")
    log = r["log"]
    index = 0
    dc = None
    tries = 0
    locks = 0
    west = held = unlocked = opened = taken = False
    stop = None
    events = []
    path = []
    receipts = list(r["receipts"][int(magic) + int(bool(gift)) :])

    def total(t, face, skill, n, threshold):
        nonlocal spent
        value = face + 7
        if (
            not gift
            or spent
            or value >= threshold
            or t >= record["until"]
            or skill == "Stealth"
            and (gift == "tools" or (gift == "reserve" and n == 1))
        ):
            return value
        if "donation" in options:
            extra = options["donation"] or die(seed, "first-gift", 1, 10)
            require(1 <= extra <= 10, "invalid shared d10")
        else:
            extra = die(seed, "inspiration/" + skill, n, 10)
        spent = {
            "at": t,
            "original": value,
            "dc": threshold,
            "attempt": n,
            "skill": skill,
            "die": extra,
            "total": value + extra,
            "action": receipts[0][2],
        }
        return value + extra

    require(
        len(r["stats"]) and len({v[2] for v in r["receipts"]}) == len(r["receipts"]),
        "duplicate receipt",
    )
    look = log["alarm"]
    for trial, (t, walk, pace) in enumerate(r["stats"]):
        require(
            stop is None and t == r["initial"]["start"] + 6 * trial,
            "phantom or repeated turn",
        )
        events.append((t, index, "begin", None, dc))
        if look and look["at"] == t and look["event"] == "look":
            require(west and walk == 0 and pace == 30, "action after look")
            stop = "B6"
            continue
        paid = 0
        limit = 30
        main = free = False
        diagonal = False
        for _ in range(25):
            item = face = None
            changes = []
            noise = None
            channel = "main"
            if taken and index == 0:
                stop = "returned"
                break
            if not dc:
                if tries == pol["hideLimit"]:
                    stop = "hide-window"
                    break
                if main:
                    break
                require(index == 0, "hid inside")
                op = "hide"
                tries += 1
                face = guide.face(seed, "cove", "Stealth", tries)
                attempt = total(t, face, "Stealth", tries, 15)
                if attempt >= 15:
                    dc = attempt
            elif index == BANK and not west:
                if pol["pause"] and paid:
                    break
                op = "west-open"
                channel = "free"
                west = True
                noise = "west"
            elif index == LOCK and not opened:
                item = "rogue-tools"
                if not held:
                    if free:
                        break
                    op = "hold"
                    held = True
                    channel = "free"
                elif not unlocked:
                    if locks >= pol["pickLimit"]:
                        stop = "lock-window"
                        break
                    if main:
                        break
                    locks += 1
                    item = None
                    op = "unlock"
                    noise = f"lock/{locks}"
                    face = guide.face(seed, "B6-door", "Tools", locks)
                    unlocked = total(t, face, "Tools", locks, 20) >= 20
                else:
                    if free and main:
                        break
                    op = "open-door"
                    item = None
                    opened = True
                    channel = "main" if free else "free"
                    noise = "swing"
            elif index == END and not taken:
                if held:
                    if free:
                        break
                    held = False
                    op = "stow"
                    item = "rogue-tools"
                    channel = "free"
                else:
                    if free and main:
                        break
                    op = "take"
                    taken = True
                    item = "B6-gem"
                    channel = "main" if free else "free"
                    noise = "lift"
                    changes = [[item, "B6-room", "B6-room", None, G]]
            else:
                step = index + (-1 if taken else 1)
                dx = geom.diff(LANE[index], LANE[step])
                diag = mode == "alternating" and sum(v != 0 for v in dx) > 1
                fee = 5 + 5 * int(diag and diagonal)
                if paid + fee > limit:
                    if main or not pol["dash"]:
                        break
                    op = "dash"
                    limit += 30
                else:
                    op = "move"
                    channel = "movement"
                    paid += fee
                    diagonal ^= diag
                    require(step <= BANK or west, "crossed closed entrance")
                    require(step <= LOCK or opened, "crossed closed side door")
                    before = NAMES[index]
                    index = step
                    item = NAMES[index]
                    changes = [[G, before, item, None, None]]
                    if taken:
                        changes.append(["B6-gem", before, item, G, G])
                    if item == "B2" and dc <= 15:
                        stop = "B2"
                    if west and index >= BANK:
                        noise = "leave" if taken else "enter"
            if channel == "main":
                require(not main, "reused action")
                main = True
            if channel == "free":
                require(not free, "reused object interaction")
                free = True
            require(receipts, "missing receipt")
            current = receipts.pop(0)
            token = current[2]
            require(
                current == [t, G, token, op, channel, item, face, changes],
                f"unexpected action {current[:6]} expected {op} at {t}",
            )
            path.append([t, index, op, token, None if op == "unlock" else channel])
            if noise:
                tag = {
                    "west-open": "west",
                    "unlock": "pick",
                    "open-door": "swing",
                    "take": "lift",
                    "move": "step",
                }[op]
                events.append((t, index, tag, noise, dc))
                if (
                    look
                    and look["at"] == t
                    and look["event"] == tag
                    and look["point"] == LANE[index]
                ):
                    stop = "B6"
            if stop:
                break
        else:
            raise ValueError("turn budget")
        grid.consistent(
            paid == walk and pace == limit and paid <= limit, "movement cost differs"
        )
    require(
        stop
        and stop == r["stop"]
        and log["contact"] == (stop if stop in ("B2", "B6") else None)
        and not receipts
        and r["stats"][-1][0] == r["end"]
        and log["mapLog"] == path
        and log["west"] == west
        and log["opened"] == opened
        and r["guide"] == NAMES[index],
        "different endpoint",
    )
    gem = r["gem"]
    require(
        gem
        == {
            "id": "B6-gem",
            "kind": "item",
            "at": NAMES[index] if taken else "B6-room",
            "holder": G if taken else None,
            "zone": None if taken else "B6-room",
        },
        "unjustified custody",
    )
    require(
        not gift or spent == record["spent"],
        "wrong check, face or duplicated inspiration",
    )
    perception(mode, options, seed, events, log)
    return tries, locks


def perception(mode, options, seed, events, log):
    """Each response requires an earlier audible event and its own opportunity."""
    table = options["table"]
    waiting = {}
    done = set()
    contacts = []
    looks = []
    signals = []
    alarm = None
    magic = options["veil"]
    haze = "gift" in options
    door = options.get("door")
    for t, i, key, noise, dc in events:
        area = state(i, table)
        point = LANE[i]
        view = area != "inside" and not (options["screen"] and area == "lock")
        ranges0 = ranges(mode, i)
        base = {
            "at": t,
            "area": area,
            "point": point,
            "key": key,
            "dc": dc,
            "magic": magic,
        }
        require(alarm is None, "play after contact")
        if key == "begin":
            key = base["key"] = "look"
            actors = set()
            for feature in list(waiting):
                cue = waiting.pop(feature)
                who = cue["who"]
                require(cue["due"] == t and who not in actors, "out of turn")
                actors.add(who)
                prev = contacts[-1]
                audible = (
                    prev["audible"]
                    if prev["at"] == t - 6 and prev["point"] == point
                    else None
                )
                if door:
                    if door == "cue" and prev["key"] in ("west", "pick", "swing"):
                        audible = None
                    base["origin"] = prev["origin"] if audible is not None else point
                    d = ranges(mode, LANE.index(base["origin"]))[who]
                else:
                    d = ranges0[who]
                hears = audible is not None and d <= audible
                remains = (
                    i == (BANK if feature == "west" else LOCK)
                    if table in ("working", "posted")
                    else feature == area
                )
                direct = remains and cue["aimed"] and view and not magic
                bonus = next(p - 10 for n, _, _, p in OBSERVERS if n == who)
                roll = None
                hit = None
                second = None
                if direct:
                    hit = "focused"
                elif (not magic and view) or hears:
                    roll = die(seed, "search/" + feature + "/" + who, 1, 20)
                    if haze and not hears:
                        second = die(seed, "search/" + feature + "/" + who, 2, 20)
                    if min(roll, second or roll) + bonus >= dc:
                        hit = "search"
                looks.append(
                    dict(
                        **base,
                        **(
                            {
                                "fog": {
                                    "other": second,
                                    "used": min(roll, second) if second else roll,
                                }
                            }
                            if haze
                            else {}
                        ),
                        cue=cue,
                        view=view,
                        visible=not magic,
                        hears=hears,
                        distance=d,
                        audible=audible,
                        die=roll,
                        mod=bonus,
                        result=hit,
                    )
                )
                if hit:
                    alarm = {
                        "who": who,
                        "at": t,
                        "point": point,
                        "area": area,
                        "event": key,
                        "method": hit,
                    }
                    break
            continue
        dice = [die(seed, noise, x, 6) for x in (1, 2)]
        radius = 5 * sum(dice)
        fixture = key in ("west", "pick", "swing")
        if door:
            ix = (BANK + 1 if key == "west" else LOCK + 1) if fixture else i
            base["origin"] = LANE[ix]
            grid.consistent(
                not fixture or geom.span(geom.diff(point, LANE[ix]), mode) == 5,
                "operating inaccessible door",
            )
            ranges0 = ranges(mode, ix)
        channels = []
        hearing = []
        for who, x, y, pp in OBSERVERS:
            d = ranges0[who]
            hear = d <= radius
            watch = table in ("strict", "posted") and who == "assassin"
            if table == "working" and key == "pick" and looks:
                last = looks[-1]
                watch = (
                    last["at"] == t
                    and last["cue"]["key"] == "pick"
                    and last["cue"]["who"] == who
                )
            if hear:
                hearing.append(who)
            see = view and not magic
            meet = pp - (5 if table == "absorbed" else 0) >= dc
            match = (
                "observed"
                if see and watch
                else (
                    "passive-sight"
                    if see and meet and (not haze or pp - 5 >= dc)
                    else (
                        "passive-hearing"
                        if hear and meet and not (fixture and door == "cue")
                        else None
                    )
                )
            )
            channels.append([who, d, view, hear, watch, match])
            if match and not alarm:
                alarm = {
                    "who": who,
                    "at": t,
                    "point": point,
                    "area": area,
                    "event": key,
                    "method": match,
                }
        contacts.append(
            dict(**base, noise=noise, dice=dice, audible=radius, senses=channels)
        )
        if (
            table not in ("usual", "listen", "wider", "posted", "working")
            or alarm
            or not hearing
            or key not in ("west", "pick", "swing")
        ):
            continue
        feature = "west" if key == "west" else "lock"
        if feature in done:
            if (
                key == "swing"
                and feature in waiting
                and waiting[feature]["at"] == t
                and view
                and table != "listen"
            ):
                waiting[feature]["aimed"] = True
            continue
        done.add(feature)
        waiting[feature] = {
            "at": t,
            "feature": feature,
            "key": key,
            "due": t + 6,
            "who": hearing[0],
            "aimed": view and key != "pick" and table != "listen",
        }
        signals.append(waiting[feature])
    require(
        log["signals"] == signals
        and log["looks"] == looks
        and log["alarm"] == alarm
        and log["pending"] == list(waiting.values()),
        "unexpected response",
    )
    require(
        (alarm is not None) == (log["contact"] == "B6")
        and len(log["contacts"]) == len(contacts),
        "missing trigger",
    )
    for actual, expected in zip(log["contacts"], contacts, strict=True):
        grid.consistent(
            actual["point"] == expected["point"]
            and [z[1] for z in actual["senses"]] == [z[1] for z in expected["senses"]],
            "different observer range",
        )
        require(actual == expected, "different sensory evidence")
