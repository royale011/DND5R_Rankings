"""Inspect the decision at the last dry square, separately from subsequent outcomes."""

from copy import deepcopy

from . import cavern_audit as audit
from . import dens_grid as board
from . import grid_policy as grid
from .field_profiles import require
from .validation import digest


def state(route):
    k = next(
        (
            n
            for n, v in enumerate(route["legs"])
            if v[0] == 31 and n and route["legs"][n - 1][0] == 30
        ),
        None,
    )
    if k is None:
        return None
    legs = route["legs"][: k + 1]
    _, t, _, _, carry, paid = legs[-1]
    require(all(n in [a[0] for a in legs] for n in range(32, 41)), "unknown crossing")
    (turn,) = (q for q in route["turns"] if q[0] == t)
    prefix = digest(
        [
            legs,
            [
                w
                for w in route["watch"]
                if w["at"] < t or w["at"] == t and not route["join"]["first"]
            ],
            [e for e in route["deep"]["records"] if e["at"] <= t],
        ]
    )
    return prefix, carry, turn, paid


def receipt(raw):
    # The session includes the engine edition in every action. Keep both
    # prefix hashes in the report. Only these copies may differ between
    # independently sealed programs with the same ordered actions.
    r = deepcopy(raw)
    prior = r["first"]["initial"].pop("prior")
    require(len(prior) == 64 and bytes.fromhex(prior), "unsealed receipt")
    if v := r["visit"]:
        initial = v.get("first", v)["prior"]["initial"]
        # The compact ledger shares this object. A fresh JSON parse has two copies.
        if initial is not r["first"]["initial"]:
            require(initial.pop("prior") == prior, "different history on handoff")
    return digest(r), prior


def check(m, old, r):
    current = state(r["route"])
    original, (stamp, parent) = old
    normalized, new = receipt(r)
    require(bool(current) == bool(original), "different course to the crossing")
    result = {
        "panelPrefix": parent,
        "bankPrefix": new,
        "arrived": int(bool(current)),
        "budget": "",
        "need": "",
        "stopped": 0,
        "before": "",
        "after": "",
    }
    if current:
        prefix, odd, turn, paid = current
        grid.consistent(
            not board.water(board.TRACK[31])
            and not board.water(board.TRACK[40])
            and all(board.water(board.TRACK[i]) for i in range(32, 40)),
            "wrong boundary",
        )
        require(
            original[:2] == (prefix, odd) and original[3] == paid and turn[4] == 120,
            "different approach",
        )
        need = 0
        for i in range(31, 40):
            price, odd = board.price(
                m, audit.point(i, True), audit.point(i + 1, True), odd
            )
            need += price
        left = turn[4] - paid
        waiting = left < need
        grid.consistent(
            (turn[2] == 31 and turn[3] == paid) if waiting else turn[2] >= 40,
            "stopped above the pool",
        )
        result.update(
            budget=left,
            need=need,
            stopped=int(waiting),
            before=original[2][2],
            after=turn[2],
        )
    if not result["stopped"]:
        require(normalized == stamp, "changed when no stop was due")
    return result
