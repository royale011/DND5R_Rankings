"""Verify observed turns on 1A, retaining d4 siblings even for a triggered policy."""

import json
from collections import defaultdict

from . import scout_review as review
from . import slot_order, slot_report
from . import slot_road_review as previous
from . import turn_capture as source
from . import turn_delay as delay
from . import turn_ledger as timeline
from . import turn_pair as pair
from . import turn_plan as tactic
from . import turn_priority as priority
from .chain_catalog import require
from .ritual_trials import load
from .validation import digest

SEATS = timeline.PEOPLE
OBSERVED = ("two", "intervene", "ordered", "front")
ROUTES = source.ARMS + ("priority",) + tactic.ARMS + delay.ARMS
BASE = {
    "support": "two",
    "priority": "two",
    **{k: "two" for k in OBSERVED if k != "two"},
    **{k: "support" for k in tactic.ARMS},
    **{k: delay.source(k) for k in delay.ARMS},
}
TAG = source.TAG
PLACES = ("h2", "snake", "rubble", "torrent", "h6", "h7", "h8")


def slotkey(x):
    return (*delay.key(x), review.proof.v.wave(x)["asked"] or 0)


def view(x):
    return {k: v for k, v in x.items() if k != "turnLedger"}


def response(mark, arm):
    f = mark["forecast"]
    slot_order.check(mark)
    order = f["lineup"]
    patient = f["patient"]
    healer = f["healer"]
    require(
        patient in range(4) and healer["slots"] >= 0 and healer["range"] >= 0,
        "unreachable ally",
    )
    usable = (
        patient != 1
        and healer["standing"]
        and healer["slots"]
        and healer["word"]
        and healer["sameSide"]
        and healer["range"] <= 60
        and not healer["occupied"]
    )
    before = (order.index(1) - order.index(16)) % 5 < (
        order.index(patient) - order.index(16)
    ) % 5
    timely = bool(usable and before)
    needed = {
        "always": True,
        "later": not usable,
        "timely": not timely,
        "team": not timely and not f["ready"],
    }[arm]
    require(
        (mark["reason"] == "front") == needed
        and mark["before"] - mark["after"] == int(needed),
        "unissued emergency",
    )
    return int(bool(usable)), int(timely), int(bool(f["ready"]))


def origin(work, arm, label, group):
    raw = load(source.location(work, arm), label)
    header = json.loads((slot_report.PUBLIC / "evidence.json").read_bytes())["1A"]
    require(
        digest(raw) == header["blocks"][arm + "/" + label][1]
        and len(raw) == len(group),
        "different baseline",
    )
    for x, y in zip(group, raw, strict=True):
        require(view(x) == y, "observer affected play")


def actors(x):
    return {v["label"]: v for v in x["marks"]}


def audit_turn(x, arm, opening, patient):
    t = x.get("triage")
    if arm == "priority" and t:
        require(
            t["choice"] == next(n for n in t["following"] if n in t["candidates"])
            and t["original"] in t["candidates"]
            and len(set(t["candidates"])) >= 2
            and set(t["following"]) == set(SEATS) - {"cleric"},
            "changed visible order",
        )
        candidates = []
        for room in x["turnLedger"]:
            if room["name"] != t["room"]:
                continue
            for index, z in enumerate(room["turns"]):
                if (z["at"], z["rd"], z["seat"]) != (t["at"], t["round"], 1):
                    continue
                # H2 numbers the local sentries and wolves without remote
                # reinforcements. The real clock always keeps the full order.
                smaller = sum(
                    a["phase"] == "turn" and a["rd"] == z["rd"] and a["seat"] < 22
                    for a in room["turns"][:index]
                )
                ordinal = smaller if room["name"] == "h2" else z["ord"]
                require(ordinal == t["ordinal"], "wrong priest")
                candidates.append(z)
        require(len(candidates) == 1, "ambiguous priest turn")
        live = candidates[0]
        require(
            any(
                SEATS[j] == t["choice"] and not a[0] and b[0]
                for j, a, b in live["changes"]
            ),
            "no rescue",
        )
    special = arm in tactic.ARMS
    if special or arm == "support":
        # Only the march order can change before a possible emergency.
        require(
            all(
                x[k] == opening[k]
                for k in (
                    "road",
                    "obstacles",
                    "look",
                    "cargo",
                    "survey",
                    "contact",
                    "exit",
                )
            ),
            "changed post",
        )
        require(
            actors(x).get("west") == actors(opening).get("west"),
            "unpaid shift of position",
        )
        if x.get("west"):
            initial = x.get("firstWest") or x["west"]
            original = opening.get("firstWest") or opening["west"]
            require(
                initial["at"] == original["at"] and initial["lead"] in SEATS,
                "earlier start",
            )
            if special:
                require(
                    initial["starting"] == original["starting"], "different party line"
                )
    if not special:
        return
    shots = [a for a in x["allocation"] if a.get("forecast")]
    done = False
    for mark in shots:
        require(
            not done and mark["front"] and mark["wounded"] and not mark["fallen"],
            "later exception",
        )
        response(mark, arm)
        done = mark["reason"] == "front"
    if not done:
        require(
            all(x[k] == opening[k] for k in x if k not in ("q", "allocation")),
            "changed without expenditure",
        )
    else:
        pre = x["allocation"]
        for l, r in zip(pre, opening["allocation"], strict=False):
            if l.get("reason") == "front":
                require(
                    all(
                        l[k] == r[k] for k in r if k not in ("reason", "spell", "after")
                    )
                    and r["reason"] == "conserve",
                    "different shot",
                )
                break
            require(
                {k: v for k, v in l.items() if k != "forecast"} == r,
                "different opening",
            )


