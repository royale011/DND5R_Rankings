"""Read-only check of information, response, custody and actual invoices."""

from collections import Counter

from . import grid_policy as grid
from . import lookout_outcome as flight
from . import signal_audit as old
from . import tabletop_archive as archive
from . import tabletop_cover as cover
from . import tabletop_panel as panel
from .dens_grid import COVE, TRACK, ZONES, price, span
from .field_profiles import require
from .grasp_audit import dice
from .perch_audit import B, G, H, W
from .wing_audit import spell


def timeline(m, j, r):
    z = r["rescue"]
    news = z["news"]
    role, _plan, name, _team, _, req = j
    is_bard = role == "Ref"
    route = panel.scout(r)
    esc = r["source"]["retreat"] if is_bard else r["escape"]
    alarm = route["lookout"]["alarm"]
    shots = (esc["alarm"] if is_bard else esc)["log"]
    seed = req["world"]["seed"]
    c = alarm["call"]
    cue = z["mail"]["cue"]
    paths = [("alarm", alarm["at"], c["path"] + TRACK[67:], c["ds"], c["radius"])]
    times = set()
    for a in shots:
        t = a["at"]
        if t in times:
            continue
        times.add(t)
        ds = [dice(seed, "tabletop/clash/" + str(len(paths)), n, 6) for n in (1, 2)]
        paths.append(
            ("combat", t, TRACK[a["i"] :], ds, sum(ds) * (50 if name == "loud" else 10))
        )
    obs = [("battle", alarm["at"], True)]
    for (kind, t, path, ds, radius), event in zip(paths, news["events"], strict=True):
        feet = old.trace(m, path)
        grid.consistent(
            event
            == {
                "kind": kind,
                "at": t,
                "source": path[0],
                "dice": ds,
                "feet": feet,
                "range": radius,
                "audible": radius >= feet,
            },
            "different hearing distance",
        )
        if (
            radius >= feet
            and name != "silent"
            and (kind == "alarm" or name != "alarmOnly")
        ):
            obs.append((kind, t, False))
    helper = req["world"]["situation"]["signal"]["responder"]
    if not esc["hp"]:
        obs.append(("fall", esc["at"], True))
    if cue and any(
        x["listener"] == helper and x["content"] == "meet" for x in cue["readings"]
    ):
        obs.append(("request", cue["at"], False))
    require(
        all(set(x) == {"kind", "at", "public"} for x in news["observations"])
        and sorted(obs)
        == sorted((x["kind"], x["at"], x["public"]) for x in news["observations"]),
        "unknown or omitted information",
    )
    deadline = z["mail"]["order"]["limit"]
    due = min(
        [deadline] + [t + 6 for _, t, public in obs if not public or name == "open"]
    )
    if not is_bard:
        old.heard(m, j, r)
    else:
        require(
            not cue
            and z["mail"]["order"]["offset"] == [-105, -50, 0]
            and z["mail"]["order"]["at"]
            == route["reported"]["told"]["at"] - 6
            == deadline - 300
            and z["mail"]["order"]["receiver"] == H
            and z["mail"]["order"]["party"] == [B, G, W, H],
            "wrong agreement",
        )
        notes = z["mail"]["course"]["log"]
        moves = [e for e in r["source"]["first"]["log"]["mapLog"] if e[2] == "move"][
            :21
        ]
        require(
            len(notes) == 21
            and notes
            == [
                [k, t, token, old.board.delta(TRACK[-k], TRACK[-k - 1])]
                for k, (t, i, _, token, ch) in enumerate(moves, 1)
                if k == i
            ],
            "unmeasured rendezvous",
        )
    actors = {e["id"]: e for e in r["released"]}
    rescuer = actors[helper]
    slots = rescuer["slots"]
    Counter()
    commits = {}
    for v in news["orders"]:
        now = v["at"]
        history = news["observations"][: v["knowledge"]]
        require(
            all(q["at"] <= now for q in history)
            and all(q["at"] >= now for q in news["observations"][v["knowledge"] :]),
            "message backdated",
        )
        admitted = {q["kind"] for q in history if not q["public"] or name != "private"}
        start = min(
            [deadline]
            + [q["at"] + 6 for q in history if not q["public"] or name == "open"]
        )
        emergency = "request" in admitted or now >= deadline or "battle" in admitted
        deep = "fall" in admitted or now >= deadline or name == "bold"
        paid = [bill for bill in z["costs"] if bill[0] < now]
        remaining = paid[-1][-1] if paid else slots
        caster = rescuer["role"] == "Bard"
        if caster:
            require(
                {"Dimension Door", "Invisibility", "Healing Word"}
                <= set(rescuer["prepared"]),
                "missing spell",
            )
        protect = (
            caster
            and name != "careful"
            and deep
            and all(a >= b for a, b in zip(remaining, (1, 2, 0, 1)))
            and sum(remaining[3:]) >= 3
            and panel.opening(r)["night"] - now >= 300
        )
        require(
            now >= start >= due
            and now not in commits
            and v
            == {
                "at": now,
                "knowledge": len(history),
                "slots": remaining,
                "start": start,
                "canGo": True,
                "emergency": emergency,
                "jump": caster and remaining[3] >= 2 and (emergency or name == "bold"),
                "protect": protect,
                "reckless": name == "bold",
            },
            "invalid sortie",
        )
        commits[now] = v
    require(bool(commits) == z["aid"]["joined"], "missing dispatch")
    return due, commits


