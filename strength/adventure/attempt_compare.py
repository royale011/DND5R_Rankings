"""Witness the two available actions at the last shared instant, then follow both."""

import json
from collections import Counter, defaultdict

from . import attempt_choice as choice
from . import grid_policy as grid
from . import split_audit as scene
from .corridor_report import csv
from .field_profiles import require
from .validation import digest, verify_bundle


def name(mode, ref):
    return f"{mode}-{int(ref)}-pull"


def read(path, groups, series):
    signature, runs = json.loads((path / "sealed.json").read_bytes())
    require(signature == digest(choice.label()), "different pull study")
    traces = []
    for group, record in zip(groups, runs, strict=True):
        mode, ref, uid, program, pins = record
        require([mode, ref, uid] == group[:3], "different parent")
        verify_bundle(path / program, program)
        data = []
        queries = []
        for i, pin in enumerate(pins):
            query, seal, rows = json.loads(
                (path / f"{program}-{64*i}.json").read_bytes()
            )
            require(
                len(rows) == 64 and seal == pin == digest(rows), "changed pull batch"
            )
            data.extend(rows)
            queries.append(query)
        series[name(mode, ref)] = data
        manifest = json.loads((path / program / "manifest.json").read_bytes())
        changes = {k: v for k, v in manifest.items() if group[6].get(k) != v}
        traces.append([program, changes, queries, digest(data)])
    return {"plan": choice.label(), "runs": traces}


def alternatives(index, base, series):
    study = index["pull"]
    require(study["plan"] == choice.label(), "changed orders")
    for (mode, ref), group, trial in zip(
        base, index["groups"], study["runs"], strict=True
    ):
        program, changes, queries, pin = trial
        _, _, jobs, _ = base[mode, ref]
        subset = [q for q in jobs if choice.chosen(q)]
        data = series[name(mode, ref)]
        expected = set(group[-1])
        require(
            len(data) == len(subset) == 192 * len(choice.ORDERS)
            and digest(data) == pin
            and queries
            == [digest(subset[i : i + 64]) for i in range(0, len(subset), 64)]
            and digest({**group[6], **changes}) == program
            and set(changes) == expected
            and all(changes[k] == group[-1][k] for k in expected - {"contest_day.mjs"}),
            "different pull programme or requests",
        )
        for q, r in zip(subset, data, strict=True):
            yield mode, ref, q, r


def inspect(mode, previous, r):
    x = r["stopEvidence"]
    defer = x["deferred"]
    if not defer:
        require(
            r
            == {
                **previous,
                "stopEvidence": {
                    **previous["stopEvidence"],
                    "extended": True,
                    "deferred": None,
                },
            },
            "unrelated change",
        )
        return
    changed = {
        "battle",
        "gap",
        "paid",
        "port",
        "rally",
        "reach",
        "road",
        "slots",
        "stopEvidence",
        "travel",
        "vane",
        "worldAt",
        "outside",
        "relief",
    }
    require(
        set(r) == set(previous)
        and all(previous[k] == r[k] for k in r.keys() - changed),
        "different pre-contact facts",
    )
    b = previous["battle"]
    a = r["battle"]
    t = defer["at"]
    i = defer["index"]
    pilot, friend = defer["id"], defer["passenger"]
    old, new = b["combat"], a["combat"]
    require(
        pilot == a["pilot"] == b["pilot"] == "warlock"
        and friend == "rogue"
        and a["started"] == b["started"]
        and old["initial"] == new["initial"]
        and old["order"] == new["order"]
        and old["tape"][:i] == new["tape"][:i]
        and old["tape"][i][1:] == [pilot, "left", [pilot, friend]],
        "different events before the decision",
    )
    hand = r["reach"]["hand"]
    ctrl = hand["control"]
    require(
        defer["source"] == previous["reach"]["hand"]["id"] == hand["id"]
        and hand["actor"] == pilot
        and hand["at"] + 6 <= t == ctrl["at"] < hand["until"]
        and any(
            z[1:] == [t, "draw-sapphire", "B13-entry", None]
            for z in r["port"]["items"][1]["custody"]
        )
        and [t, pilot, friend, "cove", defer["rank"]]
        in [v[:5] for v in previous["travel"]],
        "unavailable choice",
    )
    grid.consistent(
        defer["feet"] == 5
        and ctrl["feet"]
        == scene.grid.span(scene.grid.diff(scene.PADS[pilot], scene.PILE), mode)
        <= 30,
        "unverified Mage Hand range",
    )
    costs = previous["paid"]
    before = next(
        j
        for j, e in enumerate(costs)
        if e[0] == t and e[1] == pilot and e[2] == "Dimension Door"
    )
    require(
        costs[:before] == r["paid"][:before]
        and not any(e[1] == pilot and e[0] == t and e[4] == "main" for e in r["paid"])
        and all(e[0] >= t + 6 for e in r["travel"] if e[1] == pilot and e[3] == "cove"),
        "second action or changed earlier payment",
    )


