"""Retain the proven ingress and transfer. Never grant the indoor team an escape."""

import json

from . import museum_counts as counts
from . import museum_floor as floor
from . import museum_signal as ingress
from . import museum_sill as pane
from . import roving_report as prev
from .chain_catalog import require
from .validation import digest


def prior():
    opened = {}
    for r in prev.data(prev.PUBLIC / prev.TABLES[0]):
        if r["run"] != "wingLocal":
            continue
        v = json.loads(r["record"])
        if v["q"]["focus"] == "display" and v["q"]["response"] == 12:
            require(
                digest(v) == r["stamp"] and digest(v["q"]) == r["key"],
                "wrong prior record",
            )
            opened[counts.ident(v["q"])] = v
    require(len(opened) == 64, "incomplete prior openings")
    return opened


def entrance(v, old, cards):
    q = v["q"]
    visit = q["visit"]
    require(
        v["edition"] == ingress.PARENT
        and not v["final"]
        and not v["receipt"]
        and not v["rankEligible"],
        "changed entry",
    )
    if visit == "witness":
        require(
            all(v[k] == old[k] for k in old if k not in ("driver", "q")),
            "original interaction changed",
        )
        return
    p = floor.party(v, cards)
    o, c = p.opener, p.carrier
    require(
        o == old["route"]["opener"]
        and (c == old["route"]["carrier"] if visit == "pair" else c != o and not p.kit),
        "changed plan",
    )
    require(
        v["at"] == 7506
        and v["stone"]["at"] == "gallery"
        and v["stone"]["holder"] is None
        and not v["alarm"],
        "premature receipt",
    )
    require(
        v["duty"][-1] == [7506, o, "listen", True]
        and set(e[1] for e in v["duty"] if e[0] == 7500 and e[-1] == "archaeology")
        == {"ore-guard", "ore-partner"},
        "unheard patrol",
    )
    for actor, at, detained in v["atStop"]:
        history = [s for s in v["timeline"] if s[1] == actor]
        if actor in (o, c):
            require(
                not detained
                and at == "bay"
                and [7200, actor, "short-rest", "completion"] in history
                and any(t[2] == "walk" and t[0] < 3600 for t in history),
                "lost entrant",
            )
        else:
            require(
                at == "street"
                and history[-1][2:] == ["public-visit", "completion"]
                and history[-1][0] < 3600,
                "unearned relay",
            )


def custody(v, base, cards):
    q = v["q"]
    w = q["warrant"]
    omit = q.get("omit")
    require(w == pane.packet(base, w["repeat"], cards, w["policy"]), "unearned path")
    ok = w["outcome"] == "at-open-window"
    data = v["hand"]
    stone = v["stone"]
    actor = w["actor"]
    runner = v["route"]["courier"]
    require(
        not v["rankEligible"]
        and not v["final"]
        and v["goals"] == [["handoff", None], ["escape", None]]
        and not v["error"],
        "unsupported score",
    )
    require(
        v["phase"] == (0 if not ok else 1 if omit == "no-window" else 2)
        and v["receipt"] == (ok and omit is None),
        "wrong release",
    )
    if omit != "no-runner":
        require(
            v["timeline"][: len(base["timeline"])] == base["timeline"]
            and [runner, "street", False] in base["atStop"]
            and runner != actor,
            "switched approach or courier",
        )
    if not ok:
        require(
            not data and not v["alarm"] and stone == base["stone"],
            "unsupported continuation",
        )
        return
    egg = stone["id"]
    require(
        egg == "murkmire-egg"
        and data[0][:3] == [7512, actor, "approach-and-take"]
        and [egg, "gallery", actor] in data[0][3]
        and [actor, "gallery", False] in v["atStop"]
        and v["alarm"],
        "no snatch",
    )
    if omit == "no-window":
        require(len(data) == 1 and stone["holder"] == actor, "closed window")
        return
    require(
        data[1] == [7518, actor, "break-and-release", [[egg, "street", None]]],
        "airborne transfer",
    )
    if omit in ("no-runner", "leave-on-ground"):
        require(
            len(data) == 2
            and stone["holder"] is None
            and stone["at"] == "street"
            and (runner is None) == (omit == "no-runner")
            and (omit != "no-runner" or not any(a[1] == "street" for a in v["atStop"])),
            "unclaimed stone",
        )
        return
    require(
        data[2] == [7524, runner, "recover-egg", [[egg, "street", runner]]], "no pickup"
    )
    if omit == "no-identity":
        require(
            stone["holder"] == runner
            and not any(t[2] in ("observe", "receipt") for t in data),
            "unearned identity",
        )
        return
    itinerary = [(7530, "alley"), (7542, "quill-entry"), (7554, "quill-room")]
    require(len(data) == 10, "incomplete handover")
    for j, (t, z) in enumerate(itinerary):
        step, look = data[3 + 2 * j : 5 + 2 * j]
        require(
            step[:3] == [t, runner, "walk"]
            and [runner, z, None] in step[3]
            and [egg, z, runner] in step[3]
            and look[:3] == [t + 6, runner, "observe"],
            "unobserved movement",
        )
    require(
        data[-1] == [7572, runner, "receipt", [[egg, "quill-room", "recipient"]]]
        and v["at"] == 7572
        and v["box"]["holder"] == stone["holder"] == v["recipient"]["id"] == "recipient"
        and v["box"]["at"] == stone["at"] == v["recipient"]["at"] == "quill-room"
        and v["reception"] == "receiving"
        and [runner, "quill-room", False] in v["atStop"]
        and any(t[1] == "interior-pending" for t in v["sight"]),
        "unverified recipient or indoor team",
    )


def receipt_record(v):
    q = v["q"]
    w = q["warrant"]
    return dict(
        subject=q["subject"],
        team=q["team"],
        seed=q["seed"],
        repeat=w["repeat"],
        guard=w["policy"],
        hold=int(w["hold"]),
        trace=w["outcome"],
        control=q.get("omit"),
        stage=v["phase"],
        holder=v["stone"]["holder"],
        location=v["stone"]["at"],
        at=v["at"],
        received=int(v["receipt"]),
        withdrawal="pending",
    )