def next_bite(x, mark, events):
    """Only after play. Did the very next snake turn drop that front character?"""
    start = [
        (i, j)
        for i, a in enumerate(x["turnLedger"])
        if a["name"] == "h4"
        for j, t in enumerate(a["turns"])
        if (t["at"], t["rd"], t["seat"]) == (mark["at"], mark["round"], 0)
    ]
    require(len(start) == 1, "ambiguous preventive decision")
    i, j = start[0]
    ts = x["turnLedger"][i]["turns"]
    require(
        any(u[0] == "wizard" and u[1] == mark["spell"] for u in ts[j]["actions"]),
        "unissued forecast",
    )
    enemy = next(
        (
            k
            for k in range(j + 1, len(ts))
            if ts[k]["phase"] == "turn" and ts[k]["seat"] == 16
        ),
        None,
    )
    drop = next(
        (
            v
            for v in events
            if v["visit"] == i
            and v["step"] == enemy
            and v["patient"] == mark["forecast"]["patient"]
            and v["cause"] == "snake"
        ),
        None,
    )
    return drop["status"] if drop else "standing"


def describe(x, arm, basis=None):
    grid, seed, face = slotkey(x)
    raw = digest([arm, x])
    leaf = previous.book.facts(x, "aid-main", "fresh", arm, None, None)
    state = leaf["life"]
    group = timeline.episodes(x)
    t = x.get("triage")
    caller = (
        next((a for a in x["allocation"] if a.get("forecast")), None)
        if arm in tactic.ARMS
        else None
    )
    conditions = response(caller, arm) if caller else (0, 0, 0)
    chosen, expected, key = "", "", ""
    if caller:
        require(basis is not None, "missing pressure control")
        chosen = next_bite(x, caller, group)
        other, events = basis
        # The unmodified timeline pays for the cantrip at the same place.
        expected = next_bite(other, caller | {"spell": "Ray of Frost"}, events)
        key = digest(
            [caller["at"], caller["round"], caller["target"], caller["forecast"]]
        )
    stock = previous.resources.measurements(x)
    west = actors(x).get("west")
    ward = west["body"][1] if west else None
    first = x.get("firstWest") or x.get("west")
    price = sum(p[2] == "Healing Word" for p in x["cost"])
    opportunities = {k + "Case": int(bool(delay.offer(x, k))) for k in delay.ARMS}
    return dict(
        grid=grid,
        seed=seed,
        arm=arm,
        face=face,
        forced=leaf["forced"],
        receipt=raw,
        life=state,
        cargo=leaf["cargo"],
        openHostage=leaf["openHostage"],
        guideDead=leaf["guideDead"],
        denFirst=stock["denFirst"],
        denCleric=stock["denCleric"],
        denHP=stock["denHP"],
        actualBite=chosen,
        baselineBite=expected,
        firstCast=int(bool(caller and caller["reason"] == "front")),
        exposureKey=key,
        hostage=leaf["hostage"],
        arrived=int(any(z["to"] == "h6" for z in x["legs"])),
        west=leaf["west"],
        safe=state.count("V"),
        dead=state.count("D"),
        unknown=state.count("?"),
        subjectSafe=int(state[0] == "V"),
        othersSafe=state[1:].count("V"),
        clericSafe=int(state[1] == "V"),
        lead=first["lead"] if first else "",
        backupSlots=ward[3][0] if ward else "",
        otherLead=int(bool(first and first["lead"] != "cleric")),
        words=price,
        leadRisk=int(any(tactic.eligible(v) for v in x["allocation"])),
        exposed=int(caller is not None),
        canHelp=conditions[0],
        inTime=conditions[1],
        canAttack=conditions[2],
        emergency=sum(t["reason"] == "front" for t in x["allocation"]),
        multiple=int(bool(t)),
        retarget=int(bool(t and t["original"] != t["choice"])),
        **opportunities,
        **pair.effects(x, group),
    ), group


