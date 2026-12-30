"""Read matched arrivals, abilities and endpoints. Do not infer failure from an unknown continuation."""

import json
import lzma
from collections import Counter
from contextlib import ExitStack
from itertools import product

from strength.adventure import ability_station as repeat
from strength.adventure import exit_confirm
from strength.adventure import opening_review as road
from strength.adventure import rotation_report as reference
from strength.adventure import rotation_scoring as rotation
from strength.adventure.chain_catalog import require

trial = repeat.trial
rules = trial.rules
day = trial.day
paired = trial.paired
GRIDS = trial.GRIDS
OPEN = "openings.jsonl.xz"
FORT = "station.jsonl.xz"
PRIOR = (
    road.PUBLIC / road.TAPE,
    paired.PUBLIC / paired.TAPE,
    reference.PUBLIC / reference.TAPE,
)
N = repeat.N
AREAS = ("road", "same", "fast")
FIELDS = ("selfSafe", "friends", "dead", "open")
INJURIES = ("first", "losses", "unresolved", "arrived", "trip")
SUBJECTS = list(rules.CARDS) + ["reserve"]


def arms(tag):
    return ("off", *rules.CARDS[tag][2]) if tag != "reserve" else ("off",)


def validate_event(key, stat, active):
    require(
        stat.keys() <= set(rules.CONDITIONS)
        and all(type(x) is int and x >= 0 for x in stat.values()),
        "unknown event",
    )
    a = Counter(stat)
    ready = a["met"] - a["spent"] - a["shared"]
    require(
        0 <= ready <= a["met"] <= a["seen"]
        and a["fired"] == (ready if active else 0)
        and a["critical"] <= a["fired"]
        and a["otherTurn"] <= a["fired"],
        "unpaid or duplicated effect",
    )
    bound = {"heart": 10, "hunt": 10, "force": 6}
    lo, hi = 0, 0
    if key in bound:
        lo = a["fired"] + a["critical"]
        hi = lo * bound[key]
    elif key == "lives":
        lo, hi = a["fired"] * 14, a["fired"] * 23
    require(lo <= a["bonus"] <= hi, "unbound dice")
    return a


def room_events(tag, arm, room, sample):
    features = rules.CARDS[tag][2][-1].split("+")
    require(set(sample) == set(features), "unknown or missing feature")
    counts = {k: validate_event(k, b, k in arm.split("+")) for k, b in sample.items()}
    if tag == "viking":
        require(not counts["axe"]["met"], "unpaid equipment change")
    if tag == "dungeon" and room == "mouth":
        require(not counts["hunt"]["met"], "nonqualifying construct")
    return counts


def proof(z, slot):
    t = day.assess(z[0], z[1], slot)
    t["passable"] = z[0][10]
    if z[1] is None:
        require(z[2:] == [None, [], [], []], "unobserved delivery")
    else:
        day.contact(z, t, "respond")
    require(t["selfSafe"] + t["friends"] + t["dead"] + t["open"] == 4, "missing people")
    return t


def episodes(tag, arm, z, book, slot, hist):
    status = proof(z, slot)
    require(
        (len(hist) == N if status["arrived"] else not hist),
        "rerolling a non-arrival or missing trials",
    )
    if tag == "reserve":
        require(not book, "reserve cannot spend a subclass ability")
    else:
        require(
            {"trail", "den"} <= book.keys() <= set(trial.SITES)
            and ("station" in book) == bool(hist),
            "missing contact",
        )
    checked = [z]
    fort = []
    if hist:
        pin = hist[0][0]
        require(
            len(pin) == 64
            and hist[0][1] == z[1:]
            and hist[0][2] == book.get("station"),
            "different first station",
        )
        for j, (p, run, ledger) in enumerate(hist):
            require(
                p == pin and (ledger is None) == (tag == "reserve"), "different entry"
            )
            if tag != "reserve":
                fort.append(ledger)
            if j:
                checked.append([z[0], *run])
    scores = [status] + [proof(q, slot) for q in checked[1:]]
    require(
        all(
            tuple(a[k] for k in INJURIES) == tuple(status[k] for k in INJURIES)
            for a in scores
        ),
        "changed patrol",
    )
    entries = {k: [v] for k, v in book.items() if k != "station"}
    if fort:
        entries["station"] = fort
    counts = {
        room: [room_events(tag, arm, room, log) for log in series]
        for room, series in entries.items()
    }
    return checked, scores, counts


