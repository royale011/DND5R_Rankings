"""Check each new turn and decision with no access to the JS selector."""

from collections import defaultdict
from functools import lru_cache

from . import bearing_audit as motion
from . import cavern_sound as noise
from . import dens_grid as board
from . import grid_policy as grid
from . import lookout_clock as watch
from . import wing_count as flight
from .field_profiles import require
from .grasp_audit import dice
from .perch_audit import W
from .validation import digest
from .wing_staff import MOON


def start_hash(r):
    f = r["first"]
    q = r["route"]
    join = q["join"]
    initial = {k: v for k, v in f["initial"].items() if k != "prior"}
    steps = [x for x in q["legs"] if x[1] <= join["at"]]
    require(steps[-1][0] == 30 and join["i"] == 30, "wrong ambush")
    return digest(
        [
            {**f, "initial": initial},
            r["released"],
            q["before"],
            q["rest"],
            q["told"],
            join,
            steps,
            [x for x in q["spells"] if x[2] <= join["at"]],
            [x for x in q["actions"] if x[1] <= join["at"]],
            q["hides"][0],
        ]
    )


def point(i, up):
    return [*board.TRACK[i][:2], 0 if i >= 51 else 10 if up and 18 <= i <= 35 else 5]


@lru_cache(maxsize=256)
def seen(m, i):
    return 51 <= i <= 74 and any(
        board.span(m, p, board.TRACK[i]) <= 120
        and board.segment(tuple(p), tuple(board.TRACK[i]))
        for p in watch.GUARDS.values()
    )


def travel(m, r):
    f = r["route"]
    legs = iter(f["legs"])
    marks = iter(f["marks"])
    actions = defaultdict(list)
    for e in f["actions"]:
        if e[3] in ("dash", "wing-mark", "wing-fly", "cavern-rise"):
            actions[e[1]].append(e)
    idx = board.COVE
    outbound = False
    progress = 0
    saw = None
    count = 0
    entries = {}
    for t, i, end, spent, budget in f["turns"]:
        require(i == idx and t not in entries and actions[t], "unrecorded leg")
        before = [progress, saw, outbound]
        allowed = 60
        paid = odd = 0
        for token, _, who, op, ch, to in actions.pop(t):
            require(who == W, "borrowed movement")
            if op == "dash":
                require(allowed == 60 and ch == "main", "extra dash")
                allowed = 120
                continue
            require(ch == "movement", "wrong action")
            if op == "wing-mark":
                x = next(marks)
                a, b = flight.POINTS[count : count + 2]
                count += 1
                require(
                    idx == 2
                    and not outbound
                    and x["from"] == a
                    and x["to"] == to == b
                    and x["id"] == token
                    and x["at"] == t
                    and x["paid"] == paid + 5
                    and x["budget"] == allowed,
                    "missing landmark",
                )
                paid += 5
                if count == 4:
                    outbound = True
            elif op == "cavern-rise":
                require(not outbound and idx == 30 and not count, "unearned turnback")
                grid.consistent(
                    board.travel(m, [point(idx, False), point(idx, True)]) == (5, 0),
                    "no room to rise",
                )
                paid += 5
                outbound = True
            else:
                q = idx + (1 if outbound else -1)
                a, b = point(idx, outbound), point(q, outbound)
                cost, odd = board.price(m, a, b, odd)
                paid += cost
                progress += -cost if outbound else cost
                if not outbound and seen(m, q):
                    saw = progress
                grid.consistent(
                    next(legs) == [q, t, token, cost, odd, paid]
                    and to == board.ZONES[q]
                    and (
                        max(q, idx) > 66
                        or all(not board.wall(x) for x in board.sweep(a, b))
                    ),
                    "motion disagrees with map",
                )
                idx = q
            grid.consistent(paid <= allowed, "movement overspent")
        grid.consistent(
            (idx, paid, allowed) == (end, spent, budget), "wrong movement at turn close"
        )
        entries[t] = before + [progress, outbound, end]
    require(
        count in (0, 4)
        and idx == f["i"]
        and next(legs, None) is None
        and next(marks, None) is None
        and not actions,
        "incomplete movement",
    )
    book = f["course"]["book"]
    require(
        bool(book["stamp"]) == bool(count)
        and (not count or book["stamp"]["bearing"] == [-215, -380, 0]),
        "unearned bearing",
    )
    if not count:
        require(not f["picture"] and not r["visit"], "delivery without a destination")
    if count:
        last = f["marks"][-1]
        recorded = next(t for t in f["turns"] if t[0] == last["at"])
        require(
            recorded[2] > 2 and recorded[4] == 120 and recorded[4] - recorded[3] < 10,
            "lost movement after measuring the entrance",
        )
    motion.clearance(m, f)
    return entries


