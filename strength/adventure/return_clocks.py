"""How much can the *timing* of a second visit change? Do not award a new trip for free."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from strength.adventure import continuation_review as panel
from strength.adventure import station_earlier as breach
from strength.adventure import station_transfer as delivery
from strength.adventure import via_fork_report as trip
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

if __package__:
    from . import withdraw_trip as sim
else:
    import withdraw_trip as sim

PUBLIC = ROOT / "docs/work-notes/return-clocks-20261226"
TAPE = "withdrawals.jsonl.xz"
BOOK = {
    "7/entries/4/items/0/entry": "2e91a49a1f263c8ee42514a453274211e8fec4755664ea92fdc82ff3e5cf55ac",
    "7/entries/4/items/1/entry": "985b3724d0de25a947325e08e70d2f8be8293b8cc5d4d2ed92d5b2d78201f658",
    "8/entries/2/entries/0": "1385b7f65e3ab00bdbd6bca34f8298d5cf1f318f0520495fa5d35d94f45324ac",
    "8/entries/3/entries/1/entries/2": "b51623bc719a34d6c02f0c8460817cc9bad16a85f66ed60d3745700d767e1acf",
    "9/entries/4/entries/0": "e6422c15a10e003573407649d8deb3b8de755b9d084bf8611f698e6d3750fbb1",
}
N = sim.N
MODES = sim.fork.route.ARRIVAL
DIAG = {"rankEligible": False}
KEY = ("origin", "style", "name", "grid")
FILES = ["payments", "journeys", "effects", "acceptance"]


def possession(staff, party):
    t = Counter()
    for i, b in enumerate(party):
        if sim.trip.check(b[:14], False):
            if b[9] and b[10]:
                t["own"] += 1
            if b[13] and i == staff:
                t["holder"] += 1
    return t


def alternate(land, people):
    # A generous bound. Even a stable or silenced owner might recover or pass a
    # scroll. A carried stone and a possible reader still do not prove travel.
    present = set(land[2])
    require(
        all(bool(b[1]) == (i in present) for i, b in enumerate(people)),
        "wrong position",
    )
    live = {i for i in present if not people[i][4]}
    own = any(people[i][9] and people[i][10] for i in live)
    holder = land[3]
    readers = {i for i in live if people[i][13]}
    loan = holder in present and bool(readers)
    lost = 0 not in present
    return {
        "personal": int(own),
        "loaned": int(loan),
        "changedReader": int(loan and holder not in live),
        "absentStone": int(lost),
        "limitedOpen": int(lost or own),
        "anyOpen": int(lost or own or loan),
    }


def roster(seed, key, seat, z, record, options, results, totals, visits, hands):
    grid = key[-1]
    status = z[0]
    stamp, land, initial, steps = record
    require(
        stamp == digest(z) and options == sim.eligibility(seed, grid, status, record),
        "recomputed payments differ",
    )
    end, people = steps[-1][-1] if steps else initial
    payer = possession(land[3], people)
    has = 0 in land[2]
    awake = sum(b[6] for b in people)
    allready = all(q[6] and q[2] * 2 > q[3] for q in people)
    count = totals[key]
    count.update(alternate(land, people))
    count.update(
        departed=1,
        slotOut=status[5],
        scrollOut=status[6],
        whole=int(status[2] == 7),
        stone=int(has),
        awake=int(awake == 4),
        half=int(allready),
        turns=len(steps),
        slotReady=int(has and payer["own"] > 0),
        scrollReady=int(has and payer["holder"] > 0),
        either=int(has and bool(payer)),
        threshold=int(bool(options)),
        unknownPatrol=3 - (status[0] | status[1]).bit_count(),
    )
    require(
        bool(options) == (has and allready and bool(payer))
        and len(results) == (len(MODES) if options and status[2] == 7 else 0),
        "lost or invented branch",
    )
    if not options:
        return
    payment = options[0]
    slot = payment[2] == "slot"
    op = payment[1]
    count["paidSlot" if slot else "paidScroll"] += 1
    if not results:
        return
    reserve = sum(
        (b[10] - int(slot and i == op)) * b[9] for i, b in enumerate(people)
    ) + int(payment[4] is not None)
    require(
        reserve >= 0
        and status[:5] == [7, 0, 7, 15, 0]
        and not status[10]
        and payment[0] == end + 1
        and (slot or op == land[3]),
        "other patrol or holder",
    )
    hands[key].add(seed)
    count["joint"] += 1
    count["ownJoint"] += int(slot)
    count["spare"] += int(bool(reserve))
    matches = {}
    for mode, offer, (hp, events) in zip(MODES, options, results, strict=True):
        require(
            offer[:5] == payment[:5]
            and len(hp) == 4
            and all(
                0 <= v[0] <= p[2] and not (v[1] and v[2])
                for v, p in zip(hp, people, strict=True)
            ),
            "swapped traveler",
        )
        issued = offer[5] == "on"
        can = issued and all(t[2] and not t[3] for t in hp)
        require(
            len(events) == N * int(can) and all(v[0] == events[0][0] for v in events),
            "repeated the road",
        )
        group = visits[*key, mode]
        group.update(
            selected=1,
            on=int(issued),
            similar=int(offer[5] == "similar"),
            off=int(offer[5] == "off"),
            impact=int(bool(offer[6])),
            down=int(issued and not can),
            arrived=int(can),
            slot=int(slot),
            spare=int(bool(reserve)),
        )
        if can:
            hands[*key, mode].add(seed)
            require(
                matches.setdefault(tuple(offer[6]), events) == events,
                "same condition different rolls",
            )
            for event in events:
                require(
                    event[0][0] - land[0] >= sim.fork.play.book.THREAT,
                    "check early arrival before using clock",
                )
                trip.siege(group, seat, op, mode, offer, reserve, status, event)


def record(key, amount, **fields):
    return dict(zip(KEY, key, strict=True)) | fields | amount | DIAG


def normalize(groups, totals, hands):
    payments = []
    visits = []
    for key, count in sorted(totals.items()):
        require(
            count["departed"] == count["slotOut"] + count["scrollOut"]
            and count["threshold"] == count["paidSlot"] + count["paidScroll"]
            and count["joint"] <= count["threshold"],
            "checks",
        )
        payments.append(record(key, count, openings=len(hands[key])))
        for mode in MODES:
            value = groups[*key, mode]
            require(
                value["selected"]
                == value["on"] + value["similar"] + value["off"]
                == count["joint"]
                and value["arrived"] + value["down"] == value["on"]
                and value["trials"] == value["arrived"] * N
                and 4 * value["trials"]
                == value["saved"] + value["dead"] + value["open"],
                "incomplete continuation",
            )
            visits.append(
                record(key, value, mode=mode, openings=len(hands[*key, mode]))
            )
    for table in (visits, payments):
        fields = sorted(
            set().union(*(t.keys() for t in table))
            - set(KEY)
            - {"rankEligible", "mode"}
        )
        for line in table:
            order = [
                *KEY,
                *(["mode"] if table is visits else []),
                *fields,
                "rankEligible",
            ]
            row = {k: line.get(k, 0) for k in order}
            line.clear()
            line.update(row)
    return payments, visits


def paid_controls():
    """One receipt per original branch and rule. A terminal observation can only belong to one gate."""
    keys = {}
    for o in data(panel.PUBLIC / "cases.csv"):
        key = (*[o[n] for n in KEY], o["seed"], o["part"])
        require(key not in keys, "repeated start")
        keys[key] = o["category"]
    by_style = defaultdict(Counter)
    accepted = set()

    def add(policy, key, stage):
        entry = policy, key
        require(
            keys.get(key) == stage and entry not in accepted,
            "duplicate or invented delivery",
        )
        accepted.add(entry)
        by_style[key[:4]][policy] += 1

    for o in data(delivery.PUBLIC / "handoff.csv"):
        if not int(o["delivery"]):
            continue
        key = ("original", o["role"], o["name"], o["grid"], o["seed"], o["repeat"])
        add("transfer_" + o["plan"], key, "after")
    for o in data(breach.PUBLIC / "comparison.csv"):
        if not int(o["handed"]):
            continue
        key = (*[o[n] for n in KEY], o["seed"], o["repeat"])
        add("_".join([o["tape"], o["timing"], o["option"]]), key, "cap")
    return by_style


def ceilings(base, totals):
    results = []
    for key, line in sorted(base.items()):
        mass = N * int(line["starts"])
        pay = int(line["lower"])
        cap = int(line["stayAway"])
        count = totals[key]
        require(
            mass == (572 if line["batch"] == "all" else 286) * N
            and int(line["departed"]) == count["departed"] * N,
            "wrong departures",
        )
        # Under a closed policy only. Nobody else came to help. The only second trip
        # allowed here is via the agreed fork on foot and the siege clock is active.
        short = cap - int(line["departed"]) * 9
        require(
            0 <= pay <= short <= cap <= int(line["original"]) <= 12 * mass,
            "out of bounds",
        )
        personal = short + 9 * N * count["limitedOpen"]
        borrowed = short + 9 * N * count["anyOpen"]
        require(
            short <= personal <= borrowed <= cap
            and count["anyOpen"] >= count["threshold"],
            "bad opportunity envelope",
        )
        results.append(
            record(
                key,
                {
                    "batch": line["batch"],
                    "denominator": mass * 12,
                    "earned": pay,
                    "priorCap": cap,
                    "timedForkCap": short,
                    "ownOpenCap": personal,
                    "loanOpenCap": borrowed,
                    "clockChange": F(cap - short, 12 * mass),
                },
            )
        )
    return results


def analyze(totals, visits, waves):
    root = panel.PUBLIC
    base = {
        tuple(row[k] for k in KEY): row
        for row in data(root / "branches.csv")
        if row["batch"] == "all"
    }
    require(set(totals) == set(base) and len(base) == 38, "change in roster")
    mods = paid_controls()
    controls = (
        ["transfer_" + k for k in ("step", "force", "tool")]
        + [
            "_".join(opt)
            for opt in product(
                ("relative", "ordered"), ("first", "later"), breach.METHODS
            )
        ]
        + ["return_" + k for k in MODES]
    )
    for key in sorted(base):
        for mode in MODES:
            mods[key]["return_" + mode] = visits[*key, mode]["handoff"]
    results = ceilings(base, totals)
    effects = []
    caps = {tuple(line[k] for k in KEY): line for line in results}
    for kit, g, name in product(
        panel.upper_overlap.SETTINGS, panel.work.GRIDS, panel.SLOTS
    ):
        main = (("original", "front", name, g), (kit, "archer", name, g))
        ctrl = ("original", "reserve", "off", g)
        unit = caps[ctrl]["denominator"]

        def rate(x, k, main=main, unit=unit, ctrl=ctrl):
            return F(sum(x[row][k] for row in main), 2 * unit), F(x[ctrl][k], unit)

        low, ref = rate(caps, "earned")
        large, other = rate(caps, "priorCap")
        bounded, prior = rate(caps, "timedForkCap")
        personalP, personalR = rate(caps, "ownOpenCap")
        loanP, loanR = rate(caps, "loanOpenCap")
        for control in controls:
            own, sub = rate(mods, control)
            own *= 9
            sub *= 9
            ceiling = (
                (large, other) if control.startswith("return_") else (bounded, prior)
            )
            require(low + own <= ceiling[0] and ref + sub <= ceiling[1], "unearned")
            effects.append(
                dict(
                    origin=kit,
                    name=name,
                    grid=g,
                    option=control,
                    extra=own,
                    extraRef=sub,
                    net=own - sub,
                    priorLow=low - other,
                    priorHigh=large - ref,
                    shortLow=low - prior,
                    shortHigh=bounded - ref,
                    personalLow=low - personalR,
                    personalHigh=personalP - ref,
                    loanLow=low - loanR,
                    loanHigh=loanP - ref,
                    **DIAG,
                )
            )
    for tag in ("a", "b"):
        subset = {
            tuple(row[k] for k in KEY): row
            for row in data(root / "branches.csv")
            if row["batch"] == tag
        }
        require(set(subset) == set(base), "wave missing")
        results.extend(ceilings(subset, waves[tag]))
    return effects, results


def compute(folder):
    totals = defaultdict(Counter)
    groups = defaultdict(Counter)
    hands = defaultdict(set)
    waves = {k: defaultdict(Counter) for k in ("a", "b")}
    with lzma.open(folder / TAPE) as stream:
        for (j, case, x, y), line in zip(sim.base.inputs(), stream, strict=True):
            seed, rows = json.loads(line)
            require(seed == case[0], "wrong opening")
            for (k, z, _), (key, record_, options, out) in zip(
                sim.entries((x, y)), rows, strict=True
            ):
                require(k == key, "different career")
                _, land, initial, steps = record_
                _, state = steps[-1][-1] if steps else initial
                waves["a" if j < 286 else "b"][tuple(k)].update(
                    departed=1, **alternate(land, state)
                )
                roster(
                    seed,
                    tuple(k),
                    case[1].index(0),
                    z,
                    record_,
                    options,
                    out,
                    totals,
                    groups,
                    hands,
                )
    require(sum(t["departed"] for t in totals.values()) == 6509, "lost withdrawal")
    m, n = normalize(groups, totals, hands)
    p, q = analyze(totals, groups, waves)
    return m, n, p, q


def meta(folder):
    require(
        all(
            digest(
                read(
                    "adventure/adventure-aud.json",
                    "/adventureData/0/data/4/entries/" + k,
                )
            )
            == h
            for k, h in BOOK.items()
        ),
        "check elapsed time and orders",
    )
    return {
        "raw": sha((folder / TAPE).read_bytes()),
        "rules": BOOK,
        "program": sha(Path(__file__).read_bytes()),
        "simulation": sim.stamp(),
        "link": sha(Path(trip.__file__).read_bytes()),
        "earlier": [
            sha((m.PUBLIC / f).read_bytes())
            for m, f in [
                (delivery, "handoff.csv"),
                (breach, "comparison.csv"),
                (panel, "cases.csv"),
                (panel, "branches.csv"),
            ]
        ],
        **DIAG,
    }


def build(src, out):
    require(
        not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve())
        and (src / "inputs.txt").read_bytes() == encode(sim.stamp()),
        "not original",
    )
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=4) as f:
        for j in range(572):
            f.write((src / f"{j}.json").read_bytes() + b"\n")
    tables = [save(out, k, v) for k, v in zip(FILES, compute(out), strict=True)]
    (out / "evidence.json").write_bytes(encode(meta(out) | {"tables": tables}) + b"\n")
    print(tables)


def verify(folder=PUBLIC):
    doc = json.loads((folder / "evidence.json").read_bytes())
    tables = doc.pop("tables")
    require(encode(doc) == encode(meta(folder)), "changed trip")
    res = {}
    for label, (name, n, h), rows in zip(FILES, tables, compute(folder), strict=True):
        require(
            name == label + ".csv"
            and n == len(rows)
            and h == sha((folder / name).read_bytes())
            and data(folder / name)
            == [{a: str(b) for a, b in r.items()} for r in rows],
            "changed results",
        )
        res[label] = n
    return res


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 2:
        build(*args)
    else:
        print(verify(*args))