def receipts(m, j, r, due, orders):
    z = r["rescue"]
    scout, helper = z["people"]
    S, R = scout["id"], helper["id"]
    is_bard = j[0] == "Ref"
    require(
        S == (B if is_bard else W)
        and R == (B if j[3] == "fixed" and not is_bard else H)
        and not z["rankEligible"]
        and z["status"] not in ("bounded", "dusk")
        and z["at"] < panel.opening(r)["night"],
        "unfinished response",
    )
    seed = j[-1]["world"]["seed"]
    first = r["source"]["retreat"] if is_bard else r["escape"]
    if not first["hp"]:
        sequence = old.sequence(j, {"seed": seed, "released": r["released"]})
        sequence["slots"] = [
            [S if actor == W else actor, score] for actor, score in sequence["slots"]
        ]
        require(
            z["order"] == sequence,
            "changed initiative",
        )
    slots = next(a["slots"] for a in r["released"] if a["id"] == R)
    bills = iter(z["costs"])
    ids = {}
    used = set()
    for t, who, token, op, ch, to, changes in z["moves"]:
        require(
            token not in ids and who in (S, R) and (who != R or t >= due),
            "unobserved rescue",
        )
        ids[token] = (who, op, to, changes)
        if ch in ("main", "bonus"):
            require((who, t, ch) not in used, "second action")
            used.add((who, t, ch))
        if op in ("signal-spell", "signal-conceal"):
            rank = 2 if op == "signal-conceal" else 1 if to == S else 4
            require(who == R == B and t not in used, "second spell")
            used.add(t)
            after = spell(slots, rank)
            require(next(bills, None) == [t, token, True, slots, after], "unpaid spell")
            slots = after
    require(next(bills, None) is None and slots == helper["slots"], "lost slots")
    if is_bard:
        exits = z["exits"]
        bills = z["scoutPayments"]
        require(len(exits) == len(bills) <= 1, "unfunded extraction")
        left = r["source"]["probe"]["after"]
        if exits:
            t, token, target, cells = exits[0]
            require(
                target == "cove"
                and cells == [[r["source"]["probe"]["where"], target]]
                and bills[0] == [t, token, True, left, spell(left, 4)]
                and span(
                    m, TRACK[ZONES.index(r["source"]["probe"]["where"])], TRACK[-1]
                )
                <= 500,
                "unknown departure",
            )
            left = bills[0][-1]
        require(left == scout["slots"], "substitute spell reset")
    else:
        old.crossfire(m, j, r)
    counter = Counter()
    seen = None
    post = False
    covered = False
    clock = {}
    spent = Counter()
    odd = {}
    for e in z["aid"]["bark"]:
        op = e["op"]
        t = e["at"]
        if op == "save":
            require(
                e["face"] == dice(seed, f"call/save/{e['id']}/{e['tick']}", 1, 20),
                "changed save",
            )
        if op in ("stand", "rise", "ashore"):
            spent[S if op == "stand" else R, t] += 10 if op == "ashore" else 15
        if op == "step":
            k = e["who"], t
            a, b = e["from"], e["to"]
            charge, carry = price(m, TRACK[a], TRACK[b], odd.get(k, 0))
            odd[k] = carry
            spent[k] += charge * (1 + int(e["drag"]))
            grid.consistent(
                abs(a - b) == 1
                and spent[k] == e["paid"] <= e["cap"]
                and carry == e["odd"],
                "movement or drag",
            )
            transitions = [[k[0], ZONES[a], ZONES[b]]]
            if e["drag"]:
                transitions.append([S, ZONES[a - 1], ZONES[a]])
            require(
                sorted(ids[e["id"]][-1]) == sorted(transitions), "unrecorded movement"
            )
            if k[0] == R:
                if b == 111:
                    post = True
                require(b >= 111 or post, "skipped meeting")
                require(
                    b >= 110 or b > a or seen or covered or j[2] == "bold",
                    "blind pursuit",
                )
        if op == "turn":
            k = e["who"], t
            require(
                k not in clock
                and spent[k] == e["paid"] <= e["cap"]
                and (k[0] != R or t in orders),
                "extra turn",
            )
            clock[k] = e
        if op == "veil":
            require(
                orders[t]["protect"]
                and post
                and not covered
                and ids[e["id"]][1] == "signal-conceal",
                "free cover",
            )
            covered = True
        if op in ("sight", "moving", "find-dead"):
            grid.consistent(old.can_see(e["from"], e["found"]), "unseen scout")
            if op == "sight":
                seen = e
        if op == "jump":
            grid.consistent(span(m, TRACK[e["from"]], TRACK[e["to"]]) <= 500, "too far")
            if e["to"] == 111:
                require(
                    not post
                    and orders[t]["jump"]
                    and e["from"] == COVE
                    and e["passengers"] == [R],
                    "jump before warning",
                )
                post = True
            else:
                require(
                    seen
                    and e["passengers"] == [R, S]
                    and e["to"] == COVE
                    and z["mail"]["order"]["consent"]
                    and span(m, TRACK[e["from"]], TRACK[e["start"]]) <= 5,
                    "false recovery",
                )
        if op == "heal":
            require(
                seen
                and old.can_see(e["from"], e["target"])
                and span(m, TRACK[e["from"]], TRACK[e["target"]]) <= 60
                and e["mod"] == 5,
                "unseen treatment",
            )
            expected = []
            for _ in range(2):
                counter[op] += 1
                expected.append(dice(seed, "call/heal", counter[op], 4))
            require(e["dice"] == expected, "altered heal")
        if op == "medicine":
            counter[op] += 1
            require(
                seen
                and e["d"] == dice(seed, "call/medicine/" + R, counter[op], 20)
                and e["stable"] == (e["d"] + e["mod"] >= 10),
                "altered medicine",
            )
    require(set(spent) <= clock.keys(), "unaccounted movement")
    for person in z["people"]:
        final = next(v for v in r["final"] if v["id"] == person["id"])
        require(
            (person["hp"], person["site"], person["slots"])
            == (final["hp"], final["where"], final["slots"]),
            "returned actor reset",
        )


def verify(m, j, r):
    role, _plan, style, _team, _, q = j
    w = q["world"]
    seed = w["seed"]
    require(
        w["situation"]["west"]["frame"]
        and w["situation"]["lookout"]["infer"] == "repeat",
        "wrong screen",
    )
    if style == "extended" and panel.quick(panel.opening(r)):
        opts = w["situation"]
        q = {
            **q,
            "world": {
                **w,
                "situation": {
                    **opts,
                    "lookout": {**opts["lookout"], "infer": "positive"},
                },
            },
        }
    job = (*j[:-1], q)
    body = archive.flat("bard" if role == "Ref" else "scout", r)
    require(
        body["seed"] == seed
        and bool(body["rescue"])
        == bool((body["route"] or {}).get("lookout", {}).get("alarm")),
        "wrong episode",
    )
    old.fixture(body)
    if role == "Ref":
        old.opening(m, job, {**body, "route": None})
        observer = cover.verify if cover.applies(r) else flight.companion
        observer(m, (role, "owl", style, q), r)
    else:
        old.opening(m, job, r)
        old.initial_alarm(m, job, r)
        old.relay(m, job, r)
    if r["rescue"]:
        receipts(m, job, r, *timeline(m, job, r))