def decision(event, policy, after):
    h = event["hp"]
    temp = event["buffer"]
    uses = event["charges"]
    danger = event["peak"]
    urgent = h + temp <= danger
    pay = (
        policy["reserve"]
        and uses > 0
        and not temp
        and danger > 0
        and (uses > 1 or urgent or policy["reserve"] == 2)
    )
    left = h + (event["boost"] if pay else temp)
    risk = left <= danger
    back = (
        not event["homeward"]
        and not event["marked"]
        and left <= policy["caution"] * danger
    )
    last = event["seen"]
    decision = {
        "renew": bool(pay),
        "retreat": back,
        "urgent": risk,
        "near": last is not None and event["path"] - last <= 120,
    }
    moment = None
    if danger > 0:
        mode = policy["call"]
        if mode == "first":
            moment = "start"
        if mode == "last" and after[1]:
            moment = "end"
        if mode == "judged":
            if risk and not (event["homeward"] or back):
                moment = "start"
            elif after[1] and (
                risk or urgent and (last is None or after[0] - last <= 120)
            ):
                moment = "end"
    return decision, moment


def check_hits(m, j, r, turns):
    f = r["route"]
    cfg = j[-1]["world"]["situation"]["cavern"]
    hp = f["before"]["hp"]
    seed = r["seed"]
    moon = j[0] == MOON
    temp = boost = 30 if moon else 10
    mod = 4 if moon else -1
    focus = "Pass without Trace" if f["report"]["cover"] else None
    uses = f["before"]["wild"] - 1
    require(hp == 73 and uses == 2, "different starting condition")
    acts = {e[0]: e for e in f["actions"]}
    require(len(acts) == len(f["actions"]), "multiple payments")
    join = f["join"]
    turn0 = join["at"]
    q = f["deep"]
    signal = q["call"]
    expected = None
    index = 0
    hits = f["watch"]
    peak = 0
    wave = int(join["first"])
    charges = [True, True]
    locations = [[x * 5, y * 5, 0] for x, y in board.MAP["sentries"]]
    shifts = [a for a in f["actions"] if a[3] == "wing-shift"]
    require(
        shifts[0][1] < turn0
        and len(shifts) == 1 + sum(x["renew"] is not None for x in q["records"]),
        "wrong uses",
    )

    def resolve():
        nonlocal index, hp, temp, focus, wave
        value = 0
        for k in (0, 1):
            if not hp:
                break
            a = hits[index]
            index += 1
            now = turn0 + 6 * (wave + int(not join["first"]))
            spot = turns[turn0 + wave * 6][-1]
            require(
                (a["round"], a["k"], a["at"], a["i"], a["from"])
                == (wave, k, now, spot, locations[k]),
                "changed time or foe",
            )
            tag = f"wing/{wave}/{k}"
            face = None if charges[k] else dice(seed, tag + "/recharge", 1, 6)
            require(a["recharge"] == face, "future recharge")
            charges[k] = face is None or face >= 5
            if a["trail"]:
                trail = a["trail"]
                grid.consistent(
                    trail["cells"][0] == locations[k]
                    and board.travel(m, trail["cells"], 2)
                    == (trail["feet"], trail["carry"])
                    and trail["feet"] <= 40
                    and not trail["cut"],
                    "sentry movement",
                )
                locations[k] = trail["cells"][-1]
            loc = point(spot, turns[turn0 + wave * 6][-2])
            origin = locations[k]
            visible = board.visible(m, origin, 2, loc, 60) or (
                loc[2] == 10 and board.visible(m, [*origin[:2], 5], 2, loc, 60)
            )
            grid.consistent(
                bool(a["hit"])
                == bool(visible and charges[k] and a["last"] is not None),
                "spore range or charge",
            )
            if not a["hit"]:
                continue
            charges[k] = False
            prefix = "inbound" if not wave else f"owl/reply/{k}" if wave == 1 else tag
            d = dice(seed, prefix + "/save", 1, 20)
            ds = [dice(seed, prefix + "/damage", i, 6) for i in range(1, 9)]
            failed = d + mod < 15
            amount = sum(ds) // (1 if failed else 2)
            target = {
                "d": d,
                "ds": ds,
                "score": mod,
                "fail": failed,
                "amount": amount,
                "before": hp,
                "buffer": temp,
                "con": focus,
            }
            if focus:
                dc = max(10, amount // 2)
                check = dice(seed, prefix + "/con", 1, 20)
                target["test"] = {"dc": dc, "r": check, "score": mod}
                if check + mod < dc:
                    focus = None
            value += min(amount, hp + temp)
            hp = max(0, hp - max(0, amount - temp))
            temp = max(0, temp - amount)
            if not hp:
                focus = None
            target.update(after=hp, temp=temp, focus=focus)
            require(target == a["hit"], "damage or concentration")
        wave += 1
        return value

    for n, item in enumerate(q["records"], 1):
        t = turn0 + 6 * n
        loss = resolve() if wave < n else 0
        peak = max(peak, loss)
        start, guard, outward, finish, leaving, there = turns[t]
        visible = bool(f["picture"] and f["picture"]["at"] < t)
        view = {
            "path": max(0, start),
            "seen": guard,
            "peak": peak,
            "loss": loss,
            "hp": hp,
            "buffer": temp,
            "charges": uses,
            "boost": boost,
            "homeward": outward,
            "marked": visible,
        }
        choice, moment = decision(view, cfg, (finish, leaving))
        require(
            hp > 0
            and t == item["at"]
            and item["from"] == turns[t - 6][-1]
            and item["view"] == view
            and item["choice"] == choice,
            "unavailable scout information",
        )
        require(
            bool(item["renew"]) == choice["renew"]
            and bool(item["rise"]) == choice["retreat"],
            "unpaid decision",
        )
        if choice["renew"]:
            require(
                uses
                and not temp
                and acts[item["renew"]][1:5] == [t, W, "wing-shift", "bonus"],
                "shape must be available",
            )
            uses -= 1
            temp = boost
        if choice["retreat"]:
            require(
                acts[item["rise"]][1:5] == [t, W, "cavern-rise", "movement"],
                "missing climb",
            )
        if not expected and moment:
            i, up = (item["from"], outward) if moment == "start" else (there, leaving)
            expected = noise.sound(m, seed, i, t, up)
    if index < len(hits):
        resolve()
    require(
        index == len(hits)
        and (hp, temp, focus, uses) == (f["hp"], f["temp"], f["focus"], f["wild"]),
        "closure after exposure",
    )
    cry = [a for a in acts.values() if a[3] == "cavern-cry"]
    require(
        len(cry) == int(bool(expected)) and bool(signal) == bool(expected),
        "unauthorized cry",
    )
    if expected:
        require(
            cry[0][1:5] == [expected["at"], W, "cavern-cry", "free"],
            "shout outside turn",
        )
        grid.consistent(
            signal == {**expected, "id": cry[0][0]}, "invalid acoustic path"
        )


def intervention(m, j, r):
    """The previous rendezvous is a measured place. Neither alert gives a body location."""
    from . import signal_audit as dispatch
    from . import tabletop_audit as support

    f = r["route"]
    alarm = f["lookout"]["alarm"]
    helper = j[-1]["world"]["situation"]["signal"]["responder"]
    w = j[-1]["world"]["situation"]
    style = w["signal"]["style"]
    z = r["rescue"]
    e = r["escape"]
    info = z["news"]
    src = f["contact"]
    person = next(x for x in r["released"] if x["id"] == helper)
    received = [(x["kind"], x["at"], x["public"]) for x in src["news"]["observations"]]
    received.append(("battle", alarm["at"], True))
    c = alarm["call"]
    events = [
        ("alarm", alarm["at"], c["path"] + board.TRACK[67:], c["ds"], c["radius"])
    ]
    times = set()
    for shot in e["log"]:
        when = shot["at"]
        if when in times:
            continue
        times.add(when)
        ds = [
            dice(r["seed"], "tabletop/clash/" + str(len(events)), k, 6) for k in (1, 2)
        ]
        events.append(("combat", when, board.TRACK[shot["i"] :], ds, 10 * sum(ds)))
    for (kind, t, path, ds, rad), row in zip(events, info["events"], strict=True):
        feet = noise.cost(m, path)
        grid.consistent(
            row
            == {
                "kind": kind,
                "at": t,
                "source": path[0],
                "dice": ds,
                "feet": feet,
                "range": rad,
                "audible": feet <= rad,
            },
            "audible intervention",
        )
        if feet <= rad:
            received.append((kind, t, False))
    if not e["hp"]:
        received.append(("fall", e["at"], True))
    mail = z["mail"]
    when = mail["order"]["at"]
    limit = mail["order"]["limit"]
    require(
        when == f["told"]["at"] - 6 == limit - 300
        and mail["order"]["offset"] == [-105, -50, 0]
        and mail["order"]["party"] == dispatch.PARTY
        and mail["order"]["receiver"] == helper
        and mail["order"]["consent"],
        "unapproved team change",
    )
    cue = mail["cue"]
    require(bool(e["trail"]) == bool(cue), "impossible second call")
    if cue:
        t, _, pos, *_ = e["trail"][0]
        require(
            cue["at"] == t
            and cue["i"] == pos
            and cue["hit"]
            == [dice(r["seed"], "lookout/own-signal", k, 6) for k in (1, 2)]
            and cue["radius"] == sum(cue["hit"]) * 50,
            "wrong repeat signal",
        )
        expect = {p: board.COVE for p in dispatch.PARTY if p != W}
        expect[helper] = board.ZONES.index(src["site"])
        for k, i in expect.items():
            feet = noise.cost(m, board.TRACK[min(pos, i) : max(pos, i) + 1])
            grid.consistent(
                {
                    "at": t,
                    "listener": k,
                    "content": "meet" if feet <= cue["radius"] else "nothing",
                    "feet": feet,
                }
                in cue["readings"],
                "different listener position",
            )
            if (
                k == helper
                and feet <= cue["radius"]
                and not any(x[0] == "request" for x in received)
            ):
                received.append(("request", t, False))
        require(
            all(
                x["content"] != "meet"
                for x in cue["readings"]
                if x["listener"] not in expect
            ),
            "shared cipher",
        )
    obs = info["observations"]
    require(
        all(set(x) == {"kind", "at", "public"} for x in obs)
        and sorted(received) == sorted((x["kind"], x["at"], x["public"]) for x in obs),
        "premature signal",
    )
    commits = {}
    due = min(
        [limit] + [t + 6 for _, t, public in received if not public or style == "open"]
    )
    for x in info["orders"]:
        t = x["at"]
        current = obs[: x["knowledge"]]
        require(
            t not in commits
            and all(y["at"] <= t for y in current)
            and all(y["at"] >= t for y in obs[x["knowledge"] :]),
            "dated order",
        )
        prior = [y[-1] for y in z["costs"] if y[0] < t]
        slots = prior[-1] if prior else person["slots"]
        direct = {q["kind"] for q in current if not q["public"] or style != "private"}
        begin = min(
            [limit]
            + [q["at"] + 6 for q in current if not q["public"] or style == "open"]
        )
        urgent = t >= limit or "request" in direct or "battle" in direct
        cover = t >= limit or "fall" in direct
        caster = person["role"] == "Bard"
        shield = (
            caster
            and cover
            and slots[0] >= 1
            and slots[1] >= 2
            and slots[3] >= 1
            and sum(slots[3:]) >= 3
            and r["first"]["night"] - t >= 300
        )
        require(
            t >= begin >= due
            and x
            == {
                "at": t,
                "knowledge": len(current),
                "slots": slots,
                "start": begin,
                "canGo": True,
                "emergency": urgent,
                "jump": caster and slots[3] >= 2 and urgent,
                "protect": shield,
                "reckless": False,
            },
            "unfunded dispatch",
        )
        commits[t] = x
    support.receipts(m, j, r, due, commits)


def check(m, j, r):
    from . import signal_audit as dispatch

    f = r["route"]
    w = j[-1]["world"]
    config = w["situation"]
    require(
        w["seed"] == r["seed"]
        and f["before"]["identity"] == j[0]
        and not f["rankEligible"]
        and not r["first"]["faults"]
        and f["before"]["slots"] == r["released"][0]["slots"]
        and not w["survey"]
        and "packet" not in config,
        "unpaid opening",
    )
    turns = travel(m, r)
    check_hits(m, j, r, turns)
    noise.responder(m, j, r)
    alert = f["lookout"]["alarm"]
    require(bool(alert) == bool(r["escape"]) == bool(r["rescue"]), "unfinished branch")
    # A cry heard at B6 cannot change the earlier inbound sighting.
    aware = noise.heard(f["deep"]["call"], "vault-assassin/0")
    if aware and any(
        x["dir"] == 1 and not x["repeat"] for x in f["lookout"]["windows"]
    ):
        require(
            not any(
                x["dir"] == -1 and any(t["action"] == "search" for t in x["turns"])
                for x in f["lookout"]["windows"]
            ),
            "cannot backdate suspicion",
        )
        config = {**config, "lookout": {**config["lookout"], "infer": "positive"}}
    request = {**j[-1], "world": {**w, "situation": config}}
    watch.windows(m, (*j[:3], request), r["first"], f, adjacent=True)
    if alert:
        dispatch.initial_alarm(m, j, r)
        intervention(m, j, r)
    from . import cavern_return

    cavern_return.verify(m, j, r)