def field(scores, n):
    base = scores[0]
    out = Counter({k: base[k] for k in INJURIES})
    for k in (*FIELDS, "finish", "laterLoss"):
        out[k] = sum(row[k] for row in scores[:n]) if base["arrived"] else n * base[k]
    out["lower"] = n * base["first"] + 9 * out["finish"]
    out["upper"] = n * base["upper"]
    out["unconfirmed"] = n - out["finish"]
    out["visits"] = n * base["arrived"]
    out["starts"] = 1
    require(
        out["lower"] <= out["upper"] <= 12 * n
        and out["first"] + out["losses"] + out["unresolved"] == 3,
        "wrong allocation",
    )
    return out


def colossus(outcome, terminal):
    require(
        terminal["dead"] == outcome["dead"]
        and terminal["crossed"] == outcome["crossed"]
        and terminal["selfSafe"]
        + terminal["friends"]
        + terminal["dead"]
        + terminal["open"]
        == 4
        and 0 <= terminal["friends"] <= 3,
        "incompatible endpoint",
    )
    return Counter(
        starts=1,
        engine=outcome["engine"],
        acquired=outcome["acquired"],
        finish=outcome["delivered"],
        lower=outcome["delivered"],
        upper=1,
        unconfirmed=1 - outcome["delivered"],
        **terminal,
    )


def historical(cases, folder, stack):
    old, past, ref, base, second = [
        stack.enter_context(lzma.open(path))  # noqa: SIM115 - one shared ExitStack
        for path in (*PRIOR, folder / OPEN, folder / FORT)
    ]
    next(old)
    labels = {(i, h): name for i, h, name, _, _ in json.loads(next(past))}
    for j, role in enumerate(cases):
        seed, lines, *_ = json.loads(next(old))
        c, slot, records, *_ = json.loads(next(past))
        f, where, gear, witness = json.loads(next(ref))
        e, at, teams = json.loads(next(base))
        r, position, reruns = json.loads(next(second))
        require(
            seed == c == f == e == r == role.seed
            and slot == where == at == position == role.order.index(0),
            "unmatched rotation",
        )
        opening = {
            (i, h): (load, points)
            for (offset, i, h, z, k), load, points in lines
            if offset == j and not z and k == "base"
        }
        giant = {(i, h): (load, points) for i, h, load, points in records}
        rest = {(tag, g, a): v for tag, g, a, v in reruns}
        require(
            len(rest) == len(reruns) and [u[0] for u in teams] == SUBJECTS,
            "wrong coverage",
        )
        roster = {}
        for tag, i, h, load, runs in teams:
            label = rules.CARDS[tag][0] if tag != "reserve" else "Ref"
            require(
                labels[i, h] == label and opening[i, h][0] == giant[i, h][0] == load,
                "other hand or equipment",
            )
            require(
                [(a, b) for a, b, *_ in runs] == list(product(GRIDS, arms(tag))),
                "duplicate or missing arm",
            )
            for g, a, z, paths, book in runs:
                gi = GRIDS.index(g)
                if a == "off":
                    require(
                        z[0] == opening[i, h][1][gi][1] and paths == giant[i, h][1][gi],
                        "off differs from historical input",
                    )
                key = tag, g, a
                raw, scores, counts = episodes(tag, a, z, book, slot, rest.pop(key, []))
                if tag == "reserve":
                    require(
                        gear == load and witness[gi][0] == g and raw == witness[gi][2],
                        "changed reserve route",
                    )
                modes = paired.validate_modes(paths)
                people = exit_confirm.identities("cards", seed, slot, tag, a, g, paths)
                roster[key] = (
                    scores,
                    [colossus(x, y) for x, y in zip(modes, people, strict=True)],
                    counts,
                )
        require(not rest, "orphan repeat")
        yield j, seed, roster
    # The input deck also has one trailer for legal hands never sampled in the rotations.
    # These do not add an opening or a vote.
    held, _ = json.loads(next(old))
    require(
        held
        and all(row[0][3:] == [True, "base"] and row[0][3] is True for row in held)
        and len({tuple(row[0][1:3]) for row in held}) == len(held),
        "unmarked or duplicate held hand",
    )
    require(all(not f.read(1) for f in (old, past, ref, base, second)), "extra records")


def read_all(folder):
    people = tuple(rotation.Start(*k) for k in trial.pilot.draws())
    rotation.Rotation((people[:286], people[286:]))
    with ExitStack() as stack:
        yield from historical(people, folder, stack)
