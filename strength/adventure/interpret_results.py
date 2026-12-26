"""Matched outcomes, time costs, and diagnostics. There is no mixture or rating writer."""

import csv
import json
from collections import Counter, defaultdict

from . import interpret_checks as audit
from . import interpret_fight as fight
from . import interpret_order as order_rules
from . import lifeline_fresh as fresh
from . import lifeline_report as old
from . import patrol_ruling as previous
from .chain_catalog import require
from .grid_policy import MODES, choose, consistent
from .secure_checks import direction
from .validation import digest

PAIRS = (
    ("prior", "direct"),
    ("instantCommon", "common"),
    ("common", "direct"),
    ("common", "yaris"),
    ("common", "tilda"),
    ("common", "either"),
    ("yaris", "either"),
    ("tilda", "either"),
    ("either", "known"),
    ("either", "extended"),
    ("either", "peer"),
    ("peer", "trusted"),
    ("either", "direct"),
    ("common", "nearCommon"),
    ("either", "near"),
    ("direct", "nearDirect"),
    ("nearCommon", "near"),
    ("near", "nearDirect"),
    ("common", "directFirst"),
    ("common", "relayFirst"),
    ("either", "directFirst"),
    ("either", "relayFirst"),
    ("directFirst", "relayFirst"),
)
METRICS = audit.old.COLUMNS + ("ezSafe", "ezAboard", "full")
TIMING = (
    "call",
    "offer",
    "sent",
    "relayed",
    "pending",
    "sameRelay",
    "relayRounds",
    "yaris",
    "tilda",
    "paidRelay",
    "peer",
    "ezPassed",
    "answer",
    "nod",
    "sameRound",
    "unanswered",
    "seenByCaster",
    "ezAboard",
    "ezSafe",
    "ezDead",
    "pcActions",
    "laterSlot",
    "laterScroll",
    "mind",
    "wind",
    "ownMind",
    "ownWind",
)
DISPLAY = tuple(k for k in audit.old.profile(Counter(), 0) if k not in ("agreements", "allWilling")) + TIMING


def ruling(check):
    return choose(check, lambda mode, key, err: consistent(not err, err or ""))


def pair_status(first, next_):
    return "up" if first < next_ else "down" if first > next_ else "flat"


def add(rows, name, arm, m, batch, row, *, core=False):
    rows[name, arm, m, batch].update(row)
    if core and name != "Ref" and "/" not in name:
        rows["13", arm, m, batch].update(row)


def publish(tables, table, results, batches, pairs, *, ref="Ref"):
    for key, value in sorted(results.items()):
        name, arm, m, b = key
        scale = 13 if name == "13" else 1
        require(value["n"] == 286 * scale, "unpaired arm")
        if b != batches[0]:
            continue
        merged = value.copy()
        merged.update(results[name, arm, m, batches[1]])
        identity = {"identity": name} if isinstance(name, str) else old.roster.identity(name)
        net = {
            k + "Net": merged[k] - scale * sum(results[ref, arm, m, x][k] for x in batches) for k in METRICS
        }
        tables[table].append(
            {
                **identity,
                "arm": arm,
                "mode": m,
                **{k: merged[k] for k in DISPLAY},
                **net,
                "teamPP": round(25 * net["teamNet"] / merged["n"], 6),
                "patrolPP": round(100 * net["patrolNet"] / merged["n"] / 3, 6),
                "ezPP": round(100 * net["ezSafeNet"] / merged["n"], 6),
            }
        )
        for batch in batches:
            v = results[name, arm, m, batch]
            tables["batches"].append(
                {
                    "study": table,
                    "identity": identity["identity"],
                    "variant": identity.get("variant", ""),
                    "arm": arm,
                    "mode": m,
                    "batch": batch,
                    **{p: v[p] for p in DISPLAY},
                }
            )
    direction(
        tables,
        "interpret-" + table,
        {k: v for k, v in results.items() if k[0] != "13"},
        ref,
        pairs,
        METRICS,
        batches,
    )