def params(old, run, name):
    if name in source.ARMS:
        folder = run / "run" / name
        return (
            folder,
            source.bind(old, folder, name),
            [x["q"] for x in source.ancestry(old, name)],
        )
    if name in tactic.ARMS:
        folder = run / "forecast" / name
        return folder, tactic.bind(old, folder), tactic.questions(run / "run", name)
    if name == "priority":
        return run / "priority", priority.bind(run), priority.inputs(run)
    baseline = run / "run" / delay.source(name)
    dest = run / "defer" / name
    return dest, delay.bind(baseline, dest), delay.enroll(baseline, name)


def compare(before, after, stage, first, next_events):
    op = delay.offer(before, stage)
    if not op:
        require(
            not after["deferred"]
            and all(after[k] == before[k] for k in before if k != "q"),
            "changed without offer",
        )
        return None
    matched = pair.link(before, after, op, first, next_events)
    return matched


def ledger(old, prior, work):
    header = slot_report.verified()
    proof = review.proof
    reg = load(old / "starts", "full")
    require(
        digest(reg) == source.old.road.census.proof.prior.public()["probes"]["full"],
        "changed road",
    )
    observations = {proof.v.address(x): x for x in reg}
    meta = {"blocks": {}, "geometry": {}}
    data = []
    events = []
    links = []
    baseline = defaultdict(dict)
    basis = defaultdict(dict)
    for arm in ROUTES:
        folder, codes, qs = params(prior, work, arm)
        if not qs:
            continue
        free = {}
        trials = {}
        sample = {}

        def take(
            label,
            panel,
            *,
            arm=arm,
            folder=folder,
            codes=codes,
            free=free,
            trials=trials,
            sample=sample,
        ):
            key = arm + "/" + label
            group = previous.book.inspect(
                folder, folder, key, codes[label], panel, meta
            )
            review.geometry(group, meta, key, folder, codes[label])
            if arm in OBSERVED:
                origin(prior, arm, label, group)
            for x in group:
                k = delay.key(x)
                idx = slotkey(x)
                if label == TAG:
                    free[k] = x
                else:
                    require(free[k]["survey"] == x["survey"], "changed scout")
                    previous.book.evidence.exact_join(free[k], x)
                proof.verify(x, observations[proof.v.address(x)], "full")
                matter, ev = describe(
                    x,
                    arm,
                    (baseline["support"][idx], basis["support"][idx][1])
                    if arm in tactic.ARMS
                    else None,
                )
                require(idx not in trials, "duplicate outcome")
                if arm in ("two", "support"):
                    baseline[arm][idx] = x
                    basis[arm][idx] = matter, ev
                if arm == "support" or arm in tactic.ARMS or arm == "priority":
                    ref = baseline[BASE[arm]][idx]
                    audit_turn(x, arm, ref, ev)
                    t = x.get("triage")
                    if arm == "priority" and (not t or t["original"] == t["choice"]):
                        require(
                            all(x[k] == ref[k] for k in ref), "changed before priority"
                        )
                trials[idx] = x
                sample[idx] = matter, ev
                data.append(matter)
                events.extend(pair.episode(matter["receipt"], e) for e in ev)
            print("verified", key, len(group), flush=True)

        take(TAG, qs)
        for phase, requests in source.old.road.faces(free.values()).items():
            if requests:
                take(phase + "-main", requests)
        if arm not in delay.ARMS:
            continue
        ref = BASE[arm]
        original = baseline[ref]
        for k in free:
            before = {f for g, s, f in original if (g, s) == k}
            after = {f for g, s, f in trials if (g, s) == k}
            for i in (before, after):
                require(i in ({0}, {1, 2, 3, 4}), "partial dice")
            for face in sorted(before | after if before == after else {1, 2, 3, 4}):
                x = (*k, face if face in before else 0)
                y = (*k, face if face in after else 0)
                a, ae = basis[ref][x]
                z, ze = sample[y]
                facts = compare(original[x], trials[y], arm, ae, ze)
                if facts is not None:
                    links.append(
                        dict(
                            grid=k[0],
                            seed=k[1],
                            arm=arm,
                            face=face,
                            regularKey=a["receipt"],
                            laterKey=z["receipt"],
                            **facts,
                        )
                    )
    meta["primary"] = source.old.road.census.captive_report.primary(
        header, meta["geometry"]
    )
    return data, events, links, meta