def resources(row):
    """Necessary conditions for a fresh, self-funded round trip. Never issue credit here."""
    crew = {t[0]: t for t in row["slots"] if t[2] and not t[3] and t[6] == "cove"}
    possessions = sum(
        bool(item["custody"]) and item["custody"][-1][-1] in crew
        for item in row["port"]["items"]
    )
    proven = {
        p
        for _, p, spell, rank, *_ in row["paid"]
        if spell == "Dimension Door" and rank >= 4
    }
    doors = max((sum(crew[k][5][3:]) for k in proven & crew.keys()), default=-1)
    return {"coveGems": possessions, "coveDoors": doors}


def outcomes(rows):
    indexed = {
        (r["grid"], r["panel"], r["seed"], r["ref"], r["choice"]): r for r in rows
    }
    require(len(indexed) == len(rows), "duplicate intervention")
    stats = defaultdict(Counter)
    for (mode, panel, seed, ref, path), r in indexed.items():
        if not path.startswith("pull-"):
            continue
        base = path.replace("pull-", "recover-", 1)
        u = indexed[mode, panel, seed, ref, base]
        contact = bool(r["deferAt"])
        require(
            contact
            or all(
                r[k] == u[k]
                for k in (
                    "low",
                    "high",
                    "delivered",
                    "dead",
                    "survivalLow",
                    "survivalHigh",
                    "payment",
                    "heals",
                )
            ),
            "change without an action",
        )
        v = stats[mode, panel, base, r["seat"]]
        v.update(
            n=1,
            decisions=contact,
            draws=contact and r["brought"],
            picked=contact and r["taken"],
            leftCove=contact and r["departed"],
            handedIn=contact and r["delivered"],
            directAtDecision=contact and u["delivered"],
            unresolvedAtDecision=contact and r["main"] is None,
            directOpenAtDecision=contact and u["main"] is None,
            directLossesAtDecision=contact and u["dead"],
            pullLossesAtDecision=contact and r["dead"],
            directDebitsAtDecision=contact and u["payment"],
            pullDebitsAtDecision=contact and r["payment"],
            earlierDelivery=u["delivered"],
            laterDelivery=r["delivered"],
            newDelivery=r["delivered"] > u["delivered"],
            noLongerConfirmed=r["delivered"] < u["delivered"],
            moreDeaths=r["dead"] > u["dead"],
            fewerDeaths=r["dead"] < u["dead"],
            beforeDeaths=u["dead"],
            afterDeaths=r["dead"],
            beforeSafe=u["outside"],
            afterSafe=r["outside"],
            earlierCosts=u["payment"],
            laterCosts=r["payment"],
            beforeOpen=u["main"] is None,
            afterOpen=r["main"] is None,
        )
    return csv(
        [
            dict(grid=m, panel=p, choice=c, seat=s, **z)
            for (m, p, c, s), z in sorted(stats.items())
        ]
    )