def trace(tables, seed, name, m, arm, row, stats):
    values, note, data, _, order = row
    z = dict(zip(fight.FIELDS, values, strict=True))

    def stamp(t, i):
        return f"{t}.{order.index(i)}"

    event = {}
    for t, _, i, kind, _, listeners, payload in data:
        if kind == "request" and listeners[0][0] != 6 or kind == "reply" and i != 6:
            continue
        if kind == "reply" and z["trip"] and any(v[0] == note["operator"] for v in listeners):
            event["seen"] = stamp(t, i)
        event.setdefault(kind, stamp(t, i))
    tables["path"].append(
        dict(
            seed=seed,
            identity=name,
            mode=m,
            arm=arm,
            signal=stamp(note["call"][0], note["call"][1]),
            **{k: event.get(k, "") for k in ("offer", "send", "repeat", "peer", "request", "reply", "seen")},
            translator="Yaris" if stats["yaris"] else "Tilda" if stats["tilda"] else "",
            passed=stats["ezPassed"],
            agreed=stats["nod"],
            exit=stamp(note["round"], note["operator"]) if z["trip"] else "",
            operator=note.get("operator", ""),
            aboard=z["present"],
            safe=z["safe"],
            dead=z["dead"],
            patrol=z["patrol"],
            lost=z["patrolDead"],
            joined=z["joined"],
            slots=z["slots"],
            cast=z["cast"],
            scroll=z["scroll"],
        )
    )


