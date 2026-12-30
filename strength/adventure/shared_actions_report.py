"""Compare separate adventures, never mix their outcomes. Isolate lost execution from absent opportunity."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from dataclasses import asdict, is_dataclass
from pathlib import Path

from strength.adventure import roles_trials
from strength.adventure import volunteer_outcomes as vault
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

if __package__:
    from . import incoming_attacks as monk
else:
    import incoming_attacks as monk

movement = monk.chosen
test = movement.prior
bridge = test.base
mission = bridge.site
road = mission.road
PUBLIC = ROOT / "docs/work-notes/two-missions-20261226"
TAPE = "paired.jsonl.xz"
SEATS = ROOT / "docs/work-notes/volunteers-20261225/parties.csv"
STYLES = ("same", "fast")


def freeze(q):
    if is_dataclass(q):
        return asdict(q)
    if isinstance(q, (frozenset, set)):
        return sorted(q)
    raise TypeError(type(q))


def signatures(source):
    parents, names = mission.candidates()
    _, cfg = mission.pilot.supply.deck(source)
    deck, _, _, cost = cfg
    details = []
    for i, (key, hands) in enumerate(deck):
        name = key[0]
        if name not in names:
            continue
        for h, (card, amount, bag) in enumerate(hands):
            group = roles_trials.hand_group(card, cost, roles_trials.choose(name, card))
            signature = json.loads(json.dumps([group, bag], default=freeze))
            details.append([i, h, name, amount, digest(signature)])
    require(len({v[2] for v in details}) == len(parents) + 8, "wrong admission")
    return details


def validate_modes(paths):
    require(len(paths) == 2, "incomplete assignment")
    a, b = map(vault.valid, paths)
    require(
        a["engine"] == b["engine"] and a["arrived"] == b["arrived"], "different entry"
    )
    return a, b


def cost_table(names, initial, arms, compared, rules):
    paid = defaultdict(Counter)
    for i, h, name, w, signature in arms:
        require(
            name == names[i] and w == initial[i][1][h][1] and len(signature) == 64,
            "wrong growth",
        )
        paid[name][signature] += w
    require(all(sum(x.values()) == 10**12 for x in paid.values()), "unpriced hand")
    summary = []
    for name, parent in sorted(rules.items()):
        v = compared[name]
        same = int(paid[name] == paid[parent])
        require(
            v["n"] == 572 and (not same or not v["different"]),
            "look for a hidden distinction",
        )
        summary.append(
            dict(identity=name, parent=parent, sameCard=same, **v, rankEligible=False)
        )
    return summary


def projected(values):
    return [[a, b, c, d] for _g, a, _pin, b, c, d in values]


def controls(output, tape):
    comparisons = defaultdict(Counter)
    totals = defaultdict(Counter)
    effects = defaultdict(Counter)
    spending = defaultdict(Counter)
    raw_road = defaultdict(Counter)
    mobility = defaultdict(Counter)
    protection = defaultdict(Counter)
    parents, allowed = mission.candidates()
    stock, cards, team, _keys = json.loads(next(tape))
    deck, _ = road.unpack(stock, cards, team)
    names = {j: k[0] for j, (k, _x) in enumerate(deck)}
    wanted = [(i, name) for i, name in names.items() if name in allowed]
    actions = [
        (i, name) for i, name in names.items() if name in bridge.abilities.PACKAGES
    ]
    base_index = next(i for i, z in names.items() if z == movement.NAME)
    arms = json.loads(next(output))
    for j, (seed, order, _crew) in enumerate(road.probe.draws()):
        tag, old, *_ = json.loads(next(tape))
        start, seat, records, opened, special, walk, deflect = json.loads(next(output))
        require(
            seed == tag == start == team[j][0] and seat == order.index(0) == team[j][1],
            "crossed sample",
        )
        earlier = {
            i: (h, p, rows)
            for (_at, i, h, z, k), p, rows in old
            if not z and k == "base"
        }
        current = {}
        for (ix, h, p, details), (i, name) in zip(records, wanted, strict=True):
            require(
                ix == i
                and h == earlier[i][0]
                and p == earlier[i][1]
                and len(details) == 2,
                "different traveller",
            )
            current[name] = details
            for g, paths in zip(road.GRIDS, details, strict=True):
                for scheme, obs in zip(STYLES, validate_modes(paths), strict=True):
                    totals[name, g, scheme].update(obs)
        for name, parent in parents.items():
            outcome, ref = current[name], current[parent]
            c = comparisons[name]
            c.update(n=1, different=int(outcome != ref))
            for field in (
                "engine",
                "acquired",
                "delivered",
                "crossed",
                "dead",
                "totalSlots",
            ):
                col = mission.engine.OUTPUT.index(field)
                c[field] += int(
                    any(
                        a[col] != b[col]
                        for pair, control in zip(outcome, ref, strict=True)
                        for a, b in zip(pair, control, strict=True)
                    )
                )
        revised = {}
        for (ix, identity, h, versions), (i, name) in zip(opened, actions, strict=True):
            require(
                ix == i
                and identity == name
                and h == earlier[i][0]
                and len(versions) == 2,
                "wrong action",
            )
            revised[ix] = versions[1]
            for n, state in enumerate(versions):
                (signals, roads), *rooms = state
                require(
                    set(signals) <= set(bridge.TRACK) and (n or not signals),
                    "unknown effect",
                )
                if not n:
                    require(
                        projected(roads) == earlier[i][2],
                        "new road without intervention",
                    )
                raw_road[name].update(signals)
                for g, m, section in zip(road.GRIDS, roads, rooms, strict=True):
                    grid, _start, _hash, ledger, frame, saved = m
                    require(
                        g == grid
                        and road.gate.admit("matched", ledger, frame, False)["first"]
                        == saved,
                        "different rescue",
                    )
                    direct, paths = section
                    require(
                        set(direct) <= set(bridge.TRACK) and (n or not direct),
                        "unknown action",
                    )
                    if not n and name in current:
                        require(
                            current[name][road.GRIDS.index(g)] == paths,
                            "different old delivery",
                        )
                    for label, t in zip(STYLES, validate_modes(paths), strict=True):
                        c = effects[name, g, label, n]
                        c.update(
                            n=1,
                            road=saved,
                            life=ledger[1].bit_count(),
                            recorded=int(bool(direct)),
                        )
                        c.update({k: t[k] for k in vault.KEYS})
                        for skill in bridge.TRACK:
                            c["used_" + skill] += direct.get(skill, 0)
        choices = {}
        plans = [
            (i, a)
            for i, name in actions
            for a in test.ORDERS.get(bridge.abilities.PACKAGES[name], ())
        ]
        for (ix, h, option, rows), (i, tag) in zip(special, plans, strict=True):
            require(
                ix == i and h == earlier[i][0] and option == tag,
                "unmatched point of use",
            )
            choices[ix, option] = rows
            if option == "standard":
                require(
                    [s for d, s in rows] == [s for d, s in revised[i]],
                    "changed by observation",
                )
            _road_cost, paths = rows[0]
            for phase, (values, _conditions) in enumerate(rows):
                proof = Counter(dict(zip(test.COLUMNS, values, strict=True)))
                require(
                    proof["one"] <= proof["absorbed"] <= proof["paid"]
                    and proof["spent"] <= proof["boosted"] <= proof["declared"]
                    and not proof["massive"],
                    "wrong ability payment",
                )
                if phase == 0:
                    raw_road[names[i], option].update(proof)
            for n, (g, (counts, answers)) in enumerate(
                zip(road.GRIDS, rows[1:], strict=True)
            ):
                matched = validate_modes(answers)[0]
                require(
                    road.gate.admit("choice", paths[n][3], paths[n][4], False)["first"]
                    == paths[n][-1],
                    "lost paired mission",
                )
                score = spending[names[i], g, option]
                score.update(dict(zip(test.COLUMNS, counts, strict=True)))
                score.update(
                    n=1,
                    first=paths[n][-1],
                    finish=matched["delivered"],
                    dead=matched["dead"],
                    acquired=matched["acquired"],
                )
        for (name, entries), policy in zip(walk, movement.PLANS, strict=True):
            require(name == policy, "different movement")
            choices[base_index, name] = entries
            for n, (g, (log, paths)) in enumerate(
                zip(road.GRIDS, entries[1:], strict=True)
            ):
                c = Counter(dict(zip(movement.COLUMNS, log, strict=True)))
                require(
                    c["asks"]
                    == sum(c[k] for k in ("risk", "low", "late", "noAlly", "advances"))
                    and c["arrived"] + c["stopped"] == c["advances"],
                    "movement shortfall",
                )
                m = validate_modes(paths)[0]
                v = mobility[g, name]
                v.update(c)
                before = entries[0][1][n]
                require(
                    road.gate.admit("movement", before[3], before[4], False)["first"]
                    == before[-1],
                    "missing road",
                )
                v.update(n=1, first=before[-1], finish=m["delivered"], dead=m["dead"])
        for (name, enabled, v), (opt, guard) in zip(
            deflect, [(k, z) for k in monk.ARMS for z in (True, False)], strict=True
        ):
            require(name == opt and enabled is guard, "wrong counterfactual")
            for k, (g, (counts, rows)) in enumerate(zip(road.GRIDS, v, strict=True)):
                if enabled:
                    require(
                        rows == choices[base_index, opt][k + 1][1],
                        "observer changed the result",
                    )
                c = Counter(dict(zip(monk.FIELDS, counts, strict=True)))
                require(
                    c["unhurt"] <= c["deflect"] <= c["hitSelf"] <= c["target"]
                    and (guard or not c["deflect"]),
                    "impossible reaction",
                )
                a = validate_modes(rows)[0]
                protection[g, name, guard].update(c)
                protection[g, name, guard].update(
                    n=1, finish=a["delivered"], dead=a["dead"]
                )
    require(not output.read(1), "extra scenario")
    samples, _ = json.loads(next(tape))
    require(all(x[0][3] for x in samples) and not tape.read(1), "foreign pilot")
    labels = {v["index"]: v["identity"] for v in data(SEATS)}
    matched = 0
    for r in data(vault.PUBLIC / "steps.csv.gz"):
        if r["scope"] != "panel" or r["batch"] != "all":
            continue
        k = labels[r["index"]], r["grid"], r["case"]
        if k in totals:
            require(
                all(totals[k][name] == int(r[name]) for name in vault.KEYS),
                "old parent changed",
            )
            matched += 1
    require(matched == 32, "missing control")
    return {
        "comparison": cost_table(names, deck, arms, comparisons, parents),
        "replay": [
            dict(identity=name, grid=g, role=label, open=n, **v, rankEligible=False)
            for (name, g, label, n), v in sorted(effects.items())
        ],
        "supply": [
            dict(identity=name, grid=g, option=opt, **v, rankEligible=False)
            for (name, g, opt), v in sorted(spending.items())
        ],
        "payments": [
            dict(
                identity=k[0] if isinstance(k, tuple) else k,
                option=k[1] if isinstance(k, tuple) else "eligible",
                **{
                    field: v[field]
                    for field in (
                        *test.COLUMNS,
                        *[f for f in bridge.TRACK if f not in test.COLUMNS],
                    )
                },
                rankEligible=False,
            )
            for k, v in sorted(raw_road.items(), key=lambda x: str(x[0]))
        ],
        "position": [
            dict(grid=g, option=name, **v, rankEligible=False)
            for (g, name), v in sorted(mobility.items())
        ],
        "exposure": [
            dict(grid=g, option=name, permitted=int(on), **v, rankEligible=False)
            for (g, name, on), v in sorted(protection.items())
        ],
    }


def evaluate(folder):
    with lzma.open(folder / TAPE) as stream, lzma.open(road.PUBLIC / road.TAPE) as tape:
        return controls(stream, tape)


def pins():
    return [
        mission.stamp(),
        bridge.signature(),
        test.pins(),
        movement.pins(),
        monk.pins(),
    ]


def meta(folder):
    script = [
        Path(__file__),
        Path(roles_trials.__file__),
        Path(vault.__file__),
        SEATS,
        vault.PUBLIC / "steps.csv.gz",
    ]
    return {
        "rankEligible": False,
        "history": sha((folder / TAPE).read_bytes()),
        "origins": pins(),
        "validation": [sha(p.read_bytes()) for p in script],
    }


def publish(src, a, b, c, d, e, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "external",
    )
    roots = (a, b, c, d, e)
    require(
        all(
            (p / "inputs.txt").read_bytes() == encode(pin)
            for p, pin in zip(roots, pins(), strict=True)
        ),
        "different software",
    )
    ledger = signatures(src)
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=4) as f:
        f.write(encode(ledger) + b"\n")
        for j in range(572):
            records = [json.loads((p / f"{j}.json").read_bytes()) for p in roots]
            require(all(r[:2] == records[0][:2] for r in records), "wrong pair")
            f.write(encode([*records[0][:2], *(r[2] for r in records)]) + b"\n")
    tables = evaluate(out)
    (out / "evidence.json").write_bytes(
        encode(meta(out) | {"tables": [save(out, k, v) for k, v in tables.items()]})
        + b"\n"
    )


def verify(folder=PUBLIC):
    state = json.loads((folder / "evidence.json").read_bytes())
    files = state.pop("tables")
    require(encode(state) == encode(meta(folder)), "revision changed")
    for (k, v), (name, n, h) in zip(evaluate(folder).items(), files, strict=True):
        require(
            k + ".csv" == name
            and len(v) == n
            and sha((folder / name).read_bytes()) == h
            and data(folder / name) == [{j: str(z) for j, z in t.items()} for t in v],
            "different results",
        )
    return sum(x[1] for x in files)


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 7:
        publish(*args)
    else:
        print(verify(*args))