def panel(directory, version, tables):
    parent = old.public()
    source = json.loads((directory / "fresh/sums.json").read_bytes())
    prior = json.loads((directory / "patrol/sums.json").read_bytes())
    trials = json.loads((directory / version / "sums.json").read_bytes())
    require(
        digest(source) == parent["confirmation"]["runs"] and digest(prior) == previous.SOURCE,
        "changed reference",
    )
    ordering = json.loads((directory / "order/sums.json").read_bytes())
    labels = tuple(fight.ARMS) + tuple(order_rules.OPTIONS)
    check = {m: {} for m in MODES}
    totals = defaultdict(Counter)
    crossover = defaultdict(Counter)
    exposed = negative = 0
    for (s, seats, _), (s1, hero, rows), (s2, before), (s3, after), (s4, supplement) in zip(
        fresh.schedule(), source, prior, trials, ordering, strict=True
    ):
        require(s == s1 == s2 == s3 == s4 and len(rows) == 30 and hero == seats.index(0), "mixed opening")
        old_by = {(n, m): r[0] for n, m, r in before}
        require([(n, m) for n, m, _ in after] == [(n, m) for n, m, _ in supplement], "unmatched orders")
        new_by = {(n, m): r + extra[2] for (n, m, r), extra in zip(after, supplement, strict=True)}
        require(len(old_by) == len(before) and len(after) == len(new_by), "duplicate response")
        for name, m, states, notes in rows:
            raw = new_by.pop((name, m), None)
            orig = old_by.pop((name, m), None)
            require(bool(raw) == bool(orig) == ("call" in notes.get("scene", {})), "selection bias")
            if raw:
                exposed += 1
                require(
                    len(raw) == len(labels)
                    and raw[0][0][: len(fight.ask.SAVED)] == orig[0]
                    and raw[0][1] == orig[1]
                    and all(row[3] == orig[3] and row[4] == raw[0][4] for row in raw),
                    "incompatible direct control",
                )
            else:
                negative += int(s % 10000 in (2, 73, 188))
                z = dict(zip(fresh.experiment.FIELDS, states[2][:-1], strict=True))
                require(not z["signal"] and not z["present"], "unpriced passenger")
                fixed = Counter(audit.old.profile(z, hero))
                fixed.update(
                    ezSafe=int(bool(z["patrol"] & 4)),
                    ezDead=int(bool(z["patrolDead"] & 4)),
                    laterSlot=z["laterSlot"],
                    laterScroll=z["laterScroll"],
                )
            rates = {}
            for idx, arm in enumerate(labels):
                if raw:
                    stats, error = audit.checked(
                        m, raw[idx], "either" if arm in order_rules.OPTIONS else arm, hero
                    )
                    if not error:
                        trace(tables, s, name, m, arm, raw[idx], stats)
                else:
                    stats, error = fixed, None
                check[m][s, name, arm] = error
                rates[arm] = stats
                add(totals, name, arm, m, s // 10000, stats, core=True)
            if name != "Ref" and "/" not in name:
                for a, b in PAIRS:
                    r1, r2 = rates[a], rates[b]
                    cross = crossover[m, a, b]
                    cross["n"] += 1
                    for k in ("team", "patrol", "ezSafe", "joined", "dead", "patrolDead", "full"):
                        cross[k + pair_status(r1[k], r2[k])] += 1
                    cross["trade"] += r2["team"] < r1["team"] and r2["patrol"] > r1["patrol"]
                    cross["lostBoth"] += r2["team"] < r1["team"] and r2["patrol"] < r1["patrol"]
                if raw:
                    source_row = raw[labels.index("common")]
                    for dest in ("either", "directFirst", "relayFirst"):
                        next_row = raw[labels.index(dest)]
                        if rates[dest]["patrol"] >= rates["common"]["patrol"]:
                            continue

                        def human(rec):
                            return {(t, i, v[0][0]) for t, _, i, k, _, v, _ in rec[2] if k == "request"}

                        first, later = human(source_row), human(next_row)
                        early, late = (
                            {k: r for k, r in zip(fight.FIELDS, x[0], strict=True)}
                            for x in (source_row, next_row)
                        )
                        tables["loss"].append(
                            {
                                "seed": s,
                                "identity": name,
                                "mode": m,
                                "plan": dest,
                                "missing": int(bool({i[2] for i in first} - {i[2] for i in later})),
                                "changed": int(first != later),
                                "sent": rates[dest]["sent"],
                                "relayed": rates[dest]["relayed"],
                                "before": early["present"],
                                "after": late["present"],
                                "lostVeteran": int(
                                    (early["present"] & 3).bit_count() > (late["present"] & 3).bit_count()
                                ),
                                "priorExit": early["trip"],
                                "exit": late["trip"],
                                "team": rates[dest]["team"] - rates["common"]["team"],
                                "patrol": rates[dest]["patrol"] - rates["common"]["patrol"],
                            }
                        )
            del rates
        require(not new_by and not old_by, "unmatched results")
    cols = sorted(
        set().union(*(c.keys() for c in crossover.values()))
        | {
            k + side
            for k in ("team", "patrol", "ezSafe", "joined", "dead", "patrolDead", "full")
            for side in ("up", "flat", "down")
        }
    )
    for (m, a, b), c in sorted(crossover.items()):
        require(c["n"] == 7436, "unpaired cohort")
        tables["cross"].append(dict(mode=m, prior=a, plan=b, **{k: c[k] for k in cols}))
    publish(tables, "languages", totals, fresh.SEEDS, PAIRS)
    with (old.PUBLIC / "consent/consent.csv").open(encoding="utf-8-sig") as stream:
        last = {(x["identity"], x["mode"]): x for x in csv.DictReader(stream) if x["arm"] == "singleMove"}
    for x in tables["languages"]:
        if x["arm"] == "prior":
            p = last.pop((x["identity"], x["mode"]))
            require(
                all(x[k] == int(p[k]) for k in (*audit.old.COLUMNS, "full", "rolls", "passes", "n")),
                "prior mismatch",
            )
    require(not last, "prior coverage")
    return {
        "primary": ruling(check),
        "source": digest(trials),
        "ordering": digest(ordering),
        "exposed": exposed,
        "negative": negative,
    }
